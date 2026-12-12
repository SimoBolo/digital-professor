"""Comando `dprof`: output sempre breve, pensato per essere letto da un agente AI."""
from __future__ import annotations

import argparse
import asyncio
import sys
import webbrowser
from pathlib import Path

from .build import build_lesson
from .model import ScriptError
from .parser import parse_script
from .study import study_sheet
from .tts import TTS

OUTLINE = """Scaletta (da far approvare PRIMA di scrivere la lezione, ~10 righe)
Obiettivo : <cosa deve aver capito lo studente, in una frase>
Dove si blocca: <il punto preciso / cosa confonde>
Prerequisiti : <1-3 concetti, ciascuno con la definizione da dare>
1. <slide: idea + oggetto visivo (formula | proof | plot | diagram | compare | punti)>
2. <slide ...>
3. <slide ...>
Confronto : <due concetti che si somigliano -> blocco compare con esempio>
Esempio   : <un esempio concreto con numeri>
Verifica  : <una domanda `? ... = ...` (prova a prevedere), facoltativa>
Poi: scrivi lesson.dp (vedi `dprof guide`), `dprof build lesson.dp`, correggi solo ciò che il report segnala.
"""


def _say(text: str) -> None:
    print(text)


def _cmd_build(args, tts: TTS | None) -> int:
    script = Path(args.script)
    if not script.exists():
        _say(f"File non trovato: {script}")
        return 2
    rep = build_lesson(script, Path(args.out), tts)
    _say(rep.render())
    return 1 if rep.errors else 0


def _cmd_preview(args, _tts) -> int:
    p = Path(args.path) if args.path else None
    if p is None:
        found = sorted(Path("out").glob("*/index.html"), key=lambda f: f.stat().st_mtime, reverse=True)
        if not found:
            _say("Nessuna lezione in out/: lancia prima `dprof build`.")
            return 2
        p = found[0]
    elif p.is_dir():
        p = p / "index.html"
    if not p.exists():
        _say(f"File non trovato: {p}")
        return 2
    _say(str(p.resolve()))
    if not args.no_open:
        webbrowser.open(p.resolve().as_uri())
    return 0


def _cmd_voices(_args, _tts) -> int:
    import edge_tts

    from .tts import install_windows_ssl

    install_windows_ssl()
    try:
        voices = asyncio.run(edge_tts.list_voices())
    except Exception as e:
        _say(f"Impossibile leggere l'elenco delle voci ({type(e).__name__}): serve la rete.")
        return 1
    for v in voices:
        if v["Locale"].startswith("it-"):
            _say(f"{v['ShortName']}  {v['Gender']}")
    return 0


def _cmd_guide(_args, _tts) -> int:
    _say((Path(__file__).parent / "guide.md").read_text(encoding="utf-8"))
    return 0


def _cmd_outline(_args, _tts) -> int:
    _say(OUTLINE)
    return 0


def _cmd_study(args, _tts) -> int:
    script = Path(args.script)
    if not script.exists():
        _say(f"File non trovato: {script}")
        return 2
    try:
        _say(study_sheet(parse_script(script.read_text(encoding="utf-8"))))
    except ScriptError as e:
        _say(str(e))
        return 1
    return 0


def _cmd_estimate(args, _tts) -> int:
    from .estimate import estimate, fmt_ms

    script = Path(args.script)
    if not script.exists():
        _say(f"File non trovato: {script}")
        return 2
    try:
        lesson = parse_script(script.read_text(encoding="utf-8"))
    except ScriptError as e:
        _say(str(e))
        return 1
    e = estimate(lesson)
    line = f"Stima: {fmt_ms(e.total_s * 1000)} ({e.words} parole parlate, {len(e.scenes)} slide, ±10%)"
    if lesson.target_min:
        over = e.total_s / (lesson.target_min * 60) - 1
        line += f" · obiettivo {fmt_ms(lesson.target_min * 60_000)}"
        if abs(over) > 0.10:
            line += f" ({over:+.0%}): {'taglia' if over > 0 else 'aggiungi'} circa {abs(round(over / (1 + over) * 100))}% del parlato"
    _say(line)
    _say("Per slide: " + " · ".join(f"{i} {fmt_ms(s.seconds * 1000)}" for i, s in enumerate(e.scenes, 1)))
    longest = sorted(enumerate(e.scenes, 1), key=lambda p: -p[1].seconds)[:3]
    _say("Più lunghe: " + " · ".join(f"{i} «{s.title}» {fmt_ms(s.seconds * 1000)}" for i, s in longest))
    return 0


def _lesson_html(arg: str | None) -> Path | None:
    p = Path(arg) if arg else None
    if p is None:
        found = sorted(Path("out").glob("*/index.html"), key=lambda f: f.stat().st_mtime, reverse=True)
        return found[0] if found else None
    return p / "index.html" if p.is_dir() else p


def _cmd_check(args, _tts) -> int:
    from . import check

    p = _lesson_html(args.path)
    if p is None or not p.exists():
        _say("Lezione non trovata: lancia prima `dprof build` o indica la cartella.")
        return 2
    try:
        problems = check.run_check(p)
    except (RuntimeError, ValueError, OSError) as e:
        _say(f"Controllo non riuscito: {e}")
        return 2
    _say(check.render_problems(problems))
    return 1 if problems else 0


def _cmd_shot(args, _tts) -> int:
    from . import check

    p = _lesson_html(args.path)
    if p is None or not p.exists():
        _say("Lezione non trovata: lancia prima `dprof build` o indica la cartella.")
        return 2
    try:
        png = check.shot(p, round(args.at * 1000), Path(args.out))
    except (RuntimeError, OSError) as e:
        _say(f"Schermata non riuscita: {e}")
        return 2
    _say(str(png))
    return 0


def main(argv: list[str] | None = None, tts: TTS | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="dprof", description="Digital Professor: lezioni sincronizzate voce+slide")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="compila uno script .dp in una lezione")
    b.add_argument("script")
    b.add_argument("--out", default="out")
    pv = sub.add_parser("preview", help="apre la lezione nel browser")
    pv.add_argument("path", nargs="?")
    pv.add_argument("--no-open", action="store_true")
    sub.add_parser("voices", help="elenca le voci italiane di Edge TTS")
    sub.add_parser("guide", help="sintassi compatta per agenti AI")
    sub.add_parser("outline", help="modello della scaletta da approvare")
    st = sub.add_parser("study", help="scheda di termini e formule")
    st.add_argument("script")
    ck = sub.add_parser("check", help="controlla il layout di ogni slide (Edge/Chrome senza interfaccia)")
    ck.add_argument("path", nargs="?")
    sh = sub.add_parser("shot", help="schermata della lezione a un dato istante")
    sh.add_argument("path", nargs="?")
    sh.add_argument("--at", type=float, default=0.0, help="secondi dall'inizio")
    sh.add_argument("--out", default="out/shot.png")
    es = sub.add_parser("estimate", help="stima la durata senza sintetizzare la voce")
    es.add_argument("script")
    handlers = {"build": _cmd_build, "preview": _cmd_preview, "voices": _cmd_voices,
                "guide": _cmd_guide, "outline": _cmd_outline, "study": _cmd_study,
                "estimate": _cmd_estimate, "check": _cmd_check, "shot": _cmd_shot}
    _extend(sub, handlers)
    args = ap.parse_args(argv)
    return handlers[args.cmd](args, tts)


def _extend(sub, handlers) -> None:
    """Punto di estensione per i comandi aggiunti da altri moduli (ingest)."""
    try:
        from .ingest import register
    except ImportError:
        return
    register(sub, handlers)
