import json
import shutil

import pytest

from dprof.check import Problem, find_browser, parse_audit, problems_from, render_problems


def page(payload) -> str:
    return "<html><body><pre id=\"audit-result\">" + json.dumps(payload).replace("&", "&amp;").replace("<", "&lt;") + "</pre></body></html>"


def test_parse_audit_reads_the_embedded_json():
    data = parse_audit(page({"scenes": [], "longSubs": 0}))
    assert data == {"scenes": [], "longSubs": 0}


def test_parse_audit_without_result_is_an_error():
    with pytest.raises(ValueError):
        parse_audit("<html></html>")


def scene(n=1, **kw):
    base = {"scene": n, "title": f"S{n}", "zoom": 1.0, "over": False, "overlap": 0.0, "errors": [], "t": 0}
    return {**base, **kw}


def test_clean_lesson_has_no_problems():
    assert problems_from({"scenes": [scene(1), scene(2)], "longSubs": 0}) == []


def test_shrunk_overflowing_overlapping_and_broken_slides_are_reported():
    data = {"scenes": [scene(1, zoom=0.6), scene(2, over=True), scene(3, overlap=0.4), scene(4, errors=["ParseError: x"])], "longSubs": 3}
    kinds = [(p.scene, p.kind) for p in problems_from(data)]
    assert (1, "piena") in kinds and (2, "fuori") in kinds and (3, "sovrapposti") in kinds and (4, "formula") in kinds
    assert any(p.kind == "sottotitoli" for p in problems_from(data))


def test_mild_shrink_is_not_a_problem():
    assert problems_from({"scenes": [scene(1, zoom=0.85)], "longSubs": 0}) == []


def test_render_is_short_and_actionable():
    text = render_problems([Problem(7, "Gram", "piena", "riduzione al 63%")] * 20)
    assert len(text.splitlines()) <= 12
    assert "Slide 7" in text and "{-nome}" in text
    assert render_problems([]).startswith("Nessun problema")


@pytest.mark.skipif(find_browser() is None or shutil.which("ffmpeg") is None, reason="serve Edge/Chrome e ffmpeg")
def test_headless_audit_finds_a_crowded_slide(tmp_path):
    from conftest import FakeTTS
    from dprof.build import build_lesson
    from dprof.check import run_check

    big = r"\sum_{k=1}^{J} x_k \phi_k(t) + \int_0^T g_T(t)\cos(2\pi f_c t)\,dt + \frac{E_s}{N_0}"
    script = tmp_path / "l.dp"
    script.write_text(f"lezione: Prova\n\n# Piena\n@a = formula ${big}$\n@b = formula ${big}$\n@c = formula ${big}$\n"
                      f"Uno {{a}}due {{b}}tre {{c}}quattro.\n\n# Ok\n@d = formula $x^2$\nEcco {{d}}qui.\n", encoding="utf-8")
    rep = build_lesson(script, tmp_path / "out", FakeTTS(tmp_path / "tts"))
    assert not rep.errors, rep.errors
    try:
        problems = run_check(rep.out_dir / "index.html")
    except RuntimeError as e:      # ambienti con browser bloccato (sandbox): il controllo spiega e non fallisce
        pytest.skip(str(e))
    assert {p.scene for p in problems if p.kind in ("piena", "fuori", "sovrapposti")} == {1}
