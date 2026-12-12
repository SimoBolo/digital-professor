import pytest

from dprof.blocks import (BlockError, compile_object, dwell_for, expand_auto_narration,
                          make_dwell, validate_expr)
from dprof.model import RefTok, Sentence
from dprof.parser import parse_script
from dprof.study import study_sheet


def obj(src: str):
    lesson = parse_script("# A\n" + src)
    return lesson.scenes[0].objects[0]


def test_def_block():
    latex = r"\frac{a}{b}"
    c = compile_object(obj('@d = def "Rapporto incrementale" $\\frac{a}{b}$\n'))
    assert c["kind"] == "def" and c["term"] == "Rapporto incrementale"
    assert c["latex"] == latex
    assert c["dwell_ms"] == 1200 + 60 * len(latex)


def test_formula_parts_and_legend():
    c = compile_object(obj(r"@f = formula $E = \part{m}{m}\part{c}{c^2}$ | m: massa; c: velocità della luce" + "\n"))
    assert r"\htmlClass{part-m}{m}" in c["latex"]
    assert r"\htmlClass{part-c}{c^2}" in c["latex"]
    assert c["parts"] == ["m", "c"]
    assert c["legend"] == {"m": "massa", "c": "velocità della luce"}
    assert c["plain"] == "E = mc^2"


def test_formula_without_legend():
    c = compile_object(obj("@f = formula $a+b$\n"))
    assert c["parts"] == [] and c["legend"] == {}


def test_proof_steps():
    c = compile_object(obj("@p = proof \"T\"\n  a+b | uno\n  = c | due\n  = d | tre\n"))
    assert c["title"] == "T"
    assert [s["reason"] for s in c["steps"]] == ["uno", "due", "tre"]
    assert [s["latex"] for s in c["steps"]] == ["a+b", "= c", "= d"]
    assert len(c["step_dwell"]) == 3 and c["step_dwell"][0] == 1200 + 60 * len("a+b")


def test_plot_args():
    c = compile_object(obj("@g = plot x^2/4  x:[-1,5]  A=(1) B=(3)  secante:A-B  tg:A  area:1..3\n"))
    assert c["expr"] == "x^2/4" and (c["xmin"], c["xmax"]) == (-1, 5)
    assert c["points"] == {"A": {"x": 1}, "B": {"x": 3}}
    assert c["lines"] == {"secante": ["A", "B"]}
    assert c["tangents"] == {"tg": "A"}
    assert c["areas"] == {"area": [1, 3]}


def test_plot_free_point_and_asymptote():
    c = compile_object(obj("@g = plot 1/x x:[1,4] P=(2,0.5) as:y=0\n"))
    assert c["points"]["P"] == {"x": 2, "y": 0.5}
    assert c["hlines"] == {"as": 0}


def test_plot_needs_domain():
    with pytest.raises(BlockError):
        compile_object(obj("@g = plot x^2\n"))


def test_diagram_chain_and_lines():
    c = compile_object(obj("@d = diagram A -> B -> C\n  A -> D\n"))
    assert c["nodes"] == ["A", "B", "C", "D"]
    assert c["edges"] == [["A", "B"], ["B", "C"], ["A", "D"]]


def test_compare_rows():
    c = compile_object(obj('@c = compare "Secante" | "Tangente"\n  retta | passa per due punti | tocca in un punto\n'))
    assert (c["left"], c["right"]) == ("Secante", "Tangente")
    assert c["rows"][0]["label"] == "retta" and c["rows"][0]["b"] == "tocca in un punto"


def test_punti_items():
    c = compile_object(obj("@l = punti\n  - uno\n  - due\n"))
    assert c["items"] == ["uno", "due"]


def test_figura_ids():
    c = compile_object(obj('@f = figura\n  <svg><circle id="c1" r="2"/></svg>\n'))
    assert c["ids"] == ["c1"]


def test_unknown_kind():
    with pytest.raises(BlockError):
        compile_object(obj("@x = boh qualcosa\n"))


def test_validate_expr():
    assert validate_expr("x^2/4") is None
    assert validate_expr("2x+1") is None
    assert validate_expr("sin(pi*x)") is None
    assert validate_expr("x^^2") is not None
    assert validate_expr("foo(x)") is not None
    assert validate_expr("__import__('os')") is not None


def test_dwell_stateful_for_steps():
    comp = {"p": compile_object(obj('@p = proof "T"\n  a | uno\n  bbbbbbbbbb | due\n'))}
    d = make_dwell(comp)
    assert d("p", None) == 1200 + 60 * 1
    assert d("p", None) == 1200 + 60 * 10
    assert d("zz", None) == 0
    assert dwell_for(comp["p"], "2") == 1200 + 60 * 10


def test_expand_auto_narration():
    src = '# A\n@p = proof "T"\n  a | uno\n  = b | due\n  = c | tre\nIntro.\n'
    lesson = expand_auto_narration(parse_script(src))
    sents = [i for i in lesson.scenes[0].items if isinstance(i, Sentence)]
    assert len(sents) == 4
    assert sents[1].auto and isinstance(sents[1].parts[0], RefTok) and sents[1].parts[0].name == "p"
    assert sents[-1].para_end is True
    src2 = '# A\n@p = proof "T"\n  a | uno\nEcco {p}qui.\n'
    assert len(expand_auto_narration(parse_script(src2)).scenes[0].items) == 1


def test_study_sheet():
    src = ('lezione: Derivate\n# Uno\n@d = def "Rapporto incrementale" $\\frac{a}{b}$\n'
           '@f = formula $E = \\part{m}{m}c^2$ | m: massa\nTesto {d}ciao.\n')
    md = study_sheet(parse_script(src))
    assert "# Derivate" in md
    assert "Rapporto incrementale" in md and r"\frac{a}{b}" in md
    assert "E = mc^2" in md


def test_diagram_node_labels_and_shapes():
    c = compile_object(obj("@d = diagram tx[Trasmettitore] -> ch(+) -> rx[Filtro adattato]\n"))
    assert c["nodes"] == ["tx", "ch", "rx"]
    assert c["labels"] == {"tx": "Trasmettitore", "ch": "+", "rx": "Filtro adattato"}
    assert c["shapes"] == {"ch": "circle"}


def test_diagram_plain_names_keep_working():
    c = compile_object(obj('@d = diagram "Sorgente" -> Canale\n'))
    assert c["nodes"] == ["Sorgente", "Canale"] and c["labels"] == {} and c["shapes"] == {}


def test_plot_time_variable_range_equal_and_extra_curve():
    c = compile_object(obj("@g = plot sin(t) t:[0,6.28] y:[-2,2] equal g2~cos(2*t + 1) xl:tempo yl:x(t)\n"))
    assert c["mode"] == "fn" and c["var"] == "t" and c["expr"] == "sin(t)"
    assert (c["xmin"], c["xmax"], c["ymin"], c["ymax"]) == (0, 6.28, -2, 2)
    assert c["equal"] is True
    assert c["curves"] == {"g2": "cos(2*t + 1)"}
    assert (c["xl"], c["yl"]) == ("tempo", "x(t)")


def test_plot_parametric_and_polar():
    p = compile_object(obj("@c = plot param:(cos(t), sin(t)) t:[0,6.28] equal\n"))
    assert p["mode"] == "param" and p["fx"] == "cos(t)" and p["fy"] == "sin(t)" and p["var"] == "t"
    q = compile_object(obj("@r = plot polar:1+cos(t) t:[0,6.28]\n"))
    assert q["mode"] == "polar" and q["expr"] == "1+cos(t)"


def test_plot_vector_field():
    c = compile_object(obj("@f = plot campo:(-y,x) x:[-2,2] y:[-1,1]\n"))
    assert c["mode"] == "field" and (c["fx"], c["fy"]) == ("-y", "x")
    assert (c["xmin"], c["xmax"], c["ymin"], c["ymax"]) == (-2, 2, -1, 1)


def test_plot_without_curve_but_with_segments_circles_vectors():
    c = compile_object(obj("@p = plot none x:[-2,2] y:[-2,2] equal v:(0,0)->(1,1) s:(0,0)--(1,0) c:circle(0,0,1) A=(1,1)\n"))
    assert c["mode"] == "none"
    assert c["vectors"] == {"v": [[0, 0], [1, 1]]}
    assert c["segs"] == {"s": [[0, 0], [1, 0]]}
    assert c["circles"] == {"c": [0, 0, 1]}
    assert c["points"]["A"] == {"x": 1, "y": 1}


def test_plot_expressions_and_variables_are_checked():
    assert validate_expr("rect(t)*cos(2*pi*t)", ("t",)) is None
    assert validate_expr("max(x, 0) + sinc(x) + step(x-1)") is None
    assert validate_expr("sin(t)") is not None           # t non ammesso se la variabile e' x
    assert validate_expr("max(x)") is not None           # arita' sbagliata
    assert validate_expr("evil(x)") is not None


@pytest.mark.parametrize("src", [
    "@g = plot param:(cos(t)) t:[0,1]\n",               # servono due componenti
    "@g = plot campo:(x,y) x:[-1,1]\n",                 # manca y:[..]
    "@g = plot polar:1+cos(x) t:[0,1]\n",               # variabile sbagliata
    "@g = plot param:(cos(t),sin(t)) t:[0,1] A=(1)\n",  # punto sulla curva non definito per param
])
def test_plot_new_modes_reject_bad_input(src):
    with pytest.raises(BlockError):
        compile_object(obj(src))


def test_python_and_js_function_tables_agree():
    import re as _re
    from pathlib import Path
    from dprof.blocks import FUNCS
    js = (Path(__file__).parent.parent / "src/dprof/player/expr.js").read_text(encoding="utf-8")
    block = js[js.index("const FUNCS = {"):js.index("const CONSTS")]
    table = {n: int(a) for n, a in _re.findall(r"(\w+): \[(\d),", block)}
    assert table == FUNCS


def test_surf_surface_points_vectors_curves():
    c = compile_object(obj("@s = surf sin(x)*cos(y) x:[-3,3] y:[-2,2] vista:30,-50 ruota P=(1,1,0.5) Q=(0,0) v:(0,0,0)->(1,1,1) h~(cos(t),sin(t),t/4) t:[0,12]\n"))
    assert c["expr"] == "sin(x)*cos(y)"
    assert (c["xmin"], c["xmax"], c["ymin"], c["ymax"]) == (-3, 3, -2, 2)
    assert (c["elev"], c["azim"], c["spin"]) == (30, -50, True)
    assert c["points"] == {"P": [1, 1, 0.5], "Q": [0, 0]}
    assert c["vectors"] == {"v": [[0, 0, 0], [1, 1, 1]]}
    assert c["curves"] == {"h": ["cos(t)", "sin(t)", "t/4"]}
    assert c["trange"] == [0, 12]


def test_surf_defaults_and_no_surface():
    c = compile_object(obj("@s = surf none x:[-1,1] y:[-1,1] z:[0,2] v:(0,0,0)->(1,0,1)\n"))
    assert c["expr"] is None and (c["zmin"], c["zmax"]) == (0, 2)
    assert (c["elev"], c["azim"], c["spin"]) == (28, -58, False)


@pytest.mark.parametrize("src", [
    "@s = surf x*y x:[-1,1]\n",                                    # manca y:[..]
    "@s = surf x*t x:[-1,1] y:[-1,1]\n",                           # t non e' una variabile della superficie
    "@s = surf x*y x:[-1,1] y:[-1,1] v:(0,0)->(1,1)\n",            # vettore 3D con due coordinate
    "@s = surf x*y x:[-1,1] y:[-1,1] h~(cos(t),sin(t))\n",         # curva con due componenti
])
def test_surf_rejects_bad_input(src):
    with pytest.raises(BlockError):
        compile_object(obj(src))


def test_proof_with_wide_formulas_is_stacked():
    wide = compile_object(obj('@p = proof "T"\n  E_e = E_x + \\sum_j |c_j - x_j|^2 - \\sum_j |x_j|^2 + \\int_0^T g(t) dt | uno\n  a | due\n'))
    short = compile_object(obj('@p = proof "T"\n  a+b | uno\n  = c | due\n'))
    assert wide["stack"] is True and short["stack"] is False
