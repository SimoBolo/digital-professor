from dprof.lint import Issue, lint
from dprof.parser import parse_script

BASE = """# Scena
@g = plot x^2 x:[-2,2] A=(1) B=(2)
@d = def "Termine" $a+b$
Guarda {g.A}qui e {d}questo.
"""


def issues(src):
    return lint(parse_script(src))


def test_clean_lesson_has_no_issues():
    assert issues(BASE) == []


def test_unknown_object_error_with_line():
    got = issues(BASE + "Poi {zz}boh.\n")
    assert Issue("error", 5, "oggetto «zz» non dichiarato in questa scena") in got


def test_unknown_sub_error():
    got = issues(BASE.replace("{g.A}", "{g.Z}"))
    errs = [i for i in got if i.level == "error"]
    assert len(errs) == 1 and errs[0].line == 4 and "Z" in errs[0].msg


def test_object_from_other_scene_is_error():
    src = BASE + "# Altra\nVedi {g}ancora.\n"
    errs = [i for i in issues(src) if i.level == "error"]
    assert len(errs) == 1 and "scena" in errs[0].msg and errs[0].line == 6


def test_too_many_visible_objects_warns():
    src = ("# S\n@a = def \"A\" $a$\n@b = def \"B\" $b$\n@c = def \"C\" $c$\n@e = def \"E\" $e$\n"
           "Uno {a}due {b}tre {c}quattro {e}fine.\n")
    warns = [i for i in issues(src) if i.level == "warn"]
    assert any("4 oggetti" in w.msg for w in warns)


def test_hide_frees_a_slot():
    src = ("# S\n@a = def \"A\" $a$\n@b = def \"B\" $b$\n@c = def \"C\" $c$\n@e = def \"E\" $e$\n"
           "Uno {a}due {b}tre {c}poi {-a}via {e}fine.\n")
    assert [i for i in issues(src) if "oggetti" in i.msg] == []


def test_invalid_plot_expression_error():
    got = issues(BASE.replace("plot x^2", "plot x^^2"))
    assert any(i.level == "error" and i.line == 2 for i in got)


def test_unreferenced_object_warns():
    src = BASE + "@h = def \"Mai\" $z$\n"
    got = issues(src)
    assert any(i.level == "warn" and "mai" in i.msg.lower() and i.line == 5 for i in got)


def test_duplicate_object_names_error():
    got = issues(BASE + "# B\n@g = def \"X\" $x$\nCiao {g}.\n")
    assert any(i.level == "error" and "già dichiarato" in i.msg for i in got)


def test_unbalanced_braces_in_latex_error():
    got = issues('# S\n@d = def "T" $\\frac{a}{b$\nCiao {d}.\n')
    assert any(i.level == "error" and i.line == 2 for i in got)


def test_formula_part_ref_valid_and_invalid():
    src = "# S\n@f = formula $\\part{m}{m}c$ | m: massa\nVedi {f}la {f.m}massa e {f.q}boh.\n"
    errs = [i for i in issues(src) if i.level == "error"]
    assert len(errs) == 1 and "q" in errs[0].msg


def test_def_does_not_accept_sub():
    errs = [i for i in issues(BASE.replace("{d}", "{d.x}")) if i.level == "error"]
    assert len(errs) == 1


BIG = r"\sum_{k=1}^{J} x_k \phi_k(t) + \int_0^T g_T(t)\cos(2\pi f_c t)\,dt + \frac{E_s}{N_0}"


def crowded_src(hide: bool) -> str:
    return (f"# S\n@a = formula ${BIG}$\n@b = formula ${BIG}$\n@c = formula ${BIG}$\n"
            f"Prima {{a}}uno. Poi {'{-a}' if hide else ''}{{b}}due. Infine {'{-b}' if hide else ''}{{c}}tre.\n")


def test_crowded_slide_is_flagged_with_a_hint():
    warns = [i for i in issues(crowded_src(False)) if "troppo piena" in i.msg]
    assert len(warns) == 1 and "{-" in warns[0].msg


def test_hiding_earlier_objects_removes_the_warning():
    assert not [i for i in issues(crowded_src(True)) if "troppo piena" in i.msg]


def test_single_formula_is_never_crowded():
    assert not [i for i in issues("# S\n@a = formula $x^2$\nEcco {a}qui.\n") if "troppo piena" in i.msg]
