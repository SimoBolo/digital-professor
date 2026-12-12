import test from "node:test";
import assert from "node:assert/strict";
import diagram from "../../src/dprof/player/diagram.js";

const { layoutDiagram } = diagram;

test("a chain flows left to right", () => {
  const l = layoutDiagram(["A", "B", "C"], [["A", "B"], ["B", "C"]]);
  assert.ok(l.pos.A.x < l.pos.B.x && l.pos.B.x < l.pos.C.x);
  assert.equal(l.pos.A.y, l.pos.B.y);
});

test("siblings share a column and get different rows", () => {
  const l = layoutDiagram(["A", "B", "C"], [["A", "B"], ["A", "C"]]);
  assert.equal(l.pos.B.x, l.pos.C.x);
  assert.notEqual(l.pos.B.y, l.pos.C.y);
});

test("a node reached by a longer path goes further right", () => {
  const l = layoutDiagram(["A", "B", "C"], [["A", "B"], ["B", "C"], ["A", "C"]]);
  assert.ok(l.pos.C.x > l.pos.B.x);
});

test("cycles terminate", () => {
  const l = layoutDiagram(["A", "B"], [["A", "B"], ["B", "A"]]);
  assert.ok(Number.isFinite(l.width) && Number.isFinite(l.height));
});

test("size covers all nodes", () => {
  const l = layoutDiagram(["A", "B", "C"], [["A", "B"], ["A", "C"]]);
  for (const id of ["A", "B", "C"]) {
    assert.ok(l.pos[id].x + l.nodeW <= l.width && l.pos[id].y + l.nodeH <= l.height);
  }
});

const { edgeGeometry, partialEdge } = diagram;
const chain = () => layoutDiagram(["A", "B"], [["A", "B"]]);

test("an edge runs from the source border to the target border", () => {
  const l = chain();
  const pts = edgeGeometry(l, "A", "B");
  assert.equal(pts[0].x, l.pos.A.x + l.nodeW);
  assert.equal(pts.at(-1).x, l.pos.B.x);
  assert.equal(pts.at(-1).y, l.pos.B.y + l.nodeH / 2);
});

test("at progress 0 nothing is drawn and the head is hidden", () => {
  const e = partialEdge(edgeGeometry(chain(), "A", "B"), 0);
  assert.equal(e.head, false);
  assert.equal(e.d, "");
});

test("the head travels with the tip and points along the edge", () => {
  const pts = edgeGeometry(chain(), "A", "B");
  const half = partialEdge(pts, 0.5), full = partialEdge(pts, 1);
  assert.equal(half.head, true);
  assert.ok(half.tip.x > pts[0].x && half.tip.x < full.tip.x);
  assert.ok(Math.abs(full.angle) < 1e-9);          // straight left-to-right chain
  assert.equal(full.tip.x, pts.at(-1).x);
});

test("the drawn line stops before the head so the tip is not poked through", () => {
  const pts = edgeGeometry(chain(), "A", "B");
  const full = partialEdge(pts, 1);
  const last = full.d.split("L").pop().trim().split(" ");
  assert.ok(+last[0] < full.tip.x);
});

test("a branch going down still gets a sensible angle", () => {
  const l = layoutDiagram(["A", "B", "C"], [["A", "B"], ["A", "C"]]);
  const pts = edgeGeometry(l, "A", "C");
  const e = partialEdge(pts, 1);
  assert.ok(Number.isFinite(e.angle));
});
