"""Da frasi con formule a testo parlato italiano, con la posizione dei riferimenti."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .model import Math, Part, RefTok, Text

SYMBOLS = {
    "to": " che tende a ", "rightarrow": " che tende a ", "infty": " infinito ",
    "cdot": " per ", "times": " per ", "pm": " più o meno ", "div": " diviso ",
    "le": " minore o uguale a ", "leq": " minore o uguale a ",
    "ge": " maggiore o uguale a ", "geq": " maggiore o uguale a ",
    "neq": " diverso da ", "ne": " diverso da ", "approx": " circa uguale a ",
    "sin": " seno ", "cos": " coseno ", "tan": " tangente ", "ln": " logaritmo naturale ",
    "log": " logaritmo ", "exp": " esponenziale ", "partial": " derivata parziale ",
    "nabla": " gradiente di ", "in": " appartiene a ", "forall": " per ogni ", "exists": " esiste ",
    "pi": " pi greco ", "alpha": " alfa ", "beta": " beta ", "gamma": " gamma ",
    "delta": " delta ", "Delta": " delta ", "epsilon": " epsilon ", "varepsilon": " epsilon ",
    "theta": " teta ", "lambda": " lambda ", "mu": " mi ", "sigma": " sigma ",
    "omega": " omega ", "phi": " fi ", "rho": " ro ", "tau": " tau ",
    "eta": " eta ", "zeta": " zeta ", "kappa": " cappa ", "nu": " ni ", "xi": " csi ",
    "psi": " psi ", "chi": " chi ", "iota": " iota ", "upsilon": " ipsilon ",
    "varphi": " fi ", "vartheta": " teta ", "varrho": " ro ", "hbar": " h tagliato ", "ell": " elle ",
    "Omega": " omega maiuscola ", "Gamma": " gamma maiuscola ", "Theta": " teta maiuscola ",
    "Lambda": " lambda maiuscola ", "Xi": " csi maiuscola ", "Pi": " pi greco maiuscola ",
    "Sigma": " sigma maiuscola ", "Phi": " fi maiuscola ", "Psi": " psi maiuscola ",
    "Upsilon": " ipsilon maiuscola ",
    "propto": " proporzionale a ", "perp": " perpendicolare a ", "parallel": " parallelo a ",
    "simeq": " circa uguale a ", "sim": " circa ", "equiv": " equivalente a ",
    "Rightarrow": " implica ", "implies": " implica ", "Leftrightarrow": " se e solo se ",
    "iff": " se e solo se ", "leftarrow": " che va a sinistra verso ", "mapsto": " associa ",
    "ast": " convoluto con ", "star": " correlato con ", "circ": " composto con ", "angle": " angolo ",
    "Re": " parte reale di ", "Im": " parte immaginaria di ", "arg": " argomento di ",
    "mp": " meno o più ", "ll": " molto minore di ", "gg": " molto maggiore di ",
    "notin": " non appartiene a ", "subset": " contenuto in ", "cup": " unione ", "cap": " intersezione ",
    "emptyset": " insieme vuoto ", "mid": " tale che ", "det": " determinante ", "dim": " dimensione ",
    "ldots": " e così via ", "dots": " e così via ", "cdots": " e così via ",
    "opdiv": " divergenza di ", "oprot": " rotore di ", "oplap": " laplaciano di ", "opgrad": " gradiente di ",
}
BIGOPS = {"sum": "sommatoria", "prod": "produttoria", "int": "integrale", "oint": "integrale chiuso",
          "iint": "integrale doppio", "iiint": "integrale triplo", "lim": "limite", "max": "massimo",
          "min": "minimo", "sup": "estremo superiore", "inf": "estremo inferiore"}
ACCENTS = {"vec": "vettore {}", "hat": "{} cappello", "widehat": "{} cappello", "bar": "{} segnato",
           "overline": "{} segnato", "dot": "{} punto", "ddot": "{} due punti", "tilde": "{} tilde",
           "widetilde": "{} tilde"}
HALVES = {("1", "2"): "un mezzo", ("1", "3"): "un terzo", ("1", "4"): "un quarto"}
ORDINALS = {"2": "seconda ", "3": "terza ", "4": "quarta "}
POWER_WORDS = {"*": "coniugato", r"\ast": "coniugato", r"\circ": "gradi", r"\prime": "primo",
               r"\dagger": "trasposto coniugato"}
_TOKEN = r"(?:\\[A-Za-z]+|[A-Za-z])(?:_\{?\w+\}?)?(?:\([^()]*\))?|\{[^{}]*\}"
_NUM_RE = re.compile(r"^\s*(\\partial|d)\s*(?:\^\s*\{?(\d)\}?)?\s*(.*?)\s*$")
_DEN_RE = re.compile(r"^\s*(\\partial|d)\s*(" + _TOKEN + r")\s*(?:\^\s*\{?(\d)\}?)?\s*$")

OPERATORS = {"'": " primo ", "=": " uguale a ", "+": " più ", "-": " meno ", "*": " per ",
             "/": " fratto ", "<": " minore di ", ">": " maggiore di ", "|": " ",
             "(": " ", ")": " ", "[": " ", "]": " ", "&": " ", "%": " per cento "}
RAW_ARG = {"text", "mathrm", "mathbf", "mathit", "operatorname", "mbox", "mathbb", "mathcal", "mathsf", "boldsymbol"}
SKIP = {"left", "right", "big", "Big", "bigg", "Bigg", "displaystyle", "quad", "qquad"}


def _arg(s: str, i: int) -> tuple[str, int]:
    while i < len(s) and s[i] == " ":
        i += 1
    if i >= len(s):
        return "", i
    if s[i] == "{":
        depth, j = 1, i + 1
        while j < len(s) and depth:
            depth += {"{": 1, "}": -1}.get(s[j], 0)
            j += 1
        return s[i + 1:j - 1], j
    if s[i] == "\\":
        m = re.match(r"\\[A-Za-z]+|\\.", s[i:])
        return m.group(0), i + m.end()
    return s[i], i + 1


def _limits(s: str, i: int) -> tuple[str | None, str | None, int]:
    """Estremi opzionali `_x` e `^y` (in qualunque ordine) dopo un operatore grande."""
    lower = upper = None
    for _ in range(2):
        j = i
        while j < len(s) and s[j] == " ":
            j += 1
        if j < len(s) and s[j] == "_" and lower is None:
            lower, i = _arg(s, j + 1)
        elif j < len(s) and s[j] == "^" and upper is None:
            upper, i = _arg(s, j + 1)
        else:
            break
    return lower, upper, i


def _bigop(name: str, lower: str | None, upper: str | None) -> str:
    word = BIGOPS[name]
    low = _conv(lower).strip() if lower else ""
    up = _conv(upper).strip() if upper else ""
    if name in ("sum", "prod"):
        eq = re.fullmatch(r"\s*([^=]+?)\s*=\s*(.+)", lower or "")
        parts = [f"per {_conv(eq.group(1)).strip()} da {_conv(eq.group(2)).strip()}" if eq else (f"per {low}" if low else "")]
        parts.append(f"a {up}" if up else "")
    elif name in ("int", "oint", "iint", "iiint"):
        parts = [f"da {low} a {up}" if low and up else (f"su {low}" if low else "")]
    else:
        parts = [f"per {low}" if low else ""]
    return " ".join([word, *[p for p in parts if p], "di"])


def _derivative(a: str, b: str) -> str | None:
    n, d = _NUM_RE.match(a), _DEN_RE.match(b)
    if not n or not d or n.group(1) != d.group(1):
        return None
    func = n.group(3)
    if n.group(1) == "d" and func and not re.fullmatch(_TOKEN, func):
        return None
    order = n.group(2) or d.group(3) or ""
    kind = "parziale " if n.group(1) != "d" else ""
    head = f"derivata {ORDINALS.get(order, '')}{kind}"
    f = f"di {_conv(func).strip()} " if func else ""
    return f" {head}{f}rispetto a {_conv(d.group(2)).strip()} "


def _top_comma(s: str) -> int:
    depth = 0
    for k, c in enumerate(s):
        depth += {"{": 1, "}": -1, "(": 1, ")": -1}.get(c, 0)
        if c == "," and depth == 0:
            return k
    return -1


def _conv(s: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(s):
        c = s[i]
        if c == "\\":
            m = re.match(r"\\([A-Za-z]+)", s[i:])
            if not m:
                if s[i + 1:i + 2] == "|" and (j := s.find("\\|", i + 2)) > 0:
                    out.append(f" norma di {_conv(s[i + 2:j]).strip()} ")
                    i = j + 2
                    continue
                i += 2  # \, \; \! \{ ...
                out.append(" ")
                continue
            name, i = m.group(1), i + m.end()
            if name in ("frac", "tfrac", "dfrac"):
                a, i = _arg(s, i)
                b, i = _arg(s, i)
                out.append(_derivative(a, b) or (f" {HALVES[(a.strip(), b.strip())]} " if (a.strip(), b.strip()) in HALVES
                                                 else f" {_conv(a)} fratto {_conv(b)} "))
            elif name in BIGOPS:
                lower, upper, i = _limits(s, i)
                out.append(f" {_bigop(name, lower, upper)} ")
            elif name in ACCENTS:
                a, i = _arg(s, i)
                out.append(" " + ACCENTS[name].format(_conv(a).strip()) + " ")
            elif name == "langle":
                j = s.find("\\rangle", i)
                if j < 0:
                    out.append(" ")
                else:
                    inner = s[i:j]
                    k = _top_comma(inner)
                    out.append(f" prodotto scalare di {_conv(inner[:k]).strip()} e {_conv(inner[k + 1:]).strip()} " if k >= 0
                               else f" media di {_conv(inner).strip()} ")
                    i = j + len("\\rangle")
            elif name in ("begin", "end"):
                _, i = _arg(s, i)
                out.append(" ")
            elif name == "sqrt":
                idx = None
                if i < len(s) and s[i] == "[":
                    j = s.index("]", i)
                    idx, i = s[i + 1:j], j + 1
                a, i = _arg(s, i)
                kind = {None: "quadrata", "2": "quadrata", "3": "cubica"}.get(idx, f"{idx}-esima")
                out.append(f" radice {kind} di {_conv(a)} ")
            elif name in RAW_ARG:
                a, i = _arg(s, i)
                out.append(f" {a} ")
            elif name in SKIP:
                continue
            else:
                out.append(SYMBOLS.get(name, f" {name} "))
        elif c == "^":
            a, i = _arg(s, i + 1)
            e = _conv(a).strip()
            out.append(f" {POWER_WORDS[a.strip()]} " if a.strip() in POWER_WORDS
                       else " al quadrato " if e == "2" else " al cubo " if e == "3" else f" alla {e} ")
        elif c == "_":
            a, i = _arg(s, i + 1)
            out.append(f" {_conv(a).strip()} ")
        elif c == "|":
            j = s.find("|", i + 1)
            inner = s[i + 1:j] if j > 0 else ""
            if j > 0 and not re.search(r"[=<>]", inner):
                out.append(f" modulo di {_conv(inner).strip()} ")
                i = j + 1
            else:
                out.append(" dato ")
                i += 1
        elif c in "{}":
            i += 1
        elif c == "(" and i > 0 and s[i - 1].isalpha():
            out.append(" di ")
            i += 1
        else:
            out.append(OPERATORS.get(c, c))
            i += 1
    return "".join(out)


def _pre(latex: str) -> str:
    latex = re.sub(r"\\nabla\s*\^\s*\{?2\}?", r"\\oplap ", latex)
    latex = re.sub(r"\\nabla\s*\\cdot", r"\\opdiv ", latex)
    latex = re.sub(r"\\nabla\s*\\times", r"\\oprot ", latex)
    latex = re.sub(r"\\nabla", r"\\opgrad ", latex)
    latex = re.sub(r"(\d)\.(\d)", r"\1 virgola \2", latex)
    return re.sub(r"(?<![\\A-Za-z])d(?!B)([A-Za-z])(?![A-Za-z])", r"d \1", latex)


UNITS = {"dBm": "decibel milliwatt", "dBW": "decibel watt", "dBi": "decibel isotropici", "dB": "decibel",
         "kHz": "chilohertz", "MHz": "megahertz", "GHz": "gigahertz", "Hz": "hertz",
         "kbps": "chilobit al secondo", "Mbps": "megabit al secondo", "bps": "bit al secondo"}
_UNIT_RE = re.compile(r"(?<![A-Za-z])(" + "|".join(sorted(UNITS, key=len, reverse=True)) + r")(?![A-Za-z])")


def latex_to_it(latex: str) -> str:
    text = re.sub(r"\s+", " ", _UNIT_RE.sub(lambda m: UNITS[m.group(1)], _conv(_pre(latex)))).strip()
    return re.sub(r"\s+([,.;:])", r"\1", text)


@dataclass
class Spoken:
    text: str
    words: list[str]
    ref_at: list[int]


def _apply_pron(s: str, pron: dict[str, str] | None) -> str:
    for k, v in (pron or {}).items():
        s = re.sub(rf"(?<!\w){re.escape(k)}(?!\w)", v, s, flags=re.IGNORECASE)
    return s


def speak(parts: list[Part], pron: dict[str, str] | None = None) -> Spoken:
    buf: list[str] = []
    length = 0
    ref_offsets: list[int] = []

    def add(s: str) -> None:
        nonlocal length
        buf.append(s)
        length += len(s)

    for k, p in enumerate(parts):
        if isinstance(p, Text):
            add(_apply_pron(p.s, pron))
        elif isinstance(p, Math):
            if buf and not buf[-1][-1:].isspace() and length:
                add(" ")
            add(_apply_pron(p.spoken or latex_to_it(p.latex), pron))
            nxt = parts[k + 1] if k + 1 < len(parts) else None
            glued = isinstance(nxt, Text) and nxt.s[:1] and (nxt.s[0].isspace() or nxt.s[0] in ".,;:!?)")
            if nxt is not None and not glued:
                add(" ")
        elif isinstance(p, RefTok):
            ref_offsets.append(length)
    text = "".join(buf)
    spans = [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]
    words = [text[a:b] for a, b in spans]
    ref_at = []
    for off in ref_offsets:
        ref_at.append(next((i for i, (_, b) in enumerate(spans) if b > off), len(words)))
    return Spoken(" ".join(words), words, ref_at)
