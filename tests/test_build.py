import json
from pathlib import Path

import pytest

import dprof.tts as tts_mod
from dprof.build import build_lesson
from dprof.parser import parse_script
from dprof.study import study_data

from conftest import FakeTTS

SCRIPT = """lezione: Prova
# Uno
@d = def "T" $a+b$
Prima frase di prova {d}qui. Seconda frase.
"""


def write(tmp_path, text, name="lez.dp"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def build(tmp_path, text=SCRIPT, tts=None, **kw):
    script = write(tmp_path, text)
    return build_lesson(script, tmp_path / "out", tts or FakeTTS(tmp_path / "fake"), **kw)


def test_build_creates_files_and_counts(tmp_path):
    r = build(tmp_path)
    assert r.errors == []
    d = tmp_path / "out" / "prova"
    for name in ("index.html", "audio.mp3", "lesson.json", "study.md"):
        assert (d / name).exists(), name
    assert (r.synthesized, r.cached, r.sentences, r.scenes) == (2, 0, 2, 1)
    data = json.loads((d / "lesson.json").read_text(encoding="utf-8"))
    assert data["total_ms"] == r.duration_ms
    assert data["objects"]["d"]["kind"] == "def" and data["objects"]["d"]["scene"] == "s1"
    html = (d / "index.html").read_text(encoding="utf-8")
    assert "__LESSON_JSON__" not in html and 'id="lesson-data"' in html
    assert (d / "engine.js").exists() and (d / "vendor" / "katex" / "katex.min.js").exists()


def test_audio_matches_timeline(tmp_path):
    from dprof.tts import audio_duration_ms
    r = build(tmp_path)
    assert abs(audio_duration_ms(tmp_path / "out" / "prova" / "audio.mp3") - r.duration_ms) < 150


def test_second_build_is_cached_and_edit_resynthesizes_one(tmp_path):
    build(tmp_path)
    r2 = build(tmp_path)
    assert (r2.synthesized, r2.cached) == (0, 2)
    r3 = build(tmp_path, SCRIPT.replace("Seconda frase.", "Un'altra frase."))
    assert (r3.synthesized, r3.cached) == (1, 1)


def test_lint_errors_block_output(tmp_path):
    r = build(tmp_path, SCRIPT + "Poi {zz}boh.\n")
    assert r.errors and "riga 5" in r.errors[0]
    assert not (tmp_path / "out" / "prova").exists()


def test_syntax_error_is_reported_not_raised(tmp_path):
    r = build(tmp_path, "# A\n@x plot\n")
    assert r.errors and "riga 2" in r.errors[0]


def test_render_is_short(tmp_path):
    objs = "".join(f'@o{i} = def "T{i}" $a$\n' for i in range(25))
    r = build(tmp_path, "lezione: Tante\n# A\n" + objs + "Ciao a tutti.\n")
    assert len(r.warnings) >= 20
    assert len(r.render().splitlines()) <= 12


def test_paths_with_spaces_and_accents(tmp_path):
    d = tmp_path / "cartella con spazio"
    d.mkdir()
    script = d / "lez è.dp"
    script.write_text("lezione: Lezione è più bella\n# Uno\nCiao a tutti.\n", encoding="utf-8")
    r = build_lesson(script, d / "out dir", FakeTTS(d / "fake"))
    assert r.errors == []
    out = d / "out dir" / "lezione-e-piu-bella"
    data = json.loads((out / "lesson.json").read_text(encoding="utf-8"))
    assert data["title"] == "Lezione è più bella"


def test_prediction_can_be_switched_off(tmp_path):
    src = "lezione: P\nprevisione: off\n# A\nCiao.\n? Quanto? = zero\n"
    r = build(tmp_path, src)
    data = json.loads((tmp_path / "out" / "p" / "lesson.json").read_text(encoding="utf-8"))
    assert r.sentences == 1 and all(s["kind"] == "sentence" for s in data["sentences"])


def test_failure_midway_keeps_cache_and_resumes(tmp_path, monkeypatch):
    async def no_sleep(s):
        pass

    monkeypatch.setattr(tts_mod, "_sleep", no_sleep)

    class Flaky(FakeTTS):
        async def synth(self, text, voice, rate):
            if "Seconda" in text:
                raise ConnectionError("rete assente")
            return await super().synth(text, voice, rate)

    r = build(tmp_path, tts=Flaky(tmp_path / "flaky"))
    assert r.errors and "sintesi" in r.errors[0].lower()
    assert not (tmp_path / "out" / "prova").exists()
    r2 = build(tmp_path)
    assert r2.errors == [] and (r2.cached, r2.synthesized) == (1, 1)


def test_pronunciation_file_is_used(tmp_path):
    (tmp_path / "pronuncia.txt").write_text("Taylor = Tèilor\n", encoding="utf-8")
    fake = FakeTTS(tmp_path / "fake")
    build(tmp_path, "lezione: Pr\n# A\nIl teorema di Taylor vale.\n", tts=fake)
    assert any("Tèilor" in c[0] for c in fake.calls)


def test_study_data():
    lesson = parse_script('lezione: L\n# Uno\n@d = def "Termine" $a$ spiegazione\n'
                          '@f = formula $E = \\part{m}{m}c^2$ | m: massa\n@x = plot x x:[0,1]\n')
    data = study_data(lesson)
    assert data[0]["scene"] == "Uno"
    titles = [i["title"] for i in data[0]["items"]]
    assert titles == ["Termine", "Formula"]
    assert data[0]["items"][0]["text"] == "spiegazione"
    assert data[0]["items"][1]["lines"] == ["m: massa"]


def test_label_reaches_lesson_json(tmp_path):
    build(tmp_path, SCRIPT.replace('$a+b$', '$a+b$ // Il mio nome'))
    data = json.loads((tmp_path / "out" / "prova" / "lesson.json").read_text(encoding="utf-8"))
    assert data["objects"]["d"]["label"] == "Il mio nome"
