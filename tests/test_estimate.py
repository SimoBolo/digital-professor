from pathlib import Path

from dprof.build import BuildReport
from dprof.estimate import estimate, fmt_ms
from dprof.parser import parse_script


def lesson(src):
    return parse_script(src)


def test_target_minutes_header():
    assert lesson("lezione: T\ndurata: 15\n\n# A\nCiao.\n").target_min == 15
    assert lesson("lezione: T\n\n# A\nCiao.\n").target_min is None


def test_more_words_take_longer_and_speed_shortens():
    short = estimate(lesson("# A\nUno due tre.\n"))
    long_ = estimate(lesson("# A\n" + "Uno due tre quattro cinque. " * 10 + "\n"))
    fast = estimate(lesson("velocita: +25%\n\n# A\n" + "Uno due tre quattro cinque. " * 10 + "\n"))
    assert long_.total_s > short.total_s * 5
    assert fast.total_s < long_.total_s


def test_formulas_count_as_spoken_words():
    plain = estimate(lesson("# A\nVale.\n"))
    with_formula = estimate(lesson("# A\nVale $x^2 + y^2 = z^2$.\n"))
    assert with_formula.words > plain.words + 6


def test_per_scene_breakdown_sums_to_total():
    e = estimate(lesson("# Uno\nUno due tre.\n\n# Due\nQuattro cinque sei sette.\n"))
    assert [s.title for s in e.scenes] == ["Uno", "Due"]
    assert abs(sum(s.seconds for s in e.scenes) - e.total_s) < 1e-6


def test_predict_adds_time_for_thinking():
    base = estimate(lesson("# A\nUno due.\n"))
    with_q = estimate(lesson("# A\nUno due.\n? Quanto fa due più due = quattro\n"))
    assert with_q.total_s - base.total_s > 6


def test_time_format():
    assert fmt_ms(65_400) == "1:05"


def test_report_flags_overshoot_of_the_target():
    rep = BuildReport(title="T", duration_ms=18 * 60_000, scenes=1, sentences=1, voice="v", target_min=15, out_dir=Path("x"))
    text = rep.render()
    assert "obiettivo 15:00" in text and "+20%" in text
    ok = BuildReport(title="T", duration_ms=15 * 60_000 + 20_000, scenes=1, sentences=1, voice="v", target_min=15, out_dir=Path("x"))
    assert "obiettivo" not in ok.render()
