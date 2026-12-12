"""Controlli sullo script: errori con numero di riga, mai eccezioni."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

from .blocks import STEPPED, BlockError, compile_object
from .model import Lesson, Predict, RefTok, Sentence

MAX_VISIBLE = 3
CRUMBLE = 0.62  # sotto questo fattore di riduzione stimato, la slide e' troppo piena


def _tex_len(latex: str) -> int:
    return len(re.sub(r"\\[A-Za-z]+|[{}_^\\]", "", latex))


def _natural_size(c: dict, cell_w: float) -> tuple[float, float]:
    """(larghezza, altezza) stimate in px a dimensione naturale; larghezza 0 = si adatta da solo."""
    kind = c["kind"]
    cpl = max(cell_w / 15, 8)  # caratteri per riga a 30px
    if kind == "formula":
        lines = c["plain"].split("\\\\")
        return 27 * max(_tex_len(ln) for ln in lines), 90 * len(lines) + 38 * len(c["legend"])
    if kind == "proof":
        return 28 * max(_tex_len(s["latex"]) for s in c["steps"]) / 0.56, 40 + 78 * len(c["steps"])
    if kind == "punti":
        return 0, 40 + sum(42 * math.ceil(len(i) / cpl) + 24 for i in c["items"])
    if kind == "compare":
        return 0, 52 + sum(64 * math.ceil(max(len(r["a"]), len(r["b"])) / (cpl / 2.2)) for r in c["rows"])
    if kind == "def":
        return 27 * _tex_len(c["latex"]) * 0.68, 100 + (110 if c["latex"] else 0) + 42 * math.ceil(len(c["text"]) / cpl)
    return 0, min(440, cell_w * 0.58)


def crowd_zoom(visible: list[dict]) -> float:
    """Fattore di riduzione stimato (1 = nessuna) per gli oggetti visibili insieme, nell'ordine di comparsa."""
    n = len(visible)
    if n == 0:
        return 1.0
    cells = {1: [(1136, 440)], 2: [(554, 440)] * 2}.get(n, [(640, 440), (480, 206), (480, 206)] + [(480, 150)] * max(n - 3, 0))
    z = 1.0
    for c, (cw, ch) in zip(visible, cells):
        w, h = _natural_size(c, cw)
        z = min(z, ch / h if h else 1, cw / w if w else 1)
    return min(z, 1.0)


@dataclass
class Issue:
    level: str  # "error" | "warn"
    line: int
    msg: str


def _subs(c: dict) -> set[str]:
    kind = c["kind"]
    if kind in ("plot", "surf"):
        return {k for key in ("points", "lines", "tangents", "areas", "hlines", "vlines", "vectors", "segs", "circles", "curves") if key in c
                for k in c[key]}
    if kind == "formula":
        return set(c["parts"])
    if kind == "diagram":
        return set(c["nodes"])
    if kind == "figura":
        return set(c["ids"])
    return set()


def _steps(c: dict) -> int:
    return len(c.get("step_dwell", []))


def lint(lesson: Lesson) -> list[Issue]:
    out: list[Issue] = []
    declared: dict[str, tuple[str, int]] = {}  # nome -> (scena, riga)
    compiled: dict[str, dict] = {}
    for scene in lesson.scenes:
        for obj in scene.objects:
            if obj.name in declared:
                out.append(Issue("error", obj.line, f"oggetto «{obj.name}» già dichiarato (riga {declared[obj.name][1]})"))
                continue
            declared[obj.name] = (scene.id, obj.line)
            try:
                compiled[obj.name] = compile_object(obj)
            except BlockError as e:
                out.append(Issue("error", obj.line, f"{obj.name}: {e}"))
    referenced: set[str] = set()
    for scene in lesson.scenes:
        visible: list[str] = []
        warned = False
        crowd_warned = False
        plain_refs: dict[str, int] = {}
        for item in scene.items:
            parts = item.parts if isinstance(item, Sentence) else item.question
            if isinstance(item, Predict) and not item.answer.strip():
                out.append(Issue("error", item.line, "previsione senza risposta"))
            for ref in (p for p in parts if isinstance(p, RefTok)):
                where = declared.get(ref.name)
                if where is None or where[0] != scene.id:
                    msg = (f"oggetto «{ref.name}» non dichiarato in questa scena" if where is None else
                           f"oggetto «{ref.name}» dichiarato in un'altra scena ({where[0]})")
                    out.append(Issue("error", ref.line, msg))
                    continue
                referenced.add(ref.name)
                c = compiled.get(ref.name)
                if ref.hide:
                    if ref.name in visible:
                        visible.remove(ref.name)
                    continue
                is_new = ref.name not in visible
                if is_new:
                    visible.append(ref.name)
                if len(visible) > MAX_VISIBLE and not warned:
                    warned = True
                    out.append(Issue("warn", ref.line, f"scena «{scene.title or scene.id}»: "
                                     f"{len(visible)} oggetti visibili insieme (consigliati al massimo {MAX_VISIBLE})"))
                if is_new and not crowd_warned and len(visible) > 1:
                    z = crowd_zoom([compiled[n] for n in visible if n in compiled])
                    if z < CRUMBLE:
                        crowd_warned = True
                        out.append(Issue("warn", ref.line, f"slide «{scene.title or scene.id}» troppo piena (riduzione stimata al {z:.0%}): "
                                         "nascondi gli oggetti già spiegati con {-nome} o spezza la slide"))
                if c is None:
                    continue
                subs = _subs(c)
                if ref.sub is not None:
                    if c["kind"] in STEPPED:
                        if not ref.sub.isdigit() or not 1 <= int(ref.sub) <= _steps(c):
                            out.append(Issue("error", ref.line, f"«{ref.name}» ha {_steps(c)} passi, «{ref.sub}» non valido"))
                    elif ref.sub not in subs:
                        out.append(Issue("error", ref.line, f"«{ref.name}» non ha «{ref.sub}» (disponibili: {', '.join(sorted(subs)) or 'nessuno'})"))
                elif c["kind"] in STEPPED:
                    plain_refs[ref.name] = plain_refs.get(ref.name, 0) + 1
                if ref.target is not None and ref.target not in subs:
                    out.append(Issue("error", ref.line, f"«{ref.name}»: destinazione «{ref.target}» inesistente"))
        for name, n in plain_refs.items():
            if n > _steps(compiled[name]):
                out.append(Issue("warn", declared[name][1], f"«{name}» è richiamato {n} volte ma ha {_steps(compiled[name])} passi"))
    for name, (_, line) in declared.items():
        if name not in referenced:
            out.append(Issue("warn", line, f"oggetto «{name}» mai mostrato (nessun riferimento nel parlato)"))
    return out
