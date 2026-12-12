from pathlib import Path

from dprof.model import Predict, Sentence
from dprof.parser import parse_script
from dprof.speech import speak
from dprof.timeline import TimingParams, align, build_timeline, concat_audio, flatten_items
from dprof.tts import Synth, WordTime, audio_duration_ms

from conftest import make_silent_mp3


def fake_synth(text: str) -> Synth:
    words = text.split()
    times = [WordTime(w, 100 + 300 * i, 100 + 300 * i + 280) for i, w in enumerate(words)]
    return Synth(Path("x.mp3"), times, 300 * len(words) + 200)


def timeline_for(src, dwell=lambda n, s: 0, params=None, synth=fake_synth):
    lesson = parse_script(src)
    items = flatten_items(lesson)
    spoken = [speak(i.parts if isinstance(i, Sentence) else i.question) for i in items]
    synths = [synth(sp.text) for sp in spoken]
    return build_timeline(lesson, spoken, synths, dwell, params or TimingParams())


def test_ref_time_is_word_start_minus_anticipation():
    tl = timeline_for("# A\nUno due {g.A}tre quattro.\n")
    ev = [e for e in tl.events if e.op == "ref"][0]
    assert (ev.t_ms, ev.target, ev.sub) == (700 - 120, "g", "A")
    assert tl.sentences[0]["end_ms"] == 1400


def test_gaps_between_sentences_and_paragraphs():
    tl = timeline_for("# A\nUno due. Tre.\n")
    assert tl.gaps[0] == 250
    assert tl.sentences[1]["start_ms"] == 800 + 250
    tl = timeline_for("# A\nUno due.\n\nTre.\n")
    assert tl.gaps[0] == 700
    assert tl.sentences[1]["start_ms"] == 800 + 700


def test_dwell_pushes_next_sentence():
    tl = timeline_for("# A\nUno due {f}tre. Poi.\n", dwell=lambda n, s: 3000)
    assert tl.gaps[0] == (700 - 120 + 3000) - 1100
    assert tl.sentences[1]["start_ms"] >= 700 - 120 + 3000


def test_missing_word_anchors_to_sentence_start_with_warning():
    def odd(text):
        return Synth(Path("x.mp3"), [WordTime("zz", 100, 300), WordTime("qq", 400, 600)], 900)

    tl = timeline_for("# A\nUno {g}due.\n", synth=odd)
    ev = [e for e in tl.events if e.op == "ref"][0]
    assert ev.t_ms == 0
    assert len(tl.warnings) == 1 and "due" in tl.warnings[0]


def test_ref_at_end_anchors_to_sentence_end():
    tl = timeline_for("# A\nUno due. {g}\n")
    ev = [e for e in tl.events if e.op == "ref"][0]
    assert ev.t_ms == 800 - 120
    assert tl.warnings == []


def test_hide_and_scene_events_in_order():
    tl = timeline_for("# A\nUno {g}due.\n# B\nTre {-g}quattro.\n")
    assert [(e.op, e.scene) for e in tl.events] == [
        ("scene", "s1"), ("ref", "s1"), ("scene", "s2"), ("hide", "s2")]
    assert tl.scenes[1]["start_ms"] == tl.sentences[1]["start_ms"] == 800 + 250
    assert tl.events == sorted(tl.events, key=lambda e: e.t_ms)


def test_predict_events_and_gap():
    tl = timeline_for("# A\n? Quanto fa $h$? = zero\n")
    pred = [e for e in tl.events if e.op == "predict"][0]
    ans = [e for e in tl.events if e.op == "answer"][0]
    assert pred.t_ms == 0 and ans.arg == "zero"
    assert ans.t_ms == 1100 + 6000
    assert tl.gaps[0] == 6000 + 2000
    assert tl.sentences[0]["kind"] == "predict"


def test_align_ignores_punctuation_and_case():
    got = align(["x", "al", "quadrato,", "è"], [WordTime(w, 0, 0) for w in ["X", "al", "quadrato", "è"]])
    assert got == [0, 1, 2, 3]


def test_align_unmatched_is_none():
    got = align(["uno", "due"], [WordTime("zz", 0, 0)])
    assert got == [None, None]


def test_flatten_items_order():
    lesson = parse_script("# A\nUno.\n? D? = r\n# B\nDue.\n")
    kinds = [type(i) for i in flatten_items(lesson)]
    assert kinds == [Sentence, Predict, Sentence]


def test_concat_duration_with_spaces(tmp_path):
    d = tmp_path / "cartella con spazio"
    d.mkdir()
    a = make_silent_mp3(d / "a b.mp3", 1000)
    b = make_silent_mp3(d / "b.mp3", 700)
    out = d / "out finale.mp3"
    concat_audio([a, 500, b], out)
    assert abs(audio_duration_ms(out) - 2200) < 80
