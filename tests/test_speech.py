from dprof.model import Math, RefTok, Text
from dprof.speech import latex_to_it, speak


def test_powers():
    assert latex_to_it("x^2") == "x al quadrato"
    assert latex_to_it("x^3") == "x al cubo"
    assert latex_to_it("x^n") == "x alla n"


def test_fraction_sqrt_limit_arrow():
    assert latex_to_it(r"\frac{a}{b}") == "a fratto b"
    assert latex_to_it(r"\sqrt{x}") == "radice quadrata di x"
    assert latex_to_it(r"h \to 0") == "h che tende a 0"


def test_function_application_and_operators():
    assert latex_to_it("f(x+h)") == "f di x più h"
    assert latex_to_it(r"\frac{f(x+h)-f(x)}{h}") == "f di x più h meno f di x fratto h"


def test_math_override_used():
    spoken = speak([Text("Vale "), Math("x^2", "x al quadrato"), Text(" sempre.")])
    assert spoken.text == "Vale x al quadrato sempre."


def test_math_converted_and_punctuation_attached():
    spoken = speak([Text("Sia "), Math("x^2"), Text(".")])
    assert spoken.text == "Sia x al quadrato."
    assert spoken.words == ["Sia", "x", "al", "quadrato."]


def test_ref_at_points_to_next_word():
    spoken = speak([Text("Ora "), RefTok("g", None, None, False, 1), Text("guarda")])
    assert spoken.words == ["Ora", "guarda"]
    assert spoken.ref_at == [1]


def test_ref_after_last_word_points_past_end():
    spoken = speak([Text("Fine. "), RefTok("g", None, None, False, 1)])
    assert spoken.ref_at == [len(spoken.words)]


def test_pronunciation_dictionary_whole_word_case_insensitive():
    spoken = speak([Text("Il teorema di taylor e Taylorino.")], {"Taylor": "Tèilor"})
    assert spoken.text == "Il teorema di Tèilor e Taylorino."


import pytest


@pytest.mark.parametrize("latex, spoken", [
    (r"|x_j|^2", "modulo di x j al quadrato"),
    (r"\left|z\right|", "modulo di z"),
    (r"\|\vec{x}\|", "norma di vettore x"),
    (r"\langle x, \phi_j \rangle", "prodotto scalare di x e fi j"),
    (r"\sum_{k=1}^{J} x_k", "sommatoria per k da 1 a J di x k"),
    (r"\int_{a}^{b} f(x)\,dx", "integrale da a a b di f di x d x"),
    (r"\int f", "integrale di f"),
    (r"\lim_{h \to 0} g(h)", "limite per h che tende a 0 di g di h"),
    (r"\oint \vec{E}\cdot d\vec{l}", "integrale chiuso di vettore E per d vettore l"),
    (r"\hat{x}", "x cappello"),
    (r"\bar{x}", "x segnato"),
    (r"\dot{x}", "x punto"),
    (r"x^{*}", "x coniugato"),
    (r"x'", "x primo"),
    (r"\nabla \cdot \vec{E}", "divergenza di vettore E"),
    (r"\nabla \times \vec{H}", "rotore di vettore H"),
    (r"\nabla^2 V", "laplaciano di V"),
    (r"\nabla f", "gradiente di f"),
    (r"\frac{\partial u}{\partial t}", "derivata parziale di u rispetto a t"),
    (r"\frac{d f}{d x}", "derivata di f rispetto a x"),
    (r"\frac{\partial^2 u}{\partial x^2}", "derivata seconda parziale di u rispetto a x"),
    (r"\frac{d}{dt}", "derivata rispetto a t"),
    (r"\frac{1}{2}", "un mezzo"),
    (r"0.5", "0 virgola 5"),
    (r"\epsilon_0 \mu_0", "epsilon 0 mi 0"),
    (r"\Omega \eta \xi \psi \chi \kappa \nu", "omega maiuscola eta csi psi chi cappa ni"),
    (r"A \propto B", "A proporzionale a B"),
    (r"E \perp H", "E perpendicolare a H"),
    (r"a \Rightarrow b", "a implica b"),
    (r"a \Leftrightarrow b", "a se e solo se b"),
    (r"x \ast h", "x convoluto con h"),
    (r"\Re\{z\}", "parte reale di z"),
    (r"90^{\circ}", "90 gradi"),
    (r"\begin{gathered} a \\ b \end{gathered}", "a b"),
    (r"x \gg y", "x molto maggiore di y"),
])
def test_engineering_speech(latex, spoken):
    assert latex_to_it(latex) == spoken


@pytest.mark.parametrize("latex, spoken", [
    (r"10 \text{ dB}", "10 decibel"),
    (r"f_c = 2 \text{ GHz}", "f c uguale a 2 gigahertz"),
    (r"P = -30\,\mathrm{dBm}", "P uguale a meno 30 decibel milliwatt"),
    (r"\oint \vec{E}\cdot dS", "integrale chiuso di vettore E per d S"),
])
def test_units_and_differentials(latex, spoken):
    assert latex_to_it(latex) == spoken
