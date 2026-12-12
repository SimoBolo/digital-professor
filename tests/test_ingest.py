import shutil
from pathlib import Path

import pytest

from dprof.cli import main
from dprof.ingest import ingest, read_pages


def make_pdf(path: Path, pages: list[str]) -> None:
    n = len(pages)
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(n))
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", f"<< /Type /Pages /Kids [{kids}] /Count {n} >>",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i, text in enumerate(pages):
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {5 + 2 * i} 0 R "
                    "/Resources << /Font << /F1 3 0 R >> >> >>")
        stream = f"BT /F1 14 Tf 72 700 Td ({text}) Tj ET"
        objs.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offs)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    path.write_bytes(out)


TXT = ("1 Introduzione\n" + "Testo introduttivo. " * 60 + "\n\n"
       "1.1 Funzioni continue\n" + "Una funzione è continua se... " * 60 + "\n\n"
       "DERIVATE\n" + "La derivata misura la pendenza. " * 80 + "\n")


def test_txt_index_lists_headings(tmp_path):
    src = tmp_path / "dispensa.txt"
    src.write_text(TXT, encoding="utf-8")
    res = ingest(src, tmp_path / "work")
    titles = [t for _, t in res.index]
    assert "1 Introduzione" in titles and "1.1 Funzioni continue" in titles and "DERIVATE" in titles
    assert (tmp_path / "work" / "source" / "p001.txt").exists()
    assert (tmp_path / "work" / "index.md").exists()


def test_long_text_is_split_into_pages(tmp_path):
    src = tmp_path / "lungo.txt"
    src.write_text(TXT * 3, encoding="utf-8")
    res = ingest(src, tmp_path / "work")
    assert res.pages >= 4


def test_read_pages_selects_only_requested(tmp_path):
    src = tmp_path / "lungo.txt"
    src.write_text(TXT * 3, encoding="utf-8")
    ingest(src, tmp_path / "work")
    out = read_pages(tmp_path / "work", "2-3")
    assert "=== pagina 2 ===" in out and "=== pagina 3 ===" in out and "=== pagina 1 ===" not in out
    assert "pagina 4" in read_pages(tmp_path / "work", "1,4")


def test_bad_page_spec_and_out_of_range(tmp_path):
    src = tmp_path / "a.txt"
    src.write_text("1 Titolo\ncorpo\n", encoding="utf-8")
    ingest(src, tmp_path / "w")
    with pytest.raises(ValueError):
        read_pages(tmp_path / "w", "a-b")
    with pytest.raises(ValueError):
        read_pages(tmp_path / "w", "9")


def test_missing_source(tmp_path):
    with pytest.raises(FileNotFoundError):
        ingest(tmp_path / "manca.pdf", tmp_path / "w")


def test_spaces_and_accents_in_paths(tmp_path):
    d = tmp_path / "cartella con spazio"
    d.mkdir()
    src = d / "dispensa è.txt"
    src.write_text(TXT, encoding="utf-8")
    res = ingest(src, d / "lavoro")
    assert res.pages >= 1


@pytest.mark.skipif(shutil.which("pdftotext") is None, reason="pdftotext non disponibile")
def test_pdf_pages_and_index(tmp_path):
    pdf = tmp_path / "cartella con spazio" / "d.pdf"
    pdf.parent.mkdir()
    make_pdf(pdf, ["1.1 Derivate", "2 Integrali"])
    res = ingest(pdf, tmp_path / "w")
    assert res.pages == 2
    assert (1, "1.1 Derivate") in res.index and (2, "2 Integrali") in res.index
    assert "Integrali" in read_pages(tmp_path / "w", "2")


def test_cli_ingest_prints_index_then_pages(tmp_path, capsys):
    src = tmp_path / "d.txt"
    src.write_text(TXT, encoding="utf-8")
    assert main(["ingest", str(src), "--work", str(tmp_path / "w")]) == 0
    out = capsys.readouterr().out
    assert "1.1 Funzioni continue" in out and len(out.splitlines()) <= 41
    assert main(["ingest", str(src), "--work", str(tmp_path / "w"), "--pages", "1"]) == 0
    assert "=== pagina 1 ===" in capsys.readouterr().out
    assert main(["ingest", str(tmp_path / "manca.txt")]) == 2


GARBLED = "La proiezione vale \ue0a1\ue0b2 x \ufffd\ufffd e poi \ue0c3\ue0c4\ue0c5 sul sottospazio."


def test_garbled_math_pages_are_detected(tmp_path):
    src = tmp_path / "d.txt"
    src.write_text("1 Intro\nTesto pulito e leggibile.\n" + "pagina pulita. " * 300 + "\n" + GARBLED * 20, encoding="utf-8")
    res = ingest(src, tmp_path / "w")
    assert res.garbled and all(isinstance(n, int) for n in res.garbled)


def test_clean_text_has_no_garbled_pages(tmp_path):
    src = tmp_path / "d.txt"
    src.write_text(TXT, encoding="utf-8")
    assert ingest(src, tmp_path / "w").garbled == []


def test_cli_warns_and_suggests_png_for_garbled_pages(tmp_path, capsys):
    src = tmp_path / "d.txt"
    src.write_text(GARBLED * 30, encoding="utf-8")
    assert main(["ingest", str(src), "--work", str(tmp_path / "w")]) == 0
    out = capsys.readouterr().out
    assert "formule" in out and "--png" in out


def test_png_needs_a_pdf(tmp_path, capsys):
    src = tmp_path / "d.txt"
    src.write_text(TXT, encoding="utf-8")
    assert main(["ingest", str(src), "--work", str(tmp_path / "w"), "--png", "1"]) == 1
    assert "PDF" in capsys.readouterr().out


@pytest.mark.skipif(shutil.which("pdftoppm") is None or shutil.which("pdftotext") is None, reason="poppler non disponibile")
def test_png_renders_requested_pages_small(tmp_path, capsys):
    pdf = tmp_path / "d.pdf"
    make_pdf(pdf, ["1 Uno", "2 Due"])
    assert main(["ingest", str(pdf), "--work", str(tmp_path / "w"), "--png", "2"]) == 0
    out = capsys.readouterr().out.strip().splitlines()
    pngs = [Path(l) for l in out if l.endswith(".png")]
    assert len(pngs) == 1 and pngs[0].exists() and pngs[0].stat().st_size < 400_000
