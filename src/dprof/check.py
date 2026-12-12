"""`dprof check`: apre la lezione in un browser senza interfaccia (Edge/Chrome), misura ogni slide
e stampa solo i problemi: niente screenshot da guardare, pochi token."""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

MIN_ZOOM = 0.65     # sotto questa riduzione la slide e' considerata troppo piena
MAX_LINES = 12

CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]


@dataclass
class Problem:
    scene: int
    title: str
    kind: str       # piena | fuori | sovrapposti | formula | sottotitoli
    detail: str


def find_browser() -> str | None:
    for name in ("msedge", "chrome", "google-chrome", "chromium"):
        if (p := shutil.which(name)):
            return p
    return next((c for c in CANDIDATES if os.path.exists(c)), None)


def parse_audit(dom: str) -> dict:
    m = re.search(r'<pre id="audit-result">(.*?)</pre>', dom, re.S)
    if not m:
        raise ValueError("il controllo non ha prodotto risultati (la pagina non si è caricata?)")
    return json.loads(html.unescape(m.group(1)))


def problems_from(data: dict) -> list[Problem]:
    out: list[Problem] = []
    for s in data["scenes"]:
        n, t = s["scene"], s["title"]
        if s["over"]:
            out.append(Problem(n, t, "fuori", "il contenuto esce dalla slide anche ridotto"))
        elif s["zoom"] < MIN_ZOOM:
            out.append(Problem(n, t, "piena", f"riduzione automatica al {round(s['zoom'] * 100)}%"))
        if s["overlap"] > 0.1:
            out.append(Problem(n, t, "sovrapposti", f"oggetti sovrapposti ({round(s['overlap'] * 100)}%)"))
        for e in s["errors"]:
            out.append(Problem(n, t, "formula", e[:80]))
    if data.get("longSubs"):
        out.append(Problem(0, "", "sottotitoli", f"{data['longSubs']} blocchi di sottotitolo oltre due righe: accorcia le frasi"))
    return out


def render_problems(problems: list[Problem]) -> str:
    if not problems:
        return "Nessun problema di layout."
    lines = [f"Problemi ({len(problems)}):"]
    for p in problems[:MAX_LINES - 3]:
        where = f"Slide {p.scene} «{p.title}»: " if p.scene else ""
        lines.append(f"  {where}{p.detail}")
    if len(problems) > MAX_LINES - 3:
        lines.append(f"  … altri {len(problems) - (MAX_LINES - 3)}")
    lines.append("Rimedio: nascondi gli oggetti già spiegati con {-nome}, spezza la slide, accorcia le formule.")
    return "\n".join(lines[:MAX_LINES])


def _run(browser: str, args: list[str], timeout: int = 90) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as profile:
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--allow-file-access-from-files",
               f"--user-data-dir={profile}", *args]
        return subprocess.run(cmd, capture_output=True, timeout=timeout)


def run_check(index_html: Path) -> list[Problem]:
    browser = find_browser()
    if browser is None:
        raise RuntimeError("serve Microsoft Edge o Google Chrome per il controllo automatico")
    url = Path(index_html).resolve().as_uri() + "?audit"
    r = _run(browser, ["--virtual-time-budget=30000", "--window-size=1600,900", "--dump-dom", url])
    dom = r.stdout.decode("utf-8", "replace")
    if not dom.strip():
        raise RuntimeError("il browser non ha prodotto output: chiudi le finestre di Edge/Chrome in uso e riprova, "
                           "oppure apri la lezione con `dprof preview`")
    return problems_from(parse_audit(dom))


def shot(index_html: Path, at_ms: int, out_png: Path) -> Path:
    """Schermata della lezione allo stato `at_ms` (senza animazioni)."""
    browser = find_browser()
    if browser is None:
        raise RuntimeError("serve Microsoft Edge o Google Chrome")
    url = Path(index_html).resolve().as_uri() + f"?t={int(at_ms)}"
    out_png = Path(out_png).resolve()
    _run(browser, ["--virtual-time-budget=8000", "--window-size=1400,860", f"--screenshot={out_png}", url])
    if not out_png.exists():
        raise RuntimeError("schermata non prodotta")
    return out_png
