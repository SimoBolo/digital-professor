import test from "node:test";
import assert from "node:assert/strict";
import expr from "../../src/dprof/player/expr.js";

const { evaluate, compile } = expr;
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} != ${b}`);

test("basic arithmetic and powers", () => {
  assert.equal(evaluate("x^2/4", { x: 2 }), 1);
  assert.equal(evaluate("1+2*3", {}), 7);
  assert.equal(evaluate("(1+2)*3", {}), 9);
});

test("power is right associative and binds tighter than unary minus", () => {
  assert.equal(evaluate("2^3^2", {}), 512);
  assert.equal(evaluate("-x^2", { x: 3 }), -9);
  assert.equal(evaluate("x^-1", { x: 2 }), 0.5);
});

test("implicit multiplication", () => {
  assert.equal(evaluate("2x+1", { x: 3 }), 7);
  assert.equal(evaluate("2(x+1)", { x: 1 }), 4);
  assert.equal(evaluate("3pi", {}), 3 * Math.PI);
});

test("functions and constants", () => {
  near(evaluate("sin(pi/2)", {}), 1);
  near(evaluate("ln(e)", {}), 1);
  assert.equal(evaluate("sqrt(abs(x))", { x: -4 }), 2);
  assert.equal(evaluate("e^x", { x: 0 }), 1);
  near(evaluate("exp(1)", {}), Math.E);
});

test("unknown identifiers and malformed input throw", () => {
  assert.throws(() => evaluate("foo(x)", { x: 1 }));
  assert.throws(() => evaluate("y+1", { x: 1 }));
  assert.throws(() => evaluate("1+", {}));
  assert.throws(() => evaluate("sin x", { x: 1 }));
  assert.throws(() => evaluate("constructor", {}));
});

test("compile parses once and returns a function of x", () => {
  const f = compile("x^2");
  assert.equal(f(3), 9);
  assert.equal(f(-2), 4);
});

test("other variable names and two variables", () => {
  const f = expr.compileN("x*y + t", ["x", "y", "t"]);
  assert.equal(f(2, 3, 1), 7);
  assert.equal(expr.compile("sin(t)", "t")(Math.PI / 2), 1);
  assert.throws(() => expr.compile("sin(t)")(1));           // t is not a variable here
});

test("pulse and window functions", () => {
  const ev = (s, x) => expr.compile(s)(x);
  assert.equal(ev("rect(x)", 0.2), 1);
  assert.equal(ev("rect(x)", 0.7), 0);
  assert.equal(ev("step(x)", -1), 0);
  assert.equal(ev("step(x)", 0), 1);
  assert.equal(ev("tri(x)", 0.25), 0.75);
  assert.equal(ev("tri(x)", 2), 0);
  assert.equal(ev("sinc(x)", 0), 1);
  assert.ok(Math.abs(ev("sinc(x)", 1)) < 1e-12);
  assert.equal(ev("sgn(x)", -3), -1);
  assert.equal(ev("floor(x)", 2.7), 2);
});

test("two-argument functions", () => {
  const ev = (s, x) => expr.compile(s)(x);
  assert.equal(ev("max(x, 0)", -2), 0);
  assert.equal(ev("min(x, 3)", 5), 3);
  assert.ok(Math.abs(ev("atan2(1, 1)", 0) - Math.PI / 4) < 1e-12);
  assert.throws(() => ev("max(x)", 1));
});

test("hyperbolic and inverse trigonometric functions", () => {
  const ev = (s, x) => expr.compile(s)(x);
  assert.ok(Math.abs(ev("tanh(x)", 0)) < 1e-12);
  assert.ok(Math.abs(ev("atan(x)", 1) - Math.PI / 4) < 1e-12);
  assert.equal(ev("log10(x)", 100), 2);
});
