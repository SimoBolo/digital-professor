"""Allineamento parole/riferimenti, timeline degli eventi e audio concatenato."""
from __future__ import annotations

import re
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from .model import Lesson, Predict, RefTok, Sentence
from .speech import Spoken
from .tts import Synth, WordTime


@dataclass
class TimingParams:
    anticipation_ms: int = 120
    sentence_gap_ms: int = 250
    paragraph_gap_ms: int = 700
    predict_ms: int = 6000
    answer_ms: int = 2000  # tempo per leggere la risposta prima di riprendere


@dataclass
class Event:
    t_ms: int
    op: str  # scene | ref | hide | predict | answer
    scene: str
    target: str | None = None
    sub: str | None = None
    arg: str | None = None


@dataclass
class Timeline:
    events: list[Event] = field(default_factory=list)
    sentences: list[dict] = field(default_factory=list)
    scenes: list[dict] = field(default_factory=list)
    gaps: list[int] = field(default_factory=list)
    total_ms: int = 0
    warnings: list[str] = field(default_factory=list)

    def to_json(self) -> dict:
        return {"events": [asdict(e) for e in self.events], "sentences": self.sentences,
                "scenes": self.scenes, "total_ms": self.total_ms}


def flatten_items(lesson: Lesson) -> list[Sentence | Predict]:
    return [item for scene in lesson.scenes for item in scene.items]


def _norm(w: str) -> str:
    return re.sub(r"\W+", "", w.lower())


def align(spoken_words: list[str], tts_words: list[WordTime]) -> list[int | None]:
    """Per ogni parola parlata, l'indice della parola corrispondente nei tempi TTS."""
    out: list[int | None] = []
    j = 0
    for w in spoken_words:
        n = _norm(w)
        found = None
        if n:
            for k in range(j, min(j + 4, len(tts_words))):
                if _norm(tts_words[k].text) == n:
                    found = k
                    break
        out.append(found)
        if found is not None:
            j = found + 1
    return out


def build_timeline(lesson: Lesson, spoken: list[Spoken], synths: list[Synth],
                   dwell_ms: Callable[[str, str | None], int],
                   params: TimingParams | None = None) -> Timeline:
    """`spoken` e `synths` sono indicizzati come `flatten_items(lesson)`."""
    p = params or TimingParams()
    tl = Timeline()
    cursor, k = 0, 0
    for scene in lesson.scenes:
        tl.scenes.append({"id": scene.id, "title": scene.title, "start_ms": cursor})
        tl.events.append(Event(cursor, "scene", scene.id))
        for item in scene.items:
            sp, sy = spoken[k], synths[k]
            start, end = cursor, cursor + sy.duration_ms
            if isinstance(item, Predict):
                tl.events.append(Event(start, "predict", scene.id, arg=sp.text))
                tl.events.append(Event(end + p.predict_ms, "answer", scene.id, arg=item.answer))
                gap = p.predict_ms + p.answer_ms
            else:
                match = align(sp.words, sy.words)
                need = 0
                refs = [x for x in item.parts if isinstance(x, RefTok)]
                for j, ref in enumerate(refs):
                    wi = sp.ref_at[j]
                    if wi >= len(sp.words):
                        t = max(start, end - p.anticipation_ms)
                    elif match[wi] is None:
                        tl.warnings.append(
                            f"frase {k + 1}: parola «{sp.words[wi]}» non trovata nei tempi, "
                            f"riferimento {{{ref.name}}} ancorato all'inizio della frase")
                        t = start
                    else:
                        t = max(start, start + sy.words[match[wi]].start_ms - p.anticipation_ms)
                    if ref.hide:
                        tl.events.append(Event(t, "hide", scene.id, target=ref.name))
                    else:
                        tl.events.append(Event(t, "ref", scene.id, ref.name, ref.sub, ref.target))
                        need = max(need, t + dwell_ms(ref.name, ref.sub))
                base = p.paragraph_gap_ms if item.para_end else p.sentence_gap_ms
                gap = max(base, need - end)
            tl.sentences.append({
                "id": f"t{k}", "scene": scene.id, "kind": "predict" if isinstance(item, Predict) else "sentence",
                "start_ms": start, "end_ms": end, "text": sp.text,
                "words": [{"w": w.text, "s": start + w.start_ms, "e": start + w.end_ms} for w in sy.words]})
            tl.gaps.append(gap)
            cursor = end + gap
            k += 1
    tl.events.sort(key=lambda e: e.t_ms)
    tl.total_ms = cursor
    return tl


def _run_ffmpeg(cmd: list[str]) -> None:
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode:
        raise RuntimeError("ffmpeg ha fallito: " + res.stderr.strip()[-400:])


def _render_chunk(chunk: list[Path | int], wav: Path, tmp: Path) -> None:
    cmd = ["ffmpeg", "-v", "error", "-y"]
    filters, n_in = [], 0
    for i, e in enumerate(chunk):
        if isinstance(e, int):
            filters.append(f"anullsrc=r=24000:cl=mono,atrim=duration={e / 1000:.3f},"
                           f"asetpts=PTS-STARTPTS[a{i}]")
        else:
            cmd += ["-i", str(e)]
            filters.append(f"[{n_in}:a]aresample=24000,aformat=sample_fmts=s16:channel_layouts=mono,"
                           f"asetpts=PTS-STARTPTS[a{i}]")
            n_in += 1
    filters.append("".join(f"[a{i}]" for i in range(len(chunk))) + f"concat=n={len(chunk)}:v=0:a=1[out]")
    script = tmp / f"{wav.stem}.filter"
    script.write_text(";\n".join(filters), encoding="utf-8")
    cmd += ["-/filter_complex", str(script), "-map", "[out]", "-c:a", "pcm_s16le", str(wav)]
    _run_ffmpeg(cmd)


def concat_audio(entries: list[Path | int], out: Path, chunk_size: int = 40) -> None:
    """Concatena mp3 e silenzi (int = ms) in un unico mp3, senza accumulare deriva."""
    entries = [e for e in entries if not (isinstance(e, int) and e <= 0)]
    if not entries:
        raise ValueError("nessun audio da concatenare")
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        wavs = []
        for n in range(0, len(entries), chunk_size):
            wav = tmp / f"chunk{n // chunk_size:04d}.wav"
            _render_chunk(entries[n:n + chunk_size], wav, tmp)
            wavs.append(wav)
        listing = tmp / "list.txt"
        listing.write_text("\n".join("file '" + w.as_posix().replace("'", "'\\''") + "'" for w in wavs),
                           encoding="utf-8")
        _run_ffmpeg(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                     "-c:a", "libmp3lame", "-b:a", "64k", "-ar", "24000", "-ac", "1", str(out)])
