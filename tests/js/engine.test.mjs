import test from "node:test";
import assert from "node:assert/strict";
import engine from "../../src/dprof/player/engine.js";

const { stateAt, sentenceAt, repeatTarget, chapterStarts } = engine;

const lesson = {
  total_ms: 20000,
  scenes: [{ id: "s1", title: "Uno", start_ms: 0 }, { id: "s2", title: "Due", start_ms: 6000 }],
  sentences: [
    { id: "t0", scene: "s1", start_ms: 0, end_ms: 2000 },
    { id: "t1", scene: "s1", start_ms: 2500, end_ms: 5500 },
    { id: "t2", scene: "s2", start_ms: 6000, end_ms: 6800, kind: "predict" },
    { id: "t3", scene: "s2", start_ms: 14000, end_ms: 15000 },
  ],
  objects: {
    g: { kind: "plot" },
    p: { kind: "proof", step_dwell: [1, 1, 1] },
    d: { kind: "def" },
  },
  events: [
    { t_ms: 0, op: "scene", scene: "s1" },
    { t_ms: 1000, op: "ref", scene: "s1", target: "g" },
    { t_ms: 3000, op: "ref", scene: "s1", target: "g", sub: "A" },
    { t_ms: 3100, op: "ref", scene: "s1", target: "g", sub: "B", arg: "A" },
    { t_ms: 3200, op: "ref", scene: "s1", target: "p" },
    { t_ms: 3400, op: "ref", scene: "s1", target: "p" },
    { t_ms: 3600, op: "ref", scene: "s1", target: "p" },
    { t_ms: 3700, op: "ref", scene: "s1", target: "p" },
    { t_ms: 5000, op: "hide", scene: "s1", target: "g" },
    { t_ms: 6000, op: "scene", scene: "s2" },
    { t_ms: 6000, op: "predict", scene: "s2", arg: "Q?" },
    { t_ms: 12800, op: "answer", scene: "s2", arg: "R" },
    { t_ms: 14100, op: "ref", scene: "s2", target: "d" },
  ],
};

const names = (s) => s.visible.map((v) => v.name);
const vis = (s, n) => s.visible.find((v) => v.name === n);

test("nothing visible before the first reference", () => {
  const s = stateAt(lesson, 500);
  assert.equal(s.scene, "s1");
  assert.deepEqual(s.visible, []);
});

test("reference shows an object, then highlights a sub-part", () => {
  assert.deepEqual(names(stateAt(lesson, 1000)), ["g"]);
  const g = vis(stateAt(lesson, 3000), "g");
  assert.deepEqual(g.hl, ["A"]);
  assert.deepEqual(g.seen, ["A"]);
});

test("target makes an animation record", () => {
  const g = vis(stateAt(lesson, 3200), "g");
  assert.deepEqual(g.hl, ["B"]);
  assert.deepEqual(g.seen, ["A", "B"]);
  assert.deepEqual(g.anim, { sub: "B", to: "A", t0: 3100 });
});

test("stepped objects advance one step per reference and clamp", () => {
  assert.equal(vis(stateAt(lesson, 3200), "p").step, 1);
  assert.equal(vis(stateAt(lesson, 3400), "p").step, 2);
  assert.equal(vis(stateAt(lesson, 3600), "p").step, 3);
  assert.equal(vis(stateAt(lesson, 3800), "p").step, 3);
});

test("state is a pure function of time: seeking back equals fresh computation", () => {
  const fresh = JSON.stringify(stateAt(lesson, 2500));
  stateAt(lesson, 9000);
  stateAt(lesson, 4000);
  assert.equal(JSON.stringify(stateAt(lesson, 2500)), fresh);
});

test("hide removes an object and a new scene clears everything", () => {
  assert.deepEqual(names(stateAt(lesson, 5100)), ["p"]);
  const s = stateAt(lesson, 6100);
  assert.equal(s.scene, "s2");
  assert.deepEqual(s.visible, []);
});

test("prediction: question, then answer, then cleared when speech resumes", () => {
  const q = stateAt(lesson, 8000).predict;
  assert.deepEqual(q, { question: "Q?", answer: null, t0: 6000, answerT: 12800 });
  assert.equal(stateAt(lesson, 13000).predict.answer, "R");
  assert.equal(stateAt(lesson, 14500).predict, null);
});

test("sentenceAt at the boundaries", () => {
  assert.equal(sentenceAt(lesson, -1), -1);
  assert.equal(sentenceAt(lesson, 0), 0);
  assert.equal(sentenceAt(lesson, 2200), 0);
  assert.equal(sentenceAt(lesson, 2500), 1);
  assert.equal(sentenceAt(lesson, 19000), 3);
});

test("repeatTarget: start of this sentence, or the previous one if just started", () => {
  assert.equal(repeatTarget(lesson, 800), 0);
  assert.equal(repeatTarget(lesson, 2000), 0);
  assert.equal(repeatTarget(lesson, 3000), 0);
  assert.equal(repeatTarget(lesson, 4500), 2500);
  assert.equal(repeatTarget(lesson, 100), 0);
});

test("chapterStarts", () => {
  assert.deepEqual(chapterStarts(lesson), [
    { id: "s1", title: "Uno", t: 0 },
    { id: "s2", title: "Due", t: 6000 },
  ]);
});

test("every target reference is kept in anims, the last one in anim", () => {
  const l = {
    total_ms: 5000, scenes: [{ id: "s1", title: "x", start_ms: 0 }], sentences: [],
    objects: { d: { kind: "diagram" } },
    events: [
      { t_ms: 0, op: "scene", scene: "s1" },
      { t_ms: 100, op: "ref", target: "d", sub: "A", arg: "B" },
      { t_ms: 900, op: "ref", target: "d", sub: "B", arg: "C" },
    ],
  };
  const d = stateAt(l, 1000).visible[0];
  assert.deepEqual(d.anims, [{ sub: "A", to: "B", t0: 100 }, { sub: "B", to: "C", t0: 900 }]);
  assert.deepEqual(d.anim, { sub: "B", to: "C", t0: 900 });
  assert.deepEqual(stateAt(l, 500).visible[0].anims, [{ sub: "A", to: "B", t0: 100 }]);
});

const { subtitleChunks, activeWord, makeClock } = engine;
const W = (n, punct = {}) => Array.from({ length: n }, (_, i) => ({ w: "p" + i + (punct[i] || ""), s: i * 300, e: i * 300 + 250 }));

test("a short sentence is a single subtitle block", () => {
  assert.deepEqual(subtitleChunks(W(10), 12), [[0, 10]]);
});

test("a long sentence is split in balanced blocks of at most max words", () => {
  const ch = subtitleChunks(W(29), 12);
  assert.equal(ch.length, 3);
  assert.ok(ch.every(([a, b]) => b - a <= 12 && b - a >= 8));
  assert.equal(ch[0][0], 0); assert.equal(ch.at(-1)[1], 29);
  ch.slice(1).forEach(([a], i) => assert.equal(a, ch[i][1]));
});

test("blocks prefer to break after punctuation near the ideal cut", () => {
  const ch = subtitleChunks(W(24, { 10: "," }), 12);
  assert.deepEqual(ch[0], [0, 11]);
});

test("the highlighted word holds until the next one starts (no flicker in the gaps)", () => {
  const ws = W(3);
  assert.equal(activeWord(ws, -5), -1);
  assert.equal(activeWord(ws, 100), 0);
  assert.equal(activeWord(ws, 280), 0);   // gap between word 0 end (250) and word 1 start (300)
  assert.equal(activeWord(ws, 300), 1);
  assert.equal(activeWord(ws, 99999), 2);
});

test("the smooth clock is monotonic while playing and resyncs on seeks", () => {
  const clock = makeClock();
  assert.equal(clock(1000, false, 0, 1), 1000);                 // paused: raw audio time
  let prev = clock(1000, true, 0, 1);
  for (let i = 1; i <= 20; i++) {                               // jittery audio clock (steps of 40 ms, one stale)
    const audio = 1000 + Math.floor(i / 2) * 40 * 2 - (i % 5 === 0 ? 40 : 0);
    const t = clock(audio, true, i * 16, 1);
    assert.ok(t >= prev, `went backwards at ${i}: ${t} < ${prev}`);
    prev = t;
  }
  assert.equal(clock(20000, true, 400, 1), 20000);              // seek > threshold: follow the audio
});

test("the smooth clock honours the playback rate", () => {
  const clock = makeClock();
  clock(0, true, 0, 2);
  assert.ok(Math.abs(clock(0, true, 100, 2) - 200) < 1);
});

test("state records when an object and each of its parts first appeared", () => {
  const s = stateAt(lesson, 3150);
  const g = vis(s, "g");
  assert.equal(g.firstRef, 1000);
  assert.equal(g.seenAt.A, 3000);
  assert.equal(g.seenAt.B, 3100);
  stateAt(lesson, 3500);
  assert.equal(vis(stateAt(lesson, 4000), "g").seenAt.A, 3000);   // a re-reference does not move it
});
