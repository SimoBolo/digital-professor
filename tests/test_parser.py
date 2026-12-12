import pytest

from dprof.model import Math, Obj, Predict, RefTok, ScriptError, Sentence, Text
from dprof.parser import parse_script


def sentences(lesson):
    return [i for s in lesson.scenes for i in s.items if isinstance(i, Sentence)]


def test_header_defaults():
    lesson = parse_script("# A\nCiao.\n")
    assert lesson.voice == "it-IT-IsabellaNeural"
    assert lesson.lang == "it"
    assert lesson.predict is True
    off = parse_script("lezione: T\nprevisione: off\n\n# A\nCiao.\n")
    assert off.predict is False
    assert off.title == "T"


def test_ref_tokens():
    lesson = parse_script("# A\nGuarda {g.A}il punto.\n")
    assert sentences(lesson)[0].parts == [
        Text("Guarda "),
        RefTok("g", "A", None, False, 2),
        Text("il punto."),
    ]
    lesson = parse_script("# A\nOra {g.B->A}ruota. {-g}Via.\n")
    refs = [p for s in sentences(lesson) for p in s.parts if isinstance(p, RefTok)]
    assert (refs[0].sub, refs[0].target, refs[0].hide) == ("B", "A", False)
    assert (refs[1].name, refs[1].hide) == ("g", True)


def test_sentence_split_keeps_decimals():
    lesson = parse_script("# A\nVale 3.5 volte, es. due. Poi basta.\n")
    got = [s.parts for s in sentences(lesson)]
    assert got == [[Text("Vale 3.5 volte, es. due.")], [Text("Poi basta.")]]


def test_math_dots_not_split():
    lesson = parse_script("# A\nSia $a. B$ un numero. Fine.\n")
    s = sentences(lesson)
    assert len(s) == 2
    assert s[0].parts == [Text("Sia "), Math("a. B", None), Text(" un numero.")]


def test_math_spoken_override():
    lesson = parse_script("# A\nVale $x^2|x al quadrato$ sempre.\n")
    assert sentences(lesson)[0].parts[1] == Math("x^2", "x al quadrato")
    lesson = parse_script("# A\nVale $|x|+1$ sempre.\n")
    assert sentences(lesson)[0].parts[1] == Math("|x|+1", None)


def test_paragraph_and_scenes():
    lesson = parse_script("# Uno\nPrima frase.\n\nSeconda.\n# Due\nTerza.\n")
    assert [s.id for s in lesson.scenes] == ["s1", "s2"]
    assert [s.title for s in lesson.scenes] == ["Uno", "Due"]
    first, second = sentences(lesson)[0], sentences(lesson)[1]
    assert first.para_end is True
    assert second.para_end is False
    assert first.scene == "s1"


def test_predict():
    lesson = parse_script("# A\n? Cosa succede a $h$? = tende a zero\n")
    p = lesson.scenes[0].items[0]
    assert isinstance(p, Predict)
    assert p.answer == "tende a zero"
    assert p.question == [Text("Cosa succede a "), Math("h", None), Text("?")]


def test_object_body():
    src = '# A\n@p = proof "T"\n  a | uno\n  = b | due\nParlato.\n'
    lesson = parse_script(src)
    obj = lesson.scenes[0].objects[0]
    assert obj == Obj("p", "proof", '"T"', ["a | uno", "= b | due"], 2)
    assert len(sentences(lesson)) == 1


def test_error_line():
    with pytest.raises(ScriptError) as e:
        parse_script("@x plot")
    assert e.value.line == 1
    with pytest.raises(ScriptError) as e:
        parse_script("# A\nVale $x sempre.\n")
    assert e.value.line == 2


def test_object_label_after_double_slash():
    lesson = parse_script('# A\n@g = plot x^2  x:[0,1]  // Grafico: la parabola\n@d = def "Uno" $a$\nTesto.\n')
    g, d = lesson.scenes[0].objects
    assert g.label == "Grafico: la parabola" and g.args == "x^2  x:[0,1]"
    assert d.label == ""


def test_double_slash_inside_latex_is_not_a_label():
    lesson = parse_script('# A\n@d = def "Uno" $a \\\\ b$ // Etichetta\nTesto.\n')
    assert lesson.scenes[0].objects[0].label == "Etichetta"


def test_label_on_object_without_args():
    lesson = parse_script('# A\n@f = figura // Una figura\n  <svg></svg>\nTesto.\n')
    o = lesson.scenes[0].objects[0]
    assert o.label == "Una figura" and o.args == ""
