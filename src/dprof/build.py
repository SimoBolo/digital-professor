"""Pipeline di build: script -> parlato -> voce (cache) -> timeline -> audio + lesson.json + player."""
from __future__ import annotations

import asyncio
import json
import re
import shutil
import tempfile
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from .blocks import compile_object, expand_auto_narration, make_dwell
from .lint import lint
from .model import Predict, ScriptError, Sentence
from .parser import parse_script
from .speech import speak
from .study import study_data, study_sheet
from .timeline import TimingParams, build_timeline, concat_audio, flatten_items
from .tts import CachedTTS, EdgeTTS, TTS, audio_duration_ms, synth_all

PLAYER_DIR = Path(__file__).parent / "player"
MAX_LINES = 12


@dataclass
class BuildReport:
    title: str = ""
    duration_ms: int = 0
    scenes: int = 0
    sentences: int = 0
    synthesized: int = 0
    cached: int = 0
    voice: str = ""
    target_min: float | None = None
    out_dir: Path | None = None
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def render(self) -> str:
        lines: list[str] = []
        if self.errors:
            lines.append(f"ERRORI ({len(self.errors)}): nessun file scritto")
            lines += [f"  {e}" for e in self.errors[:7]]
            if len(self.errors) > 7:
                lines.append(f"  … altri {len(self.errors) - 7}")
        else:
            m, s = divmod(round(self.duration_ms / 1000), 60)
            lines.append(f"Lezione «{self.title}»: {m}:{s:02d} · {self.scenes} slide · {self.sentences} frasi")
            if self.target_min:
                over = self.duration_ms / (self.target_min * 60_000) - 1
                if abs(over) > 0.10:
                    t = round(self.target_min * 60)
                    lines.append(f"Durata fuori obiettivo: obiettivo {t // 60}:{t % 60:02d}, reale {m}:{s:02d} ({over:+.0%}): "
                                 f"{'taglia' if over > 0 else 'aggiungi'} circa {abs(round(over / (1 + over) * 100))}% del parlato")
            lines.append(f"Voce {self.voice}: {self.synthesized} frasi nuove, {self.cached} da cache")
            lines.append(f"Pronta: {self.out_dir / 'index.html'}")
        if self.warnings:
            room = max(MAX_LINES - len(lines) - 1, 1)
            lines.append(f"Avvisi ({len(self.warnings)}):")
            lines += [f"  {w}" for w in self.warnings[:room - 1]]
            if len(self.warnings) > room - 1:
                lines.append(f"  … altri {len(self.warnings) - (room - 1)}")
        return "\n".join(lines[:MAX_LINES])


def slugify(text: str) -> str:
    ascii_ = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_.lower()).strip("-") or "lezione"


def load_pron(folder: Path) -> dict[str, str]:
    path = folder / "pronuncia.txt"
    pron: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                pron[k.strip()] = v.strip()
    return pron


def build_lesson(script: Path, out_dir: Path, tts: TTS | None = None) -> BuildReport:
    script, out_dir = Path(script), Path(out_dir)
    rep = BuildReport()
    try:
        lesson = parse_script(script.read_text(encoding="utf-8"))
    except ScriptError as e:
        rep.errors.append(str(e))
        return rep
    if not lesson.predict:
        for sc in lesson.scenes:
            sc.items = [i for i in sc.items if not isinstance(i, Predict)]
    lesson = expand_auto_narration(lesson)
    for issue in lint(lesson):
        (rep.errors if issue.level == "error" else rep.warnings).append(f"riga {issue.line}: {issue.msg}")
    items = flatten_items(lesson)
    if not rep.errors and not items:
        rep.errors.append("nessuna frase da pronunciare: scrivi del parlato sotto un titolo `# ...`")
    if rep.errors:
        return rep
    lesson.title = lesson.title or script.stem
    rep.title, rep.voice, rep.target_min = lesson.title, lesson.voice, lesson.target_min
    pron = load_pron(script.parent)
    spoken = [speak(i.parts if isinstance(i, Sentence) else i.question, pron) for i in items]

    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        cached = CachedTTS(tts or EdgeTTS(Path(tmp) / "edge"), out_dir / ".cache")
        try:
            synths = asyncio.run(synth_all(cached, [(s.text, lesson.voice, lesson.rate) for s in spoken]))
        except Exception as e:  # rete assente, servizio non raggiungibile...
            rep.errors.append(f"sintesi vocale fallita ({type(e).__name__}: {e}). "
                              "Rilancia il comando: riparte dalle frasi già in cache.")
            return rep
        rep.synthesized, rep.cached = cached.misses, cached.hits

        compiled = {}
        for sc in lesson.scenes:
            for obj in sc.objects:
                compiled[obj.name] = {**compile_object(obj), "scene": sc.id}
        tl = build_timeline(lesson, spoken, synths, make_dwell(compiled), TimingParams())
        rep.warnings += tl.warnings

        slug = slugify(lesson.title)
        target = out_dir / slug
        target.mkdir(parents=True, exist_ok=True)
        entries: list[Path | int] = []
        for sy, gap in zip(synths, tl.gaps):
            entries += [sy.mp3, gap]
        concat_audio(entries, target / "audio.mp3")
        drift = abs(audio_duration_ms(target / "audio.mp3") - tl.total_ms)
        if drift > 150:
            rep.warnings.append(f"audio e tempi differiscono di {drift} ms: gli effetti potrebbero slittare")

    data = {"title": lesson.title, **tl.to_json(), "objects": compiled, "study": study_data(lesson)}
    shutil.copytree(PLAYER_DIR, target, dirs_exist_ok=True)
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = (PLAYER_DIR / "index.html").read_text(encoding="utf-8").replace("__LESSON_JSON__", blob)
    (target / "index.html").write_text(html, encoding="utf-8")
    (target / "lesson.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    (target / "study.md").write_text(study_sheet(lesson), encoding="utf-8")
    rep.duration_ms, rep.scenes, rep.sentences, rep.out_dir = tl.total_ms, len(lesson.scenes), len(items), target
    return rep
