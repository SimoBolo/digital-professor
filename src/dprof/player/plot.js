/* Grafici: funzioni y=f(x|t), curve parametriche e polari, campi vettoriali, vettori/segmenti/cerchi/punti,
   secanti, tangenti, aree. Assi automatici, proporzioni libere o uguali, animazioni di comparsa. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./expr.js"), require("./diagram.js"));
  else root.Plot = factory(root.Expr, root.Diagram);
})(typeof self !== "undefined" ? self : this, function (Expr, Diagram) {
  const SAMPLES = 400;

  function niceTicks(min, max, n) {
    n = n || 5;
    const raw = (max - min) / n;
    const mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const norm = raw / mag;
    const step = (norm < 1.5 ? 1 : norm < 3 ? 2 : norm < 7 ? 5 : 10) * mag;
    const out = [];
    for (let v = Math.ceil(min / step - 1e-9) * step; v <= max + 1e-9; v += step) out.push(Math.round(v / step) * step + 0);
    return out;
  }

  function lineSlope(f, a, b) {
    if (Math.abs(b.x - a.x) > 1e-6) return (b.y - a.y) / (b.x - a.x);
    const h = 1e-5;
    return (f(a.x + h) - f(a.x - h)) / (2 * h);
  }

  function pointY(o, f, name) {
    const p = o.points[name];
    return p.y !== undefined ? p.y : f(p.x);
  }

  /** Estremi robusti: il 2% piu' estremo e' scartato (asintoti). */
  function robustRange(ys) {
    ys = ys.filter(Number.isFinite).sort((a, b) => a - b);
    if (!ys.length) return [-1, 1];
    return [ys[Math.floor(ys.length * 0.02)], ys[Math.ceil(ys.length * 0.98) - 1]];
  }

  function viewFor(o, f) {
    const ys = [];
    for (let i = 0; i <= SAMPLES; i++) ys.push(f(o.xmin + ((o.xmax - o.xmin) * i) / SAMPLES));
    let [lo, hi] = robustRange(ys);
    Object.keys(o.points || {}).forEach((n) => {
      const y = pointY(o, f, n);
      if (Number.isFinite(y)) { lo = Math.min(lo, y); hi = Math.max(hi, y); }
    });
    if (o.areas && Object.keys(o.areas).length) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
    const pad = (hi - lo) * 0.12 || 1;
    return { xmin: o.xmin, xmax: o.xmax, ymin: lo - pad, ymax: hi + pad };
  }

  /** Campioni delle curve: array di curve, ognuna array di {x,y} (null = interruzione). */
  function samplesFor(o, n) {
    n = n || SAMPLES;
    const v = o.var || "x", mode = o.mode || "fn";
    const at = (i) => o.xmin + ((o.xmax - o.xmin) * i) / n;
    const run = (fn) => Array.from({ length: n + 1 }, (_, i) => { const p = fn(at(i)); return p && Number.isFinite(p.x) && Number.isFinite(p.y) ? p : null; });
    if (mode === "fn") {
      const all = [{ name: "", expr: o.expr }, ...Object.entries(o.curves || {}).map(([name, expr]) => ({ name, expr }))];
      return all.map((c) => { const f = Expr.compile(c.expr, v); return run((x) => ({ x, y: f(x) })); });
    }
    if (mode === "param") { const fx = Expr.compile(o.fx, v), fy = Expr.compile(o.fy, v); return [run((t) => ({ x: fx(t), y: fy(t) }))]; }
    if (mode === "polar") { const r = Expr.compile(o.expr, v); return [run((t) => ({ x: r(t) * Math.cos(t), y: r(t) * Math.sin(t) }))]; }
    return [];
  }

  /** Finestra dati: tiene conto di curve, punti, vettori, segmenti, cerchi; `extra` = punti [{x,y}] gia' calcolati. */
  function computeView(o, samples, aspect, extra) {
    const mode = o.mode || "fn";
    const xs = [], ys = [];
    const add = (x, y) => { if (Number.isFinite(x)) xs.push(x); if (Number.isFinite(y)) ys.push(y); };
    const curveYs = [];
    (samples || []).forEach((c) => c.forEach((p) => { if (p) { xs.push(p.x); curveYs.push(p.y); } }));
    if (mode === "fn") { const [a, b] = robustRange(curveYs); add(0, a); add(0, b); }
    else curveYs.forEach((y) => ys.push(y));
    Object.values(o.points || {}).forEach((p) => { if (p.y !== undefined) add(p.x, p.y); else add(p.x, NaN); });
    Object.values(o.vectors || {}).concat(Object.values(o.segs || {})).forEach(([p, q]) => { add(p[0], p[1]); add(q[0], q[1]); });
    Object.values(o.circles || {}).forEach(([cx, cy, r]) => { add(cx - r, cy - r); add(cx + r, cy + r); });
    (extra || []).forEach((p) => add(p.x, p.y));
    if (o.areas && Object.keys(o.areas).length) add(NaN, 0);
    let x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    const pad = (a, b) => (b - a) * 0.12 || 1;
    if (mode === "fn") { x0 = o.xmin; x1 = o.xmax; }
    else if (mode === "field" || mode === "none") { x0 = Math.min(x0, o.xmin); x1 = Math.max(x1, o.xmax); }
    if (!Number.isFinite(x0)) { x0 = -1; x1 = 1; }
    if (!Number.isFinite(y0)) { y0 = -1; y1 = 1; }
    const px = pad(x0, x1), py = pad(y0, y1);
    let v = { xmin: mode === "fn" || mode === "field" || mode === "none" ? x0 : x0 - px, xmax: mode === "fn" || mode === "field" || mode === "none" ? x1 : x1 + px, ymin: y0 - py, ymax: y1 + py };
    if (o.ymin !== undefined) { v.ymin = o.ymin; v.ymax = o.ymax; }
    if (o.equal && aspect) {
      const cx = (v.xmin + v.xmax) / 2, cy = (v.ymin + v.ymax) / 2;
      let w = v.xmax - v.xmin, h = v.ymax - v.ymin;
      if (w / h < aspect) w = h * aspect; else h = w / aspect;
      v = { xmin: cx - w / 2, xmax: cx + w / 2, ymin: cy - h / 2, ymax: cy + h / 2 };
    }
    return v;
  }

  /** Griglia di frecce di un campo: direzione unitaria (dati) e intensita' normalizzata 0..1. */
  function fieldArrows(fx, fy, view, nx, ny) {
    const raw = [];
    let max = 0;
    for (let j = 0; j < ny; j++) {
      for (let i = 0; i < nx; i++) {
        const x = view.xmin + ((i + 0.5) * (view.xmax - view.xmin)) / nx;
        const y = view.ymin + ((j + 0.5) * (view.ymax - view.ymin)) / ny;
        const a = fx(x, y), b = fy(x, y), m = Math.hypot(a, b);
        if (Number.isFinite(m)) { raw.push({ x, y, a, b, m }); max = Math.max(max, m); }
      }
    }
    return raw.filter((r) => r.m > max * 1e-9).map((r) => ({ x: r.x, y: r.y, dx: r.a / r.m, dy: r.b / r.m, mag: r.m / max }));
  }

  const NS = "http://www.w3.org/2000/svg";
  function s(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    Object.entries(attrs || {}).forEach(([k, v]) => e.setAttribute(k, v));
    if (parent) parent.appendChild(e);
    return e;
  }
  const clamp01 = (v) => Math.min(Math.max(v, 0), 1);
  const ease = (k) => k * k * (3 - 2 * k);
  const easeOut = (k) => 1 - Math.pow(1 - k, 3);
  const fmtTick = (v) => String(Math.round(v * 1000) / 1000).replace("-", "−");
  const HEAD = "M0 0 L-13 -6.5 L-13 6.5 z";

  function create(o) {
    const mode = o.mode || "fn", vname = o.var || "x";
    const W = 760, H = 440, M = { l: o.yl ? 66 : 52, r: 20, t: 16, b: o.xl ? 58 : 40 };
    const pw = W - M.l - M.r, ph = H - M.t - M.b;
    const f = mode === "fn" ? Expr.compile(o.expr, vname) : () => NaN;
    const samples = samplesFor(o, SAMPLES);
    const extra = mode === "fn" ? Object.entries(o.points).filter(([, p]) => p.y === undefined).map(([, p]) => ({ x: p.x, y: f(p.x) })) : [];
    const v = computeView(o, samples, pw / ph, extra);
    const sx = (x) => M.l + ((x - v.xmin) / (v.xmax - v.xmin)) * pw;
    const sy = (y) => H - M.b - ((y - v.ymin) / (v.ymax - v.ymin)) * ph;
    const wrap = document.createElement("div");
    wrap.className = "obj obj-plot";
    const svg = s("svg", { class: "plot", viewBox: `0 0 ${W} ${H}`, role: "img" }, wrap);
    const clipId = "clip-" + o.name;
    s("rect", { x: M.l, y: M.t, width: pw, height: ph }, s("clipPath", { id: clipId }, s("defs", {}, svg)));

    niceTicks(v.xmin, v.xmax).forEach((t) => {
      s("line", { x1: sx(t), x2: sx(t), y1: M.t, y2: H - M.b, class: "grid" }, svg);
      s("text", { x: sx(t), y: H - M.b + 22, class: "tick", "text-anchor": "middle" }, svg).textContent = fmtTick(t);
    });
    niceTicks(v.ymin, v.ymax).forEach((t) => {
      s("line", { x1: M.l, x2: W - M.r, y1: sy(t), y2: sy(t), class: "grid" }, svg);
      s("text", { x: M.l - 8, y: sy(t) + 5, class: "tick", "text-anchor": "end" }, svg).textContent = fmtTick(t);
    });
    if (v.ymin <= 0 && v.ymax >= 0) s("line", { x1: M.l, x2: W - M.r, y1: sy(0), y2: sy(0), class: "axis" }, svg);
    if (v.xmin <= 0 && v.xmax >= 0) s("line", { x1: sx(0), x2: sx(0), y1: M.t, y2: H - M.b, class: "axis" }, svg);
    if (o.xl) s("text", { x: M.l + pw / 2, y: H - 8, class: "axlabel", "text-anchor": "middle" }, svg).textContent = o.xl;
    if (o.yl) s("text", { class: "axlabel", "text-anchor": "middle", transform: `translate(16 ${M.t + ph / 2}) rotate(-90)` }, svg).textContent = o.yl;

    const g = s("g", { "clip-path": `url(#${clipId})` }, svg);
    const span = v.ymax - v.ymin;
    const pathD = (pts, from, to) => {
      let d = "", pen = false;
      pts.forEach((p) => {
        if (!p || (from !== undefined && (p.x < from || p.x > to)) || Math.abs(p.y - (v.ymin + v.ymax) / 2) > span * 4) { pen = false; return; }
        d += (pen ? "L" : "M") + sx(p.x).toFixed(1) + " " + sy(p.y).toFixed(1);
        pen = true;
      });
      return d;
    };
    const drawOn = (el, k) => {                       // linea che si disegna da sola (pathLength normalizzata)
      el.setAttribute("pathLength", "1");
      el.style.strokeDasharray = k < 1 ? "1 1" : "none";
      el.style.strokeDashoffset = k < 1 ? String(1 - k) : "0";
    };

    // campo vettoriale: una griglia di frecce, lunghezza legata all'intensita'
    let fieldD = "", fieldHeads = null, field = null;
    if (mode === "field") {
      const ffx = Expr.compileN(o.fx, ["x", "y"]), ffy = Expr.compileN(o.fy, ["x", "y"]);
      const nx = 15, ny = Math.max(5, Math.round((nx * ph) / pw));
      const cell = Math.min(pw / nx, ph / ny);
      field = fieldArrows(ffx, ffy, v, nx, ny).map((a) => {
        const len = cell * (0.35 + 0.55 * Math.sqrt(a.mag));
        const x0 = sx(a.x), y0 = sy(a.y), ux = a.dx, uy = -a.dy;                   // asse y dello schermo e' invertito
        return { x0: x0 - (ux * len) / 2, y0: y0 - (uy * len) / 2, x1: x0 + (ux * len) / 2, y1: y0 + (uy * len) / 2, ang: (Math.atan2(uy, ux) * 180) / Math.PI };
      });
      fieldD = field.map((a) => `M${a.x0.toFixed(1)} ${a.y0.toFixed(1)}L${a.x1.toFixed(1)} ${a.y1.toFixed(1)}`).join("");
      fieldHeads = s("g", { class: "field-heads" }, g);
      field.forEach((a) => s("path", { d: HEAD, class: "field-head", transform: `translate(${a.x1.toFixed(1)} ${a.y1.toFixed(1)}) rotate(${a.ang.toFixed(1)}) scale(.55)` }, fieldHeads));
    }
    const fieldEl = mode === "field" ? s("path", { class: "field", d: fieldD }, g) : null;

    const areaEls = Object.entries(o.areas).map(([name, [a, b]]) => {
      const d = pathD(samples[0], a, b);
      const el = s("path", { class: "area", d: `M${sx(a)} ${sy(0)}` + d.replace(/^M/, "L") + `L${sx(b)} ${sy(0)}Z` }, g);
      return { name, el };
    });
    const hEls = Object.entries(o.hlines).map(([name, y]) => ({ name, el: s("line", { class: "asym", x1: M.l, x2: W - M.r, y1: sy(y), y2: sy(y) }, g) }));
    const vEls = Object.entries(o.vlines).map(([name, x]) => ({ name, el: s("line", { class: "asym", x1: sx(x), x2: sx(x), y1: M.t, y2: H - M.b }, g) }));
    const mainEl = mode === "none" || mode === "field" ? null : s("path", { class: "curve", d: pathD(samples[0]) }, g);
    const curveEls = Object.keys(o.curves || {}).map((name, i) => ({ name, el: s("path", { class: "curve curve2 c" + (i % 4), d: pathD(samples[i + 1]) }, g) }));
    const circleEls = Object.entries(o.circles || {}).map(([name, [cx, cy, r]]) => {
      const pts = Array.from({ length: 121 }, (_, i) => ({ x: cx + r * Math.cos((i * Math.PI) / 60), y: cy + r * Math.sin((i * Math.PI) / 60) }));
      return { name, el: s("path", { class: "circ", d: pathD(pts) }, g) };
    });
    const segEls = Object.entries(o.segs || {}).map(([name, ends]) => ({ name, ends, el: s("line", { class: "seg" }, g) }));
    const lineEls = Object.entries(o.lines).map(([name, ends]) => ({ name, ends, el: s("line", { class: "secant" }, g) }));
    const tanEls = Object.entries(o.tangents).map(([name, pt]) => ({ name, pt, el: s("line", { class: "tangent" }, g) }));
    const vecEls = Object.entries(o.vectors).map(([name, [p, q]]) => {
      const grp = s("g", { class: "vec-g" }, g);
      const pts = [{ x: sx(p[0]), y: sy(p[1]) }, { x: sx(q[0]), y: sy(q[1]) }];
      return { name, pts, grp, line: s("path", { class: "vec" }, grp), head: s("path", { class: "vec-head", d: HEAD }, grp),
               label: name[0] === "_" ? null : Object.assign(s("text", { class: "ptlabel vlabel" }, grp), { textContent: name }), last: -1 };
    });
    const ptEls = Object.keys(o.points).map((name) => {
      const grp = s("g", { class: "pt" }, svg);
      const c = s("circle", { r: 7 }, grp);
      const t = name[0] === "_" ? null : s("text", { class: "ptlabel" }, grp);
      if (t) t.textContent = name;
      return { name, grp, c, t };
    });

    const seenAt = (st, name) => (st.seenAt && st.seenAt[name] !== undefined ? st.seenAt[name] : -1e9);
    wrap._update = (st, t) => {
      const seen = new Set(st.seen);
      const anims = st.anims || [];
      const p0 = ease(clamp01((t - (st.firstRef !== undefined ? st.firstRef : 0)) / 1500));
      if (mainEl) drawOn(mainEl, p0);
      if (fieldEl) { fieldEl.style.opacity = p0; fieldHeads.style.opacity = p0; }
      const pos = (name) => {
        const p = o.points[name];
        let x = p.x, y = p.y !== undefined ? p.y : f(p.x);
        const a = anims.filter((q) => q.sub === name && o.points[q.to]).pop();
        if (a) {
          const k = ease(clamp01((t - a.t0) / 2200)), tp = o.points[a.to], ty = tp.y !== undefined ? tp.y : f(tp.x);
          x = p.x + (tp.x - p.x) * k;
          y = p.y === undefined && tp.y === undefined ? f(x) : y + (ty - y) * k;
        }
        return { x, y };
      };
      const needed = new Set(ptEls.map((p) => p.name).filter((n) => seen.has(n)));
      lineEls.forEach((l) => { if (seen.has(l.name)) l.ends.forEach((n) => needed.add(n)); });
      tanEls.forEach((l) => { if (seen.has(l.name)) needed.add(l.pt); });
      anims.forEach((a) => { needed.add(a.sub); needed.add(a.to); });
      const on = (n) => st.hl.includes(n);
      ptEls.forEach((p) => {
        p.grp.style.display = needed.has(p.name) ? "" : "none";
        if (!needed.has(p.name)) return;
        const q = pos(p.name);
        p.c.setAttribute("cx", sx(q.x)); p.c.setAttribute("cy", sy(q.y));
        if (p.t) { p.t.setAttribute("x", sx(q.x) + 11); p.t.setAttribute("y", sy(q.y) - 11); }
        p.grp.classList.toggle("on", on(p.name));
      });
      const place = (el, x1, y1, x2, y2) => { el.setAttribute("x1", sx(x1)); el.setAttribute("y1", sy(y1)); el.setAttribute("x2", sx(x2)); el.setAttribute("y2", sy(y2)); };
      lineEls.forEach((l) => {
        const show = seen.has(l.name);
        l.el.style.display = show ? "" : "none";
        if (!show) return;
        const a = pos(l.ends[0]), b = pos(l.ends[1]);
        const m = lineSlope(f, a, b);
        place(l.el, v.xmin, a.y + m * (v.xmin - a.x), v.xmax, a.y + m * (v.xmax - a.x));
        l.el.classList.toggle("on", on(l.name));
      });
      tanEls.forEach((l) => {
        const show = seen.has(l.name);
        l.el.style.display = show ? "" : "none";
        if (!show) return;
        const a = pos(l.pt), m = lineSlope(f, a, a), d = (v.xmax - v.xmin) * 0.3;
        place(l.el, a.x - d, a.y - m * d, a.x + d, a.y + m * d);
        l.el.classList.toggle("on", on(l.name));
      });
      [...areaEls, ...hEls, ...vEls].forEach((e) => {
        const show = seen.has(e.name);
        e.el.style.display = show ? "" : "none";
        e.el.style.opacity = show ? easeOut(clamp01((t - seenAt(st, e.name)) / 700)) : 0;
        e.el.classList.toggle("on", on(e.name));
      });
      [...curveEls, ...circleEls].forEach((e) => {
        const show = seen.has(e.name);
        e.el.style.display = show ? "" : "none";
        if (show) drawOn(e.el, ease(clamp01((t - seenAt(st, e.name)) / 1100)));
        e.el.classList.toggle("on", on(e.name));
      });
      segEls.forEach((e) => {
        const show = seen.has(e.name);
        e.el.style.display = show ? "" : "none";
        if (!show) return;
        const k = easeOut(clamp01((t - seenAt(st, e.name)) / 800)), [a, b] = e.ends;
        place(e.el, a[0], a[1], a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k);
        e.el.classList.toggle("on", on(e.name));
      });
      vecEls.forEach((e) => {
        const show = seen.has(e.name);
        e.grp.style.display = show ? "" : "none";
        if (!show) return;
        const k = easeOut(clamp01((t - seenAt(st, e.name)) / 800));
        if (k !== e.last) {
          e.last = k;
          const r = Diagram.partialEdge(e.pts, k);
          e.line.setAttribute("d", r.d);
          e.head.style.display = r.head ? "" : "none";
          if (r.head) e.head.setAttribute("transform", `translate(${r.tip.x.toFixed(1)} ${r.tip.y.toFixed(1)}) rotate(${r.angle.toFixed(1)})`);
          if (e.label) { e.label.setAttribute("x", (r.tip.x + 10).toFixed(1)); e.label.setAttribute("y", (r.tip.y - 10).toFixed(1)); }
        }
        e.grp.classList.toggle("on", on(e.name));
      });
    };
    return wrap;
  }

  return { create, niceTicks, lineSlope, viewFor, computeView, samplesFor, fieldArrows };
});
