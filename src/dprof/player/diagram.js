/* Schemi a nodi e frecce: impaginazione automatica sinistra->destra e disegno SVG.
   Le frecce si disegnano come linea + punta separata che segue la punta della linea. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Diagram = factory();
})(typeof self !== "undefined" ? self : this, function () {
  const NODE_W = 150, NODE_H = 48, GAP_X = 80, GAP_Y = 30, PAD = 16;
  const HEAD_LEN = 13, HEAD_HALF = 6.5, SAMPLES = 36;

  function layoutDiagram(nodes, edges, shapes) {
    shapes = shapes || {};
    const layer = {};
    nodes.forEach((n) => (layer[n] = 0));
    for (let pass = 0; pass < nodes.length; pass++) {
      let changed = false;
      for (const [a, b] of edges) {
        if (layer[a] + 1 > layer[b] && layer[a] + 1 <= nodes.length - 1) { layer[b] = layer[a] + 1; changed = true; }
      }
      if (!changed) break;
    }
    const cols = {};
    nodes.forEach((n) => (cols[layer[n]] = cols[layer[n]] || []).push(n));
    const maxRows = Math.max(...Object.values(cols).map((c) => c.length));
    const pos = {};
    Object.keys(cols).forEach((k) => {
      const col = cols[k];
      const offset = ((maxRows - col.length) * (NODE_H + GAP_Y)) / 2;
      col.forEach((n, i) => {
        const w = shapes[n] === "circle" ? NODE_H : NODE_W;
        pos[n] = { x: PAD + k * (NODE_W + GAP_X) + (NODE_W - w) / 2, y: PAD + offset + i * (NODE_H + GAP_Y), w };
      });
    });
    const nCols = Object.keys(cols).length;
    return {
      pos, nodeW: NODE_W, nodeH: NODE_H,
      width: PAD * 2 + nCols * NODE_W + (nCols - 1) * GAP_X,
      height: PAD * 2 + maxRows * NODE_H + (maxRows - 1) * GAP_Y,
    };
  }

  /** Punti (polilinea) del percorso della freccia da `a` a `b`, dal bordo al bordo. */
  function edgeGeometry(L, a, b) {
    const pa = L.pos[a], pb = L.pos[b];
    if (pb.x > pa.x + pa.w - 1) {
      const x1 = pa.x + pa.w, y1 = pa.y + L.nodeH / 2, x2 = pb.x, y2 = pb.y + L.nodeH / 2, mid = (x1 + x2) / 2;
      const pts = [];
      for (let i = 0; i <= SAMPLES; i++) {
        const u = i / SAMPLES, v = 1 - u;
        pts.push({
          x: v * v * v * x1 + 3 * v * v * u * mid + 3 * v * u * u * mid + u * u * u * x2,
          y: v * v * v * y1 + 3 * v * v * u * y1 + 3 * v * u * u * y2 + u * u * u * y2,
        });
      }
      return pts;
    }
    return [{ x: pa.x + pa.w / 2, y: pa.y + L.nodeH }, { x: pb.x + pb.w / 2, y: pb.y }];
  }

  /** Disegno parziale: `d` e' la linea (si ferma prima della punta), `tip`/`angle` posizionano la punta. */
  function partialEdge(pts, p) {
    if (!(p > 0)) return { d: "", head: false, tip: pts[0], angle: 0 };
    const seg = [];
    let total = 0;
    for (let i = 1; i < pts.length; i++) { const l = Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y); seg.push(l); total += l; }
    const at = (s) => {
      let acc = 0;
      for (let i = 0; i < seg.length; i++) {
        if (s <= acc + seg[i] || i === seg.length - 1) {
          const k = seg[i] ? Math.min(Math.max((s - acc) / seg[i], 0), 1) : 1;
          const a = pts[i], b = pts[i + 1];
          return { x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k, i, k };
        }
        acc += seg[i];
      }
    };
    const s = Math.min(p, 1) * total;
    const tipAt = at(s);
    const dir = pts[tipAt.i + 1];
    const from = pts[tipAt.i];
    const angle = Math.atan2(dir.y - from.y, dir.x - from.x) * 180 / Math.PI;
    const lineEnd = Math.max(0, s - HEAD_LEN * 0.8);
    let d = "";
    if (lineEnd > 0) {
      const end = at(lineEnd);
      d = "M" + pts[0].x.toFixed(1) + " " + pts[0].y.toFixed(1);
      for (let i = 1; i <= end.i; i++) d += "L" + pts[i].x.toFixed(1) + " " + pts[i].y.toFixed(1);
      d += "L" + end.x.toFixed(1) + " " + end.y.toFixed(1);
    }
    return { d, head: true, tip: { x: tipAt.x, y: tipAt.y }, angle: Math.abs(angle) < 1e-9 ? 0 : angle };
  }

  const NS = "http://www.w3.org/2000/svg";
  const s = (tag, attrs, parent) => {
    const e = document.createElementNS(NS, tag);
    Object.entries(attrs || {}).forEach(([k, v]) => e.setAttribute(k, v));
    if (parent) parent.appendChild(e);
    return e;
  };
  const easeOut = (k) => 1 - Math.pow(1 - k, 3);

  function setLabel(t, label, cx, cy, maxW) {
    const words = label.split(" ");
    let lines = [label];
    if (label.length > 15 && words.length > 1) {
      let best = 1, diff = Infinity;
      for (let i = 1; i < words.length; i++) {
        const d = Math.abs(words.slice(0, i).join(" ").length - words.slice(i).join(" ").length);
        if (d < diff) { diff = d; best = i; }
      }
      lines = [words.slice(0, best).join(" "), words.slice(best).join(" ")];
    }
    const longest = Math.max(...lines.map((l) => l.length), 1);
    const size = Math.max(11, Math.min(lines.length > 1 ? 15 : 17, maxW / (longest * 0.55)));
    t.style.fontSize = size + "px";
    const lh = size * 1.15, y0 = cy + size * 0.35 - ((lines.length - 1) * lh) / 2;
    lines.forEach((ln, i) => {
      const ts = s("tspan", { x: cx, y: y0 + i * lh }, t);
      ts.textContent = ln;
    });
  }

  function create(o) {
    const shapes = o.shapes || {}, labels = o.labels || {};
    const L = layoutDiagram(o.nodes, o.edges, shapes);
    const wrap = document.createElement("div");
    wrap.className = "obj obj-diagram";
    const svg = s("svg", { class: "diagram", viewBox: `0 0 ${L.width} ${L.height}`, role: "img" }, wrap);
    const edgeEls = o.edges.map(([a, b]) => {
      const g = s("g", { class: "edge-g" }, svg);
      const path = s("path", { class: "edge" }, g);
      const head = s("path", { class: "arrow-head", d: `M0 0 L${-HEAD_LEN} ${-HEAD_HALF} L${-HEAD_LEN} ${HEAD_HALF} z` }, g);
      head.style.display = "none";
      return { a, b, path, head, pts: edgeGeometry(L, a, b), last: -1 };
    });
    const nodeEls = {};
    o.nodes.forEach((n) => {
      const g = s("g", { class: "node" }, svg);
      const p = L.pos[n], cx = p.x + p.w / 2, cy = p.y + L.nodeH / 2;
      if (shapes[n] === "circle") s("circle", { cx, cy, r: L.nodeH / 2 }, g);
      else s("rect", { x: p.x, y: p.y, width: p.w, height: L.nodeH, rx: 10 }, g);
      const t = s("text", { "text-anchor": "middle" }, g);
      setLabel(t, labels[n] || n, cx, cy, p.w - 14);
      nodeEls[n] = g;
    });
    wrap._update = (st, t) => {
      Object.entries(nodeEls).forEach(([n, g]) => {
        g.classList.toggle("on", st.hl.includes(n));
        g.classList.toggle("seen", st.seen.includes(n));
      });
      edgeEls.forEach((e) => {
        const a = (st.anims || []).filter((x) => x.sub === e.a && x.to === e.b).pop();
        const p = a ? easeOut(Math.min(Math.max((t - a.t0) / 900, 0), 1)) : 0;
        if (p === e.last) return;
        e.last = p;
        const r = partialEdge(e.pts, p);
        e.path.setAttribute("d", r.d);
        e.path.classList.toggle("drawn", p > 0);
        e.head.style.display = r.head ? "" : "none";
        if (r.head) e.head.setAttribute("transform", `translate(${r.tip.x.toFixed(1)} ${r.tip.y.toFixed(1)}) rotate(${r.angle.toFixed(1)})`);
      });
    };
    return wrap;
  }

  return { layoutDiagram, edgeGeometry, partialEdge, create };
});
