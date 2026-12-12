"""Parser dello script `.dp` -> Lesson."""
from __future__ import annotations

import re

from .model import (Lesson, Math, Obj, Part, Predict, RefTok, Scene,
                    ScriptError, Sentence, Text)

HEADER_KEYS = {"lezione", "lingua", "voce", "previsione", "velocita", "durata"}
REF_RE = re.compile(r"^(-)?([A-Za-z_]\w*)(?:\.(\w+))?(?:->(\w+))?$")
OBJ_RE = re.compile(r"^@(\w+)\s*=\s*(\w+)\s*(.*)$")
HEADER_RE = re.compile(r"^(\w+):\s*(.*)$")
MATH_MARK, REF_MARK = "", ""
SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=*[A-ZÀÈÉÌÒÙ0-9«\"(])")


def _split_spoken(body: str) -> tuple[str, str | None]:
    """`latex|parlato`: l'override vale solo se dopo l'ultimo `|` c'e' una parola."""
    if "|" in body:
        head, _, tail = body.rpartition("|")
        if re.search(r"[A-Za-zÀ-ÿ]{2,}", tail) and not re.search(r"[\\^_{}]", tail):
            return head, tail.strip()
    return body, None


def tokenize(text: str, line: int) -> list[tuple[Part, int]]:
    out: list[tuple[Part, int]] = []
    i, buf = 0, []

    def flush() -> None:
        if buf:
            out.append((Text("".join(buf)), line))
            buf.clear()

    while i < len(text):
        c = text[i]
        if c == "$":
            j = text.find("$", i + 1)
            if j < 0:
                raise ScriptError("`$` non chiuso", line)
            flush()
            latex, spoken = _split_spoken(text[i + 1:j])
            out.append((Math(latex, spoken), line))
            i = j + 1
        elif c == "{":
            j = text.find("}", i + 1)
            if j < 0:
                raise ScriptError("`{` non chiusa", line)
            m = REF_RE.match(text[i + 1:j].strip())
            if not m:
                raise ScriptError(f"riferimento non valido: {{{text[i + 1:j]}}}", line)
            flush()
            hide, name, sub, target = m.groups()
            out.append((RefTok(name, sub, target, bool(hide), line), line))
            i = j + 1
        else:
            buf.append(c)
            i += 1
    flush()
    return out


def _split_sentences(toks: list[tuple[Part, int]]) -> list[list[tuple[Part, int]]]:
    flat, offsets = [], []
    for part, _ in toks:
        offsets.append(sum(len(f) for f in flat))
        flat.append(part.s if isinstance(part, Text)
                    else MATH_MARK if isinstance(part, Math) else REF_MARK)
    flat_s = "".join(flat)
    cuts = [(m.start(), m.end()) for m in SPLIT_RE.finditer(flat_s)]
    bounds, start = [], 0
    for a, b in cuts:
        bounds.append((start, a))
        start = b
    bounds.append((start, len(flat_s)))
    result = []
    for a, b in bounds:
        seg: list[tuple[Part, int]] = []
        for (part, ln), off in zip(toks, offsets):
            length = len(part.s) if isinstance(part, Text) else 1
            lo, hi = max(a, off), min(b, off + length)
            if lo >= hi:
                continue
            if isinstance(part, Text):
                seg.append((Text(part.s[lo - off:hi - off]), ln))
            else:
                seg.append((part, ln))
        if seg and isinstance(seg[0][0], Text):
            seg[0] = (Text(seg[0][0].s.lstrip()), seg[0][1])
        if seg and isinstance(seg[-1][0], Text):
            seg[-1] = (Text(seg[-1][0].s.rstrip()), seg[-1][1])
        seg = [(p, ln) for p, ln in seg if not (isinstance(p, Text) and not p.s)]
        if seg:
            result.append(seg)
    return result


def _find_unmathed(s: str, sep: str) -> int:
    """Ultima posizione di `sep` fuori da $...$ (-1 se assente)."""
    in_math, pos = False, -1
    for i, c in enumerate(s):
        if c == "$":
            in_math = not in_math
        elif not in_math and s.startswith(sep, i):
            pos = i
    return pos


def parse_script(src: str) -> Lesson:
    lesson = Lesson()
    scene: Scene | None = None
    buf: list[tuple[str, int]] = []
    cur_obj: Obj | None = None
    seen_content = False

    def need_scene(line: int) -> Scene:
        nonlocal scene
        if scene is None:
            scene = Scene(f"s{len(lesson.scenes) + 1}", lesson.title)
            lesson.scenes.append(scene)
        return scene

    def flush(para_end: bool) -> None:
        if not buf:
            return
        sc = need_scene(buf[0][1])
        toks: list[tuple[Part, int]] = []
        for k, (text, ln) in enumerate(buf):
            if k:
                toks.append((Text(" "), ln))
            toks.extend(tokenize(text, ln))
        buf.clear()
        sents = _split_sentences(toks)
        for k, seg in enumerate(sents):
            sc.items.append(Sentence([p for p, _ in seg], sc.id, seg[0][1],
                                     para_end=para_end and k == len(sents) - 1))

    for n, raw in enumerate(src.splitlines(), 1):
        line = raw.rstrip()
        stripped = line.strip()
        if cur_obj is not None and line[:1] in (" ", "\t") and stripped:
            cur_obj.body.append(stripped)
            continue
        cur_obj = None
        if not stripped:
            flush(True)
            continue
        if not seen_content and not scene:
            m = HEADER_RE.match(stripped)
            if m and m.group(1) in HEADER_KEYS:
                key, val = m.group(1), m.group(2).strip()
                if key == "lezione":
                    lesson.title = val
                elif key == "lingua":
                    lesson.lang = val
                elif key == "voce":
                    lesson.voice = val
                elif key == "previsione":
                    lesson.predict = val.lower() not in ("off", "no", "0")
                elif key == "velocita":
                    lesson.rate = val
                elif key == "durata":
                    try:
                        lesson.target_min = float(val.replace(",", ".").split()[0])
                    except (ValueError, IndexError):
                        raise ScriptError("durata: serve un numero di minuti, es. `durata: 15`", n)
                continue
        if stripped.startswith("#"):
            flush(False)
            seen_content = True
            scene = Scene(f"s{len(lesson.scenes) + 1}", stripped.lstrip("#").strip())
            lesson.scenes.append(scene)
            continue
        seen_content = True
        if stripped.startswith("@"):
            flush(False)
            m = OBJ_RE.match(stripped)
            if not m:
                raise ScriptError("oggetto non valido: serve `@nome = tipo ...`", n)
            args, sep, label = (" " + m.group(3)).rpartition(" // ")
            if not sep:
                args, label = m.group(3), ""
            cur_obj = Obj(m.group(1), m.group(2), args.strip(), [], n, label.strip())
            need_scene(n).objects.append(cur_obj)
            continue
        if stripped.startswith("?"):
            flush(False)
            body = stripped[1:].strip()
            k = _find_unmathed(body, " = ")
            if k < 0:
                raise ScriptError("previsione: serve `? domanda = risposta`", n)
            question = [p for p, _ in tokenize(body[:k].strip(), n)]
            need_scene(n).items.append(Predict(question, body[k + 3:].strip(), n))
            continue
        buf.append((stripped, n))
    flush(False)
    return lesson
