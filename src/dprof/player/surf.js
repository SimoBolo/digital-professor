/* Grafici 3D: superficie z=f(x,y), curve, vettori e punti nello spazio.
   Proiezione ortografica ruotabile + algoritmo del pittore: nessuna libreria. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./expr.js"), require("./diagram.js"));
  else root.Surf = factory(root.Expr, root.Diagram);
})(typeof self !== "undefined" ? self : this, function (Expr, Diagram) {
  const ZS = 0.8;                                   // altezza del cubo rispetto alla larghezza (coordinate normalizzate)
  const rad = (d) => (d * Math.PI) / 180;

  /** Proietta un punto normalizzato (x,y in [-1,1], z in [-ZS,ZS]): x a destra, y verso l'alto, depth = lontananza. */
  function project(p, elev, azim) {
    const th = rad(azim), ph = rad(elev);
    const x1 = p[0] * Math.cos(th) - p[1] * Math.sin(th);
    const y1 = p[0] * Math.sin(th) + p[1] * Math.cos(th);
    return { x: x1, y: y1 * Math.sin(ph) + p[2] * Math.cos(ph), depth: y1 * Math.cos(ph) - p[2] * Math.sin(ph) };
  }

  const STOPS = [[30, 64, 175], [56, 189, 200], [250, 204, 21]];
  function colorAt(h) {
    const k = Math.min(Math.max(h, 0), 1) * (STOPS.length - 1), i = Math.min(Math.floor(k), STOPS.length - 2), u = k - i;
    const c = STOPS[i].map((v, j) => Math.round(v + (STOPS[i + 1][j] - v) * u));
    return `rgb(${c[0]}, ${c[1]}, ${c[2]})`;
  }

  /** Scatola dei dati: dominio, intervallo z (esplicito o dalla superficie) e ingombro di punti/vettori/curve. */
  function boxFor(o, f, curvePts) {
    const b = { xmin: o.xmin, xmax: o.xmax, ymin: o.ymin, ymax: o.ymax, zmin: Infinity, zmax: -Infinity };
    const addXYZ = (x, y, z) => {
      b.xmin = Math.min(b.xmin, x); b.xmax = Math.max(b.xmax, x);
      b.ymin = Math.min(b.ymin, y); b.ymax = Math.max(b.ymax, y);
      if (Number.isFinite(z)) { b.zmin = Math.min(b.zmin, z); b.zmax = Math.max(b.zmax, z); }
    };
    if (f) {
      for (let i = 0; i <= 20; i++) for (let j = 0; j <= 20; j++) {
        const z = f(o.xmin + ((o.xmax - o.xmin) * i) / 20, o.ymin + ((o.ymax - o.ymin) * j) / 20);
        if (Number.isFinite(z)) { b.zmin = Math.min(b.zmin, z); b.zmax = Math.max(b.zmax, z); }
      }
    }
    Object.values(o.points || {}).forEach((p) => addXYZ(p[0], p[1], p.length > 2 ? p[2] : f ? f(p[0], p[1]) : NaN));
    Object.values(o.vectors || {}).forEach(([p, q]) => { addXYZ(p[0], p[1], p[2]); addXYZ(q[0], q[1], q[2]); });
    (curvePts || []).forEach((p) => addXYZ(p[0], p[1], p[2]));
    if (o.zmin !== undefined) { b.zmin = o.zmin; b.zmax = o.zmax; }
    if (!Number.isFinite(b.zmin)) { b.zmin = -1; b.zmax = 1; }
    if (b.zmax - b.zmin < 1e-9) { b.zmin -= 1; b.zmax += 1; }
    return b;
  }

  /** Funzione dati -> coordinate normalizzate. */
  function normalizer(box, grow) {
    const g = grow === undefined ? 1 : grow;
    return (x, y, z) => [
      ((x - box.xmin) / (box.xmax - box.xmin)) * 2 - 1,
      ((y - box.ymin) / (box.ymax - box.ymin)) * 2 - 1,
      Math.max(-ZS, Math.min(ZS, (((z - box.zmin) / (box.zmax - box.zmin)) * 2 - 1) * ZS)) * g,
    ];
  }

  /** Quadrilateri della superficie, ordinati dal piu' lontano al piu' vicino. */
  function surfaceQuads(f, box, n, elev, azim, grow) {
    const norm = normalizer(box, grow);
    const grid = [];
    for (let i = 0; i <= n; i++) {
      grid.push([]);
      for (let j = 0; j <= n; j++) {
        const x = box.xmin + ((box.xmax - box.xmin) * i) / n, y = box.ymin + ((box.ymax - box.ymin) * j) / n, z = f(x, y);
        grid[i].push(Number.isFinite(z) ? { p: project(norm(x, y, z), elev, azim), h: (z - box.zmin) / (box.zmax - box.zmin) } : null);
      }
    }
    const quads = [];
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
      const c = [grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]];
      if (c.some((q) => !q)) continue;
      quads.push({
        pts: c.map((q) => ({ x: q.p.x, y: q.p.y })),
        depth: c.reduce((a, q) => a + q.p.depth, 0) / 4,
        h: Math.min(Math.max(c.reduce((a, q) => a + q.h, 0) / 4, 0), 1),
      });
    }
    return quads.sort((a, b) => b.depth - a.depth);
  }

  const NS = "http://www.w3.org/2000/svg";
  const s = (tag, attrs, parent) => {
    const e = document.createElementNS(NS, tag);
    Object.entries(attrs || {}).forEach(([k, v]) => e.setAttribute(k, v));
    if (parent) parent.appendChild(e);
    return e;
  };
  const clamp01 = (v) => Math.min(Math.max(v, 0), 1);
  const ease = (k) => k * k * (3 - 2 * k);
  const easeOut = (k) => 1 - Math.pow(1 - k, 3);
  const fmt = (v) => String(Math.round(v * 100) / 100).replace("-", "−");
  const HEAD = "M0 0 L-13 -6.5 L-13 6.5 z";

  function create(o) {
    const W = 760, H = 440, SC = 160, CX = W / 2, CY = H / 2 + 6, N = 26;
    const f = o.expr ? Expr.compileN(o.expr, ["x", "y"]) : null;
    const curveFns = Object.entries(o.curves || {}).map(([name, c]) => [name, c.map((e) => Expr.compile(e, "t"))]);
    const T = o.trange || [0, 6.2832], CS = 160;
    const curvePts = curveFns.map(([name, fs]) => [name, Array.from({ length: CS + 1 }, (_, i) => { const t = T[0] + ((T[1] - T[0]) * i) / CS; return fs.map((g) => g(t)); })]);
    const box = boxFor(o, f, curvePts.flatMap(([, p]) => p));
    const wrap = document.createElement("div");
    wrap.className = "obj obj-surf";
    const svg = s("svg", { class: "plot surf", viewBox: `0 0 ${W} ${H}`, role: "img" }, wrap);
    const floorG = s("g", { class: "surf-floor" }, svg);
    const meshG = s("g", { class: "surf-mesh" }, svg);
    const overG = s("g", { class: "surf-over" }, svg);
    const quads = f ? Array.from({ length: N * N }, () => s("path", { class: "sq" }, meshG)) : [];
    const px = (p) => (CX + SC * p.x).toFixed(1) + " " + (CY - SC * p.y).toFixed(1);

    const floorLines = [], labels = {};
    for (let i = 0; i <= 4; i++) { floorLines.push(s("line", { class: "grid" }, floorG), s("line", { class: "grid" }, floorG)); }
    const axisLine = s("line", { class: "axis" }, floorG);
    ["x", "y", "z", "zlo", "zhi"].forEach((k) => { labels[k] = s("text", { class: "tick surf-tick", "text-anchor": "middle" }, floorG); });
    labels.x.textContent = "x"; labels.y.textContent = "y"; labels.z.textContent = "z";
    labels.zlo.textContent = fmt(box.zmin); labels.zhi.textContent = fmt(box.zmax);

    const curveEls = curvePts.map(([name], i) => ({ name, el: s("path", { class: "curve curve3 c" + (i % 3) }, overG) }));
    const vecEls = Object.entries(o.vectors || {}).map(([name, [p, q]]) => {
      const grp = s("g", { class: "vec-g" }, overG);
      return { name, p, q, grp, line: s("path", { class: "vec" }, grp), head: s("path", { class: "vec-head", d: HEAD }, grp),
               label: name[0] === "_" ? null : Object.assign(s("text", { class: "ptlabel vlabel" }, grp), { textContent: name }) };
    });
    const ptEls = Object.entries(o.points || {}).map(([name, p]) => {
      const grp = s("g", { class: "pt" }, overG);
      const t = name[0] === "_" ? null : s("text", { class: "ptlabel" }, grp);
      if (t) t.textContent = name;
      return { name, p, grp, c: s("circle", { r: 7 }, grp), t };
    });

    let lastKey = "";
    wrap._update = (st, t) => {
      const t0 = st.firstRef !== undefined ? st.firstRef : 0;
      const grow = f ? ease(clamp01((t - t0) / 1600)) : 1;
      const azim = o.azim + (o.spin ? ((t - t0) * 0.012) % 360 : 0);
      const seen = new Set(st.seen);
      const at = (name) => (st.seenAt && st.seenAt[name] !== undefined ? st.seenAt[name] : -1e9);
      const prog = (name, ms) => easeOut(clamp01((t - at(name)) / ms));
      const key = [azim.toFixed(1), grow.toFixed(2), st.seen.join(), st.hl.join(), ...[...seen].map((n) => Math.floor(prog(n, 900) * 24))].join("|");
      if (key === lastKey) return;
      lastKey = key;
      const norm = normalizer(box, grow), flat = normalizer(box, 1);
      const P = (x, y, z) => project(norm(x, y, z), o.elev, azim);

      // pavimento e assi
      const zf = ZS * -1;
      for (let i = 0; i <= 4; i++) {
        const u = -1 + i * 0.5;
        const a = project([u, -1, zf], o.elev, azim), b = project([u, 1, zf], o.elev, azim);
        const c = project([-1, u, zf], o.elev, azim), d = project([1, u, zf], o.elev, azim);
        [[floorLines[2 * i], a, b], [floorLines[2 * i + 1], c, d]].forEach(([el, p, q]) => {
          el.setAttribute("x1", CX + SC * p.x); el.setAttribute("y1", CY - SC * p.y); el.setAttribute("x2", CX + SC * q.x); el.setAttribute("y2", CY - SC * q.y);
        });
      }
      const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map((c) => ({ c, p: project([c[0], c[1], zf], o.elev, azim) }));
      const far = corners.reduce((m, k) => (k.p.depth > m.p.depth ? k : m));
      const top = project([far.c[0], far.c[1], ZS], o.elev, azim);
      axisLine.setAttribute("x1", CX + SC * far.p.x); axisLine.setAttribute("y1", CY - SC * far.p.y);
      axisLine.setAttribute("x2", CX + SC * top.x); axisLine.setAttribute("y2", CY - SC * top.y);
      const place = (el, p, dx, dy) => { el.setAttribute("x", CX + SC * p.x + dx); el.setAttribute("y", CY - SC * p.y + dy); };
      place(labels.z, top, 0, -10); place(labels.zhi, top, 22, 4); place(labels.zlo, far.p, 22, 4);
      const near = corners.reduce((m, k) => (k.p.depth < m.p.depth ? k : m));
      const ex = project([0, near.c[1] * 1.18, zf], o.elev, azim), ey = project([near.c[0] * 1.18, 0, zf], o.elev, azim);
      place(labels.x, ex, 0, 18); place(labels.y, ey, 0, 18);

      // superficie
      if (f) {
        const qs = surfaceQuads(f, box, N, o.elev, azim, grow);
        quads.forEach((el, i) => {
          const q = qs[i];
          if (!q) { el.style.display = "none"; return; }
          el.style.display = "";
          el.setAttribute("d", "M" + q.pts.map((p) => px(p)).join("L") + "Z");
          el.setAttribute("fill", colorAt(q.h));
        });
      }
      // curve, vettori, punti
      curveEls.forEach((e, i) => {
        const show = seen.has(e.name);
        e.el.style.display = show ? "" : "none";
        if (!show) return;
        const k = prog(e.name, 1400), pts = curvePts[i][1];
        const m = Math.max(2, Math.round(k * pts.length));
        e.el.setAttribute("d", "M" + pts.slice(0, m).map((p) => px(P(p[0], p[1], p[2]))).join("L"));
        e.el.classList.toggle("on", st.hl.includes(e.name));
      });
      vecEls.forEach((e) => {
        const show = seen.has(e.name);
        e.grp.style.display = show ? "" : "none";
        if (!show) return;
        const a = P(e.p[0], e.p[1], e.p[2]), b = P(e.q[0], e.q[1], e.q[2]);
        const r = Diagram.partialEdge([{ x: CX + SC * a.x, y: CY - SC * a.y }, { x: CX + SC * b.x, y: CY - SC * b.y }], prog(e.name, 800));
        e.line.setAttribute("d", r.d);
        e.head.style.display = r.head ? "" : "none";
        if (r.head) e.head.setAttribute("transform", `translate(${r.tip.x.toFixed(1)} ${r.tip.y.toFixed(1)}) rotate(${r.angle.toFixed(1)})`);
        if (e.label) { e.label.setAttribute("x", (r.tip.x + 10).toFixed(1)); e.label.setAttribute("y", (r.tip.y - 10).toFixed(1)); }
        e.grp.classList.toggle("on", st.hl.includes(e.name));
      });
      ptEls.forEach((e) => {
        const show = seen.has(e.name);
        e.grp.style.display = show ? "" : "none";
        if (!show) return;
        const z = e.p.length > 2 ? e.p[2] : f(e.p[0], e.p[1]);
        const p = P(e.p[0], e.p[1], z);
        e.c.setAttribute("cx", CX + SC * p.x); e.c.setAttribute("cy", CY - SC * p.y);
        if (e.t) { e.t.setAttribute("x", CX + SC * p.x + 11); e.t.setAttribute("y", CY - SC * p.y - 11); }
        e.grp.classList.toggle("on", st.hl.includes(e.name));
      });
    };
    return wrap;
  }

  return { create, project, surfaceQuads, colorAt, boxFor };
});
