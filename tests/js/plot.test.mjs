import test from "node:test";
import assert from "node:assert/strict";
import plot from "../../src/dprof/player/plot.js";

const { niceTicks, lineSlope, viewFor } = plot;
const sq = (x) => x * x;

test("secant slope through two points", () => {
  assert.equal(lineSlope(sq, { x: 1, y: 1 }, { x: 3, y: 9 }), 4);
});

test("when the two points coincide the slope is the derivative", () => {
  assert.ok(Math.abs(lineSlope(sq, { x: 1, y: 1 }, { x: 1, y: 1 }) - 2) < 1e-4);
  assert.ok(Math.abs(lineSlope(sq, { x: 1, y: 1 }, { x: 1 + 1e-9, y: 1 }) - 2) < 1e-4);
});

test("niceTicks gives round steps inside the range", () => {
  assert.deepEqual(niceTicks(0, 10), [0, 2, 4, 6, 8, 10]);
  const t = niceTicks(-1, 5);
  assert.ok(t.includes(0) && t[0] >= -1 && t[t.length - 1] <= 5);
});

test("view covers the curve and the points, and ignores explosive values", () => {
  const v = viewFor({ expr: "x^2", xmin: -2, xmax: 2, points: { A: { x: 1 } } }, sq);
  assert.ok(v.ymin <= 0 && v.ymax >= 4);
  const w = viewFor({ expr: "1/x", xmin: -1, xmax: 1, points: {} }, (x) => 1 / x);
  assert.ok(Number.isFinite(w.ymin) && Number.isFinite(w.ymax) && w.ymax < 1e4);
});

const { computeView, samplesFor, fieldArrows } = plot;

test("samples: polar r=1 draws the unit circle, parametric follows the components", () => {
  const polar = samplesFor({ mode: "polar", expr: "1", var: "t", xmin: 0, xmax: 6.2832 }, 100)[0];
  assert.ok(polar.every((p) => Math.abs(Math.hypot(p.x, p.y) - 1) < 1e-9));
  const par = samplesFor({ mode: "param", fx: "2*cos(t)", fy: "sin(t)", var: "t", xmin: 0, xmax: 3.14159 }, 50)[0];
  assert.ok(Math.abs(par[0].x - 2) < 1e-9 && Math.abs(par.at(-1).x + 2) < 1e-3);
});

test("samples: extra curves share the variable and come back by name", () => {
  const s = samplesFor({ mode: "fn", expr: "x", var: "x", xmin: 0, xmax: 1, curves: { g: "2*x" } }, 10);
  assert.equal(s.length, 2);
  assert.equal(s[1].at(-1).y, 2);
});

test("view: explicit y range is honoured and equal aspect matches the drawing area", () => {
  const o = { mode: "none", xmin: -1, xmax: 1, ymin: -3, ymax: 3, equal: true, points: {}, vectors: {}, segs: {}, circles: {} };
  const v = computeView(o, [], 2);
  assert.ok(Math.abs((v.xmax - v.xmin) / (v.ymax - v.ymin) - 2) < 1e-9);
  assert.ok(v.ymin <= -3 && v.ymax >= 3 && v.xmin <= -1 && v.xmax >= 1);
});

test("view: a polar curve and a circle fit with margins, and vectors are included", () => {
  const o = { mode: "polar", expr: "2", var: "t", xmin: 0, xmax: 6.2832, equal: true, points: {}, vectors: { v: [[0, 0], [3, 0]] }, segs: {}, circles: {} };
  const v = computeView(o, samplesFor(o, 200), 1.5);
  assert.ok(v.xmax >= 3 && v.xmin <= -2 && v.ymax >= 2 && v.ymin <= -2);
});

test("view: asymptotes do not blow the y range of a function", () => {
  const o = { mode: "fn", expr: "1/x", var: "x", xmin: -1, xmax: 1, points: {}, vectors: {}, segs: {}, circles: {}, curves: {} };
  const v = computeView(o, samplesFor(o, 400), 1.7);
  assert.ok(Number.isFinite(v.ymax) && v.ymax < 1e3);
});

test("field arrows: a grid of normalized directions, zero field skipped", () => {
  const a = fieldArrows((x, y) => -y, (x, y) => x, { xmin: -1, xmax: 1, ymin: -1, ymax: 1 }, 5, 5);
  assert.ok(a.length > 0 && a.length <= 25);
  const p = a.find((q) => q.x > 0.4 && Math.abs(q.y) < 1e-9);
  assert.ok(p && p.dx === 0 && p.dy > 0 && p.mag > 0 && p.mag <= 1);   // counter-clockwise rotation field
  assert.equal(fieldArrows(() => 0, () => 0, { xmin: 0, xmax: 1, ymin: 0, ymax: 1 }, 3, 3).length, 0);
});
