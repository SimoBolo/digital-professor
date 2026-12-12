"""Tipi di oggetto della lezione: validazione e compilazione in JSON per il player."""
from __future__ import annotations

import ast
import copy
import re
from typing import Callable

from .model import Lesson, Obj, RefTok, Sentence, Text

DWELL_BASE = 1200
DWELL_PER_CHAR = 60
STEPPED = {"proof", "punti", "compare"}
FUNCS = {"sin": 1, "cos": 1, "tan": 1, "exp": 1, "ln": 1, "sqrt": 1, "abs": 1, "asin": 1, "acos": 1,
         "atan": 1, "sinh": 1, "cosh": 1, "tanh": 1, "log10": 1, "log2": 1, "step": 1, "rect": 1, "tri": 1,
         "sinc": 1, "sgn": 1, "floor": 1, "min": 2, "max": 2, "atan2": 2}
CONSTS = {"pi", "e"}


class BlockError(ValueError):
    pass


def dwell_text(s: str) -> int:
    return DWELL_BASE + DWELL_PER_CHAR * len(s)


def _balanced(s: str, what: str) -> None:
    depth = 0
    for c in re.sub(r"\\[{}]", "", s):
        depth += {"{": 1, "}": -1}.get(c, 0)
        if depth < 0:
            break
    if depth != 0:
        raise BlockError(f"graffe non bilanciate in {what}: {s[:40]}")


def _num(s: str) -> int | float:
    f = float(s)
    return int(f) if f == int(f) else f


def _group(s: str, i: int) -> tuple[str, int]:
    if i >= len(s) or s[i] != "{":
        raise BlockError(r"\part richiede due gruppi: \part{id}{formula}")
    depth, j = 1, i + 1
    while j < len(s) and depth:
        depth += {"{": 1, "}": -1}.get(s[j], 0)
        j += 1
    if depth:
        raise BlockError("graffe non bilanciate in \\part")
    return s[i + 1:j - 1], j


def _parts(latex: str, html: bool) -> tuple[str, list[str]]:
    out, ids, i = [], [], 0
    while True:
        j = latex.find(r"\part{", i)
        if j < 0:
            out.append(latex[i:])
            return "".join(out), ids
        out.append(latex[i:j])
        pid, k = _group(latex, j + 5)
        body, i = _group(latex, k)
        inner, inner_ids = _parts(body, html)
        ids += [pid] + inner_ids
        out.append(rf"\htmlClass{{part-{pid}}}{{{inner}}}" if html else inner)


def validate_expr(expr: str, variables: tuple[str, ...] = ("x",)) -> str | None:
    """None se l'espressione e' valida per il grafico, altrimenti il messaggio d'errore."""
    src = expr.replace("^", "**")
    src = re.sub(r"(\d)\s*([A-Za-z(])", r"\1*\2", src)
    src = re.sub(r"(\))\s*([A-Za-z0-9(])", r"\1*\2", src)
    try:
        tree = ast.parse(src, mode="eval")
    except SyntaxError:
        return f"espressione non valida: {expr}"
    for node in ast.walk(tree):
        if isinstance(node, (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Load, ast.Add, ast.Sub,
                             ast.Mult, ast.Div, ast.Pow, ast.UAdd, ast.USub)):
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            continue
        if isinstance(node, ast.Name) and (node.id in variables or node.id in CONSTS or node.id in FUNCS):
            continue
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                and FUNCS.get(node.func.id) == len(node.args) and not node.keywords:
            continue
        return f"espressione non ammessa: {expr} (variabile: {', '.join(variables)}; funzioni: {', '.join(FUNCS)})"
    return None


def _def(obj: Obj) -> dict:
    m = re.match(r'^"([^"]+)"\s*(?:\$(.+?)\$)?\s*(.*)$', obj.args)
    if not m:
        raise BlockError('def: serve `"Termine" $formula$ testo`')
    term, latex, text = m.group(1), m.group(2) or "", m.group(3)
    _balanced(latex, "def")
    return {"term": term, "latex": latex, "text": text, "dwell_ms": dwell_text(latex or text)}


def _formula(obj: Obj) -> dict:
    m = re.match(r"^\$(.+)\$\s*(?:\|\s*(.*))?$", obj.args)
    if not m:
        raise BlockError("formula: serve `$latex$ | id: legenda; ...`")
    raw = m.group(1)
    _balanced(raw, "formula")
    html, ids = _parts(raw, True)
    plain, _ = _parts(raw, False)
    legend = {}
    for chunk in (m.group(2) or "").split(";"):
        if ":" in chunk:
            k, v = chunk.split(":", 1)
            legend[k.strip()] = v.strip()
    return {"latex": html, "plain": plain, "parts": ids, "legend": legend,
            "dwell_ms": dwell_text(plain)}


def _proof(obj: Obj) -> dict:
    m = re.match(r'^"([^"]*)"', obj.args)
    steps = []
    for line in obj.body:
        latex, _, reason = line.rpartition(" | ") if " | " in line else (line, "", "")
        _balanced(latex, "proof")
        steps.append({"latex": latex.strip(), "reason": reason.strip(), "dwell_ms": dwell_text(latex.strip())})
    if not steps:
        raise BlockError("proof: servono righe `LaTeX | motivazione`")
    widest = max(len(re.sub(r"\\[A-Za-z]+|[{}_^\\]", "", st["latex"])) for st in steps)
    return {"title": m.group(1) if m else "", "steps": steps, "stack": widest > 30,
            "step_dwell": [s["dwell_ms"] for s in steps], "dwell_ms": steps[0]["dwell_ms"]}


def _split_top(s: str) -> list[str]:
    """Spezza sugli spazi fuori dalle parentesi (cosi' `g~cos(2*t + 1)` resta un token)."""
    out, cur, depth = [], "", 0
    for c in s:
        depth += {"(": 1, ")": -1, "[": 1, "]": -1}.get(c, 0)
        if c.isspace() and depth <= 0:
            if cur:
                out.append(cur)
            cur = ""
        else:
            cur += c
    if cur:
        out.append(cur)
    return out


def _pair(v: str, what: str) -> list:
    vals = [_num(x) for x in v.split(",")]
    if len(vals) != 2:
        raise BlockError(f"plot: «{what}» vuole due coordinate")
    return vals


def _plot(obj: Obj) -> dict:
    m = re.search(r"(?:^|\s+)([xt]):\[\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\]", obj.args)
    if not m:
        raise BlockError("plot: manca il dominio `x:[a,b]` (o `t:[a,b]`)")
    var = m.group(1)
    head = obj.args[:m.start()].strip()
    out: dict = {"mode": "fn", "var": var, "xmin": _num(m.group(2)), "xmax": _num(m.group(3)),
                 "points": {}, "lines": {}, "tangents": {}, "areas": {}, "hlines": {}, "vlines": {},
                 "vectors": {}, "segs": {}, "circles": {}, "curves": {}, "equal": False,
                 "dwell_ms": 600, "sub_dwell_ms": 500}
    if head in ("", "none"):
        out["mode"] = "none"
    elif head.startswith("param:") or head.startswith("campo:"):
        kind, body = head.split(":", 1)
        body = body.strip()
        if not (body.startswith("(") and body.endswith(")")):
            raise BlockError(f"plot: {kind}:(fx,fy) richiede due componenti tra parentesi")
        comps = [c.strip() for c in re.split(r",(?![^()]*\))", body[1:-1])]
        if len(comps) != 2 or not all(comps):
            raise BlockError(f"plot: {kind}:(fx,fy) richiede due componenti")
        names = ("x", "y") if kind == "campo" else (var,)
        for c in comps:
            if (err := validate_expr(c, names)):
                raise BlockError(err)
        out.update(mode="field" if kind == "campo" else "param", fx=comps[0], fy=comps[1])
    elif head.startswith("polar:"):
        expr = head[6:].strip()
        if (err := validate_expr(expr, (var,))):
            raise BlockError(err)
        out.update(mode="polar", expr=expr)
    else:
        if (err := validate_expr(head, (var,))):
            raise BlockError(err)
        out["expr"] = head
    rest = obj.args[m.end():]
    for tok in _split_top(rest):
        if tok == "equal":
            out["equal"] = True
        elif (t := re.fullmatch(r"([xy])l:(.+)", tok)):
            out[t.group(1) + "l"] = t.group(2).replace("_", " ")
        elif (t := re.fullmatch(r"y:\[\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\]", tok)):
            out["ymin"], out["ymax"] = _num(t.group(1)), _num(t.group(2))
        elif (t := re.fullmatch(r"(\w+)~(.+)", tok)):
            if out["mode"] != "fn":
                raise BlockError("plot: le curve aggiuntive `nome~espressione` valgono solo con una funzione y=f")
            if (err := validate_expr(t.group(2), (var,))):
                raise BlockError(err)
            out["curves"][t.group(1)] = t.group(2)
        elif (t := re.fullmatch(r"(\w+)=\(([^)]*)\)", tok)):
            vals = [_num(v) for v in t.group(2).split(",")]
            if len(vals) == 1 and out["mode"] in ("param", "polar", "none", "field"):
                raise BlockError(f"plot: il punto «{t.group(1)}» ha bisogno di x e y in un grafico {out['mode']}")
            out["points"][t.group(1)] = {"x": vals[0], **({"y": vals[1]} if len(vals) > 1 else {})}
        elif (t := re.fullmatch(r"(\w+):(-?[\d.]+)\.\.(-?[\d.]+)", tok)):
            out["areas"][t.group(1)] = [_num(t.group(2)), _num(t.group(3))]
        elif (t := re.fullmatch(r"(\w+):([xy])=(-?[\d.]+)", tok)):
            out["vlines" if t.group(2) == "x" else "hlines"][t.group(1)] = _num(t.group(3))
        elif (t := re.fullmatch(r"(\w+):\(([^)]*)\)->\(([^)]*)\)", tok)):
            out["vectors"][t.group(1)] = [_pair(t.group(2), tok), _pair(t.group(3), tok)]
        elif (t := re.fullmatch(r"(\w+):\(([^)]*)\)--\(([^)]*)\)", tok)):
            out["segs"][t.group(1)] = [_pair(t.group(2), tok), _pair(t.group(3), tok)]
        elif (t := re.fullmatch(r"(\w+):circle\(([^)]*)\)", tok)):
            vals = [_num(v) for v in t.group(2).split(",")]
            if len(vals) != 3:
                raise BlockError("plot: circle(cx,cy,r) vuole tre numeri")
            out["circles"][t.group(1)] = vals
        elif (t := re.fullmatch(r"(\w+):(\w+)-(\w+)", tok)):
            out["lines"][t.group(1)] = [t.group(2), t.group(3)]
        elif (t := re.fullmatch(r"(\w+):(\w+)", tok)):
            out["tangents"][t.group(1)] = t.group(2)
        else:
            raise BlockError(f"plot: argomento non valido «{tok}»")
    if out["mode"] in ("field", "none") and "ymin" not in out:
        raise BlockError(f"plot: un grafico {out['mode']} richiede anche `y:[c,d]`")
    if out["mode"] != "fn" and (out["lines"] or out["tangents"] or out["areas"]):
        raise BlockError("plot: secanti, tangenti e aree valgono solo con una funzione y=f")
    return out


def _triple(v: str, what: str) -> list:
    vals = [_num(x) for x in v.split(",")]
    if len(vals) != 3:
        raise BlockError(f"surf: «{what}» vuole tre coordinate")
    return vals


def _surf(obj: Obj) -> dict:
    ranges = {k: (a, b) for k, a, b in re.findall(r"(?:^|\s)([xyzt]):\[\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\]", obj.args)}
    if "x" not in ranges or "y" not in ranges:
        raise BlockError("surf: servono i domini `x:[a,b] y:[c,d]`")
    first = re.search(r"(?:^|\s)[xyzt]:\[", obj.args)
    head = obj.args[:first.start()].strip()
    out: dict = {"expr": None, "xmin": _num(ranges["x"][0]), "xmax": _num(ranges["x"][1]),
                 "ymin": _num(ranges["y"][0]), "ymax": _num(ranges["y"][1]),
                 "elev": 28, "azim": -58, "spin": False, "points": {}, "vectors": {}, "curves": {},
                 "trange": [0, 6.2832], "dwell_ms": 700, "sub_dwell_ms": 500}
    if "z" in ranges:
        out["zmin"], out["zmax"] = _num(ranges["z"][0]), _num(ranges["z"][1])
    if "t" in ranges:
        out["trange"] = [_num(ranges["t"][0]), _num(ranges["t"][1])]
    if head and head != "none":
        if (err := validate_expr(head, ("x", "y"))):
            raise BlockError(err)
        out["expr"] = head
    rest = re.sub(r"(?:^|\s)[xyzt]:\[[^\]]*\]", " ", obj.args[len(head):] if head else obj.args)
    for tok in _split_top(rest):
        if tok == "ruota":
            out["spin"] = True
        elif (t := re.fullmatch(r"vista:(-?[\d.]+),(-?[\d.]+)", tok)):
            out["elev"], out["azim"] = _num(t.group(1)), _num(t.group(2))
        elif (t := re.fullmatch(r"(\w+)~\((.*)\)", tok)):
            comps = [c.strip() for c in re.split(r",(?![^()]*\))", t.group(2))]
            if len(comps) != 3:
                raise BlockError(f"surf: la curva «{t.group(1)}» vuole tre componenti (x,y,z)")
            for c in comps:
                if (err := validate_expr(c, ("t",))):
                    raise BlockError(err)
            out["curves"][t.group(1)] = comps
        elif (t := re.fullmatch(r"(\w+)=\(([^)]*)\)", tok)):
            vals = [_num(v) for v in t.group(2).split(",")]
            if len(vals) not in (2, 3):
                raise BlockError(f"surf: il punto «{t.group(1)}» vuole (x,y) o (x,y,z)")
            if len(vals) == 2 and out["expr"] is None:
                raise BlockError(f"surf: il punto «{t.group(1)}» senza z richiede una superficie")
            out["points"][t.group(1)] = vals
        elif (t := re.fullmatch(r"(\w+):\(([^)]*)\)->\(([^)]*)\)", tok)):
            out["vectors"][t.group(1)] = [_triple(t.group(2), tok), _triple(t.group(3), tok)]
        else:
            raise BlockError(f"surf: argomento non valido «{tok}»")
    return out


def _node(tok: str) -> tuple[str, str | None, str]:
    """`id`, `id[Etichetta]` (riquadro) o `id(Etichetta)` (cerchio) -> (id, etichetta, forma)."""
    tok = tok.strip().strip('"')
    if (m := re.fullmatch(r"(\w+)\[(.+)\]", tok)):
        return m.group(1), m.group(2).strip(), "box"
    if (m := re.fullmatch(r"(\w+)\((.+)\)", tok)):
        return m.group(1), m.group(2).strip(), "circle"
    return tok, None, "box"


def _diagram(obj: Obj) -> dict:
    nodes: list[str] = []
    labels: dict[str, str] = {}
    shapes: dict[str, str] = {}
    edges: list[list[str]] = []
    for line in [obj.args, *obj.body]:
        if not line.strip():
            continue
        chain = [n.strip() for n in line.split("->")]
        if len(chain) < 2 or not all(chain):
            raise BlockError(f"diagram: catena non valida «{line}»")
        ids = []
        for tok in chain:
            nid, label, shape = _node(tok)
            ids.append(nid)
            if nid not in nodes:
                nodes.append(nid)
            if label:
                labels[nid] = label
            if shape != "box":
                shapes[nid] = shape
        edges += [[a, b] for a, b in zip(ids, ids[1:])]
    if not edges:
        raise BlockError("diagram: serve `A -> B`")
    return {"nodes": nodes, "edges": edges, "labels": labels, "shapes": shapes,
            "dwell_ms": 800, "sub_dwell_ms": 600}


def _compare(obj: Obj) -> dict:
    m = re.match(r'^"([^"]*)"\s*\|\s*"([^"]*)"', obj.args)
    if not m:
        raise BlockError('compare: serve `"X" | "Y"`')
    rows = []
    for line in obj.body:
        cells = [c.strip() for c in line.split(" | ")]
        if len(cells) != 3:
            raise BlockError(f"compare: riga `voce | a | b` attesa, trovata «{line}»")
        rows.append({"label": cells[0], "a": cells[1], "b": cells[2],
                     "dwell_ms": dwell_text(cells[1] + cells[2])})
    if not rows:
        raise BlockError("compare: servono righe `voce | a | b`")
    return {"left": m.group(1), "right": m.group(2), "rows": rows,
            "step_dwell": [r["dwell_ms"] for r in rows], "dwell_ms": rows[0]["dwell_ms"]}


def _punti(obj: Obj) -> dict:
    items = [ln[1:].strip() if ln.startswith("-") else ln for ln in obj.body]
    if not items:
        raise BlockError("punti: servono righe `- testo`")
    m = re.match(r'^"([^"]*)"', obj.args)
    dw = [dwell_text(i) for i in items]
    return {"title": m.group(1) if m else "", "items": items, "step_dwell": dw, "dwell_ms": dw[0]}


def _figura(obj: Obj) -> dict:
    svg = "\n".join(obj.body)
    if "<svg" not in svg:
        raise BlockError("figura: serve un elemento <svg>")
    return {"svg": svg, "ids": re.findall(r'\bid="([^"]+)"', svg), "dwell_ms": 800, "sub_dwell_ms": 400}


COMPILERS = {"def": _def, "formula": _formula, "proof": _proof, "plot": _plot,
             "diagram": _diagram, "surf": _surf, "compare": _compare, "punti": _punti, "figura": _figura}


def compile_object(obj: Obj) -> dict:
    fn = COMPILERS.get(obj.kind)
    if fn is None:
        raise BlockError(f"tipo sconosciuto «{obj.kind}» (tipi: {', '.join(COMPILERS)})")
    return {"name": obj.name, "kind": obj.kind, "label": obj.label, **fn(obj)}


def dwell_for(compiled: dict, sub: str | None, step: int | None = None) -> int:
    kind = compiled["kind"]
    if kind in STEPPED:
        if sub is not None and sub.isdigit():
            step = int(sub)
        n = min(max(step or 1, 1), len(compiled["step_dwell"]))
        return compiled["step_dwell"][n - 1]
    if sub is None:
        return compiled["dwell_ms"]
    if kind == "formula":
        return 1500 + 40 * len(compiled["legend"].get(sub, ""))
    return compiled.get("sub_dwell_ms", 0)


def make_dwell(compiled: dict[str, dict]) -> Callable[[str, str | None], int]:
    """Funzione dwell(nome, sub) con contatore dei passi (da chiamare in ordine cronologico)."""
    counters: dict[str, int] = {}

    def dwell(name: str, sub: str | None) -> int:
        c = compiled.get(name)
        if c is None:
            return 0
        step = None
        if c["kind"] in STEPPED and sub is None:
            counters[name] = counters.get(name, 0) + 1
            step = counters[name]
        return dwell_for(c, sub, step)

    return dwell


def expand_auto_narration(lesson: Lesson) -> Lesson:
    """Un `proof` mai referenziato nella scena viene narrato dalle sue motivazioni."""
    out = copy.deepcopy(lesson)
    for scene in out.scenes:
        used = {p.name for it in scene.items
                for p in (it.parts if isinstance(it, Sentence) else it.question) if isinstance(p, RefTok)}
        for obj in scene.objects:
            if obj.kind != "proof" or obj.name in used:
                continue
            steps = compile_object(obj)["steps"]
            for i, st in enumerate(steps):
                text = st["reason"].rstrip(".") + "." if st["reason"] else "Passo successivo."
                scene.items.append(Sentence([RefTok(obj.name, None, None, False, obj.line), Text(text)],
                                            scene.id, obj.line, para_end=i == len(steps) - 1, auto=True))
    return out
