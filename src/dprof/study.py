"""Scheda di studio (termini e formule) generata dai blocchi della lezione."""
from __future__ import annotations

from .blocks import BlockError, compile_object
from .model import Lesson


def study_sheet(lesson: Lesson) -> str:
    lines = [f"# {lesson.title or 'Lezione'}", ""]
    for scene in lesson.scenes:
        terms, formulas = [], []
        for obj in scene.objects:
            try:
                c = compile_object(obj)
            except BlockError:
                continue
            if c["kind"] == "def":
                extra = f" — ${c['latex']}$" if c["latex"] else ""
                terms.append(f"- **{c['term']}**{extra}" + (f": {c['text']}" if c["text"] else ""))
            elif c["kind"] == "formula":
                leg = "; ".join(f"{k}: {v}" for k, v in c["legend"].items())
                formulas.append(f"- ${c['plain']}$" + (f" — {leg}" if leg else ""))
            elif c["kind"] == "proof":
                formulas.append(f"- **{c['title'] or 'Dimostrazione'}**")
                formulas += [f"  - ${s['latex']}$" + (f" — {s['reason']}" if s["reason"] else "")
                             for s in c["steps"]]
        if not (terms or formulas):
            continue
        lines += [f"## {scene.title or scene.id}", ""]
        if terms:
            lines += ["### Termini", *terms, ""]
        if formulas:
            lines += ["### Formule", *formulas, ""]
    return "\n".join(lines).rstrip() + "\n"


def study_data(lesson: Lesson) -> list[dict]:
    """Termini e formule per il pannello del player, raggruppati per scena."""
    out = []
    for scene in lesson.scenes:
        items = []
        for obj in scene.objects:
            try:
                c = compile_object(obj)
            except BlockError:
                continue
            if c["kind"] == "def":
                items.append({"title": c["term"], "latex": c["latex"], "text": c["text"]})
            elif c["kind"] == "formula":
                items.append({"title": "Formula", "latex": c["plain"],
                              "lines": [f"{k}: {v}" for k, v in c["legend"].items()]})
            elif c["kind"] == "proof":
                items.append({"title": c["title"] or "Dimostrazione",
                              "lines": [f"${s['latex']}$" + (f" — {s['reason']}" if s["reason"] else "")
                                        for s in c["steps"]]})
        if items:
            out.append({"scene": scene.title or scene.id, "items": items})
    return out
