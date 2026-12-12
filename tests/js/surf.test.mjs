import test from "node:test";
import assert from "node:assert/strict";
import surf from "../../src/dprof/player/surf.js";

const { project, surfaceQuads, colorAt, boxFor } = surf;
const near = (a, b, m) => assert.ok(Math.abs(a - b) < 1e-9, `${m || ""} ${a} != ${b}`);

test("projection: x goes right and z goes up when looking from the front", () => {
  const a = project([1, 0, 0], 0, 0), c = project([0, 0, 1], 0, 0);
  near(a.x, 1); near(a.y, 0);
  near(c.x, 0); near(c.y, 1);
});

test("projection: from above the y axis points up the screen and z collapses", () => {
  const b = project([0, 1, 0], 90, 0), c = project([0, 0, 1], 90, 0);
  near(b.y, 1); near(c.y, 0);
});

test("projection: azimuth rotates around the vertical axis", () => {
  const p = project([1, 0, 0], 0, 90);
  near(p.x, 0);
  assert.ok(Math.abs(p.depth) > 0.99);
});

test("quads are sorted far to near and carry a height in 0..1", () => {
  const box = { xmin: -1, xmax: 1, ymin: -1, ymax: 1, zmin: -1, zmax: 1 };
  const q = surfaceQuads((x, y) => x * y, box, 6, 30, -50, 1);
  assert.equal(q.length, 36);
  for (let i = 1; i < q.length; i++) assert.ok(q[i - 1].depth >= q[i].depth);
  assert.ok(q.every((k) => k.h >= 0 && k.h <= 1 && k.pts.length === 4));
});

test("quads flatten with the growth factor", () => {
  const box = { xmin: -1, xmax: 1, ymin: -1, ymax: 1, zmin: -1, zmax: 1 };
  const flat = surfaceQuads((x, y) => x * y, box, 4, 30, -50, 0);
  const full = surfaceQuads((x, y) => x * y, box, 4, 30, -50, 1);
  const spread = (qs) => Math.max(...qs.flatMap((k) => k.pts.map((p) => p.y))) - Math.min(...qs.flatMap((k) => k.pts.map((p) => p.y)));
  assert.ok(spread(flat) < spread(full));
});

test("colour scale differs at the two ends and is a valid rgb()", () => {
  assert.notEqual(colorAt(0), colorAt(1));
  assert.match(colorAt(0.5), /^rgb\(\d+, ?\d+, ?\d+\)$/);
});

test("box includes the surface domain, explicit z, and extra geometry", () => {
  const f = (x, y) => x + y;
  const b = boxFor({ xmin: -1, xmax: 1, ymin: -1, ymax: 1, points: { P: [3, 0, 5] }, vectors: {}, curves: {} }, f, []);
  assert.ok(b.xmax >= 3 && b.zmax >= 5 && b.zmin <= -2);
  const c = boxFor({ xmin: 0, xmax: 1, ymin: 0, ymax: 1, zmin: 0, zmax: 2, points: {}, vectors: {}, curves: {} }, null, []);
  assert.equal(c.zmin, 0); assert.equal(c.zmax, 2);
});
