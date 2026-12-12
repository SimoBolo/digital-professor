"""Ingestione di PDF e testi: pagine su disco + indice, così l'agente legge solo ciò che serve."""
from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

PAGE_CHARS = 3000
MAX_INDEX_LINES = 40
NUMBERED = re.compile(r"^\s*\d+(\.\d+)*\.?\s+[A-ZÀ-ÖØ-Þ][^\n]{1,70}$")
CAPS = re.compile(r"^[A-ZÀ-ÖØ-Þ0-9 ,.:'’\-]{4,60}$")
MD_HEAD = re.compile(r"^#{1,4}\s+(.+)$")


GARBLE = re.compile("[\ue000-\uf8ff\ufffd]")
GARBLE_MIN = 6          # simboli illeggibili per pagina oltre i quali la matematica e' inaffidabile
PNG_DPI = 70            # pagine piccole: poche migliaia di token per immagine


@dataclass
class IngestResult:
    pages: int
    index: list[tuple[int, str]]
    garbled: list[int] = field(default_factory=list)


def _heading(line: str) -> str | None:
    s = line.strip()
    if not s or s.endswith((".", ",", ";")) and not re.fullmatch(r"\d+(\.\d+)*\.", s):
        return None
    if (m := MD_HEAD.match(s)):
        return m.group(1).strip()
    if NUMBERED.match(s) and len(re.findall(r"[A-Za-zÀ-ÿ]", s)) >= 3:
        return s
    if CAPS.match(s) and len(re.findall(r"[A-ZÀ-ÖØ-Þ]", s)) >= 4:
        return s
    return None


def _pdf_pages(src: Path) -> list[str]:
    exe = shutil.which("pdftotext")
    if exe is None:
        raise RuntimeError("pdftotext non trovato (installa MiKTeX o poppler) oppure converti il PDF in .txt")
    res = subprocess.run([exe, "-layout", "-enc", "UTF-8", str(src), "-"], capture_output=True)
    if res.returncode:
        raise RuntimeError("pdftotext ha fallito: " + res.stderr.decode("utf-8", "replace").strip()[-200:])
    pages = res.stdout.decode("utf-8", "replace").split("\f")
    while pages and not pages[-1].strip():
        pages.pop()
    return pages


def _text_pages(text: str) -> list[str]:
    pages, cur, size = [], [], 0
    for line in text.splitlines():
        if cur and ((size >= PAGE_CHARS and _heading(line)) or (size >= PAGE_CHARS * 1.5 and not line.strip())):
            pages.append("\n".join(cur))
            cur, size = [], 0
        cur.append(line)
        size += len(line) + 1
    if cur:
        pages.append("\n".join(cur))
    return pages


def ingest(src: Path, work_dir: Path) -> IngestResult:
    src, work_dir = Path(src), Path(work_dir)
    if not src.exists():
        raise FileNotFoundError(src)
    pages = _pdf_pages(src) if src.suffix.lower() == ".pdf" else _text_pages(src.read_text(encoding="utf-8", errors="replace"))
    out = work_dir / "source"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    index: list[tuple[int, str]] = []
    for n, page in enumerate(pages, 1):
        (out / f"p{n:03d}.txt").write_text(page, encoding="utf-8")
        index += [(n, h) for line in page.splitlines() if (h := _heading(line))]
    (work_dir / "index.md").write_text(
        f"# Indice di {src.name} ({len(pages)} pagine)\n" + "".join(f"- p.{n}: {t}\n" for n, t in index),
        encoding="utf-8")
    garbled = [n for n, page in enumerate(pages, 1) if len(GARBLE.findall(page)) >= GARBLE_MIN]
    return IngestResult(len(pages), index, garbled)


def render_png(src: Path, work_dir: Path, spec: str) -> list[Path]:
    """Pagine del PDF come immagini piccole: la matematica che pdftotext perde si legge guardandole."""
    if Path(src).suffix.lower() != ".pdf":
        raise ValueError("--png funziona solo con un PDF")
    exe = shutil.which("pdftoppm")
    if exe is None:
        raise RuntimeError("pdftoppm non trovato (installa MiKTeX o poppler)")
    out = Path(work_dir) / "png"
    out.mkdir(parents=True, exist_ok=True)
    made: list[Path] = []
    for part in spec.split(","):
        m = re.fullmatch(r"\s*(\d+)(?:\s*-\s*(\d+))?\s*", part)
        if not m:
            raise ValueError(f"intervallo di pagine non valido: «{part.strip()}» (esempio: 12-14,20)")
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        for n in range(a, b + 1):
            base = out / f"p{n:03d}"
            res = subprocess.run([exe, "-png", "-r", str(PNG_DPI), "-f", str(n), "-l", str(n), "-singlefile", str(src), str(base)],
                                 capture_output=True)
            if res.returncode or not base.with_suffix(".png").exists():
                raise ValueError(f"pagina {n} non disponibile nel PDF")
            made.append(base.with_suffix(".png"))
    return made


def read_pages(work_dir: Path, spec: str) -> str:
    files = sorted((Path(work_dir) / "source").glob("p*.txt"))
    wanted: list[int] = []
    for part in spec.split(","):
        m = re.fullmatch(r"\s*(\d+)(?:\s*-\s*(\d+))?\s*", part)
        if not m:
            raise ValueError(f"intervallo di pagine non valido: «{part.strip()}» (esempio: 12-14,20)")
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        wanted += range(a, b + 1)
    for n in wanted:
        if not 1 <= n <= len(files):
            raise ValueError(f"pagina {n} fuori intervallo (1-{len(files)})")
    return "\n\n".join(f"=== pagina {n} ===\n{files[n - 1].read_text(encoding='utf-8')}" for n in wanted)


def register(sub, handlers) -> None:
    p = sub.add_parser("ingest", help="legge un PDF/testo: indice, oppure solo le pagine richieste")
    p.add_argument("src")
    p.add_argument("--pages", help="es. 12-14,20: stampa solo queste pagine")
    p.add_argument("--png", help="es. 12-14: salva queste pagine come immagini piccole da guardare (per le formule)")
    p.add_argument("--work", default="work")

    def run(args, _tts) -> int:
        try:
            res = ingest(Path(args.src), Path(args.work))
            if args.png:
                for png in render_png(Path(args.src), Path(args.work), args.png):
                    print(png)
                return 0
            if args.pages:
                print(read_pages(Path(args.work), args.pages))
                return 0
        except FileNotFoundError as e:
            print(f"File non trovato: {e}")
            return 2
        except (ValueError, RuntimeError) as e:
            print(str(e))
            return 1
        print(f"{Path(args.src).name}: {res.pages} pagine, {len(res.index)} titoli (usa --pages per leggerle)")
        if res.garbled:
            ps = ",".join(map(str, res.garbled[:12])) + ("…" if len(res.garbled) > 12 else "")
            print(f"Attenzione: formule illeggibili nel testo delle pagine {ps}: guardale con --png {res.garbled[0]} (immagine) "
                  "invece di fidarti del testo.")
        shown = res.index[:MAX_INDEX_LINES - 1]
        for n, title in shown:
            print(f"p.{n:<3} {title}")
        if len(res.index) > len(shown):
            print(f"… altri {len(res.index) - len(shown)} titoli in {Path(args.work) / 'index.md'}")
        return 0

    handlers["ingest"] = run
