/* Disegno degli oggetti della lezione. Ogni oggetto e' un elemento con una funzione _update(st, t)
   che applica lo stato (passo, parti evidenziate, animazioni) senza ricostruire il DOM. */
(function (root) {
  // colori scuri e saturi, leggibili su fondo bianco; lo stesso simbolo ha sempre lo stesso colore
  const PALETTE = ["#1d4ed8", "#b91c1c", "#15803d", "#b45309", "#7e22ce", "#c2410c", "#0f766e", "#be185d"];

  function colorize(el) {
    el.querySelectorAll(".mathnormal").forEach((n) => {
      const s = n.textContent;
      if (s.length === 1) n.style.color = PALETTE[s.charCodeAt(0) % PALETTE.length];
    });
  }

  function math(latex, display) {
    const span = document.createElement("span");
    try {
      katex.render(latex, span, {
        throwOnError: false, displayMode: !!display, strict: "ignore",
        trust: (c) => c.command === "\\htmlClass",
      });
    } catch (e) {
      span.textContent = latex;
    }
    colorize(span);
    return span;
  }

  function rich(text) {
    const frag = document.createDocumentFragment();
    String(text).split(/(\$[^$]+\$)/).forEach((p) => {
      if (!p) return;
      if (p[0] === "$" && p.length > 2) frag.appendChild(math(p.slice(1, -1), false));
      else frag.appendChild(document.createTextNode(p));
    });
    return frag;
  }

  function el(tag, cls, content) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (typeof content === "string") e.textContent = content;
    else if (content) e.appendChild(content);
    return e;
  }

  function setClass(node, cls, on) {
    if (node.classList.contains(cls) !== !!on) node.classList.toggle(cls, !!on);
  }

  const makers = {
    def(o) {
      const d = el("div", "obj obj-def");
      d.appendChild(el("div", "def-term", rich(o.term)));
      if (o.latex) d.appendChild(el("div", "def-math", math(o.latex, true)));
      if (o.text) d.appendChild(el("div", "def-text", rich(o.text)));
      return d;
    },
    formula(o) {
      const d = el("div", "obj obj-formula");
      d.appendChild(math(o.latex, true));
      const ul = el("ul", "legend");
      const items = {};
      o.parts.forEach((id) => {
        if (!o.legend[id]) return;
        const li = el("li");
        li.hidden = true;
        li.appendChild(el("span", "k", id));
        li.appendChild(document.createTextNode(o.legend[id]));
        ul.appendChild(li);
        items[id] = li;
      });
      d.appendChild(ul);
      d._update = (st) => {
        o.parts.forEach((id) => {
          const on = st.hl.includes(id);
          d.querySelectorAll(".part-" + id).forEach((n) => setClass(n, "hl", on));
          if (items[id]) { items[id].hidden = !st.seen.includes(id); setClass(items[id], "active", on); }
        });
      };
      return d;
    },
    proof(o) {
      const d = el("div", "obj obj-proof" + (o.stack ? " stacked" : ""));
      if (o.title) d.appendChild(el("div", "proof-title", rich(o.title)));
      const rows = o.steps.map((s) => {
        const r = el("div", "proof-row");
        r.appendChild(el("div", "what", math(s.latex, true)));
        r.appendChild(el("div", "why", s.reason ? rich(s.reason) : ""));
        d.appendChild(r);
        return r;
      });
      d._update = (st) => rows.forEach((r, i) => { r.hidden = i >= st.step; setClass(r, "current", i === st.step - 1); });
      return d;
    },
    punti(o) {
      const d = el("div", "obj punti");
      if (o.title) d.appendChild(el("div", "punti-title", rich(o.title)));
      const ul = el("ul");
      const lis = o.items.map((t) => { const li = el("li", "", rich(t)); ul.appendChild(li); return li; });
      d.appendChild(ul);
      d._update = (st) => lis.forEach((li, i) => { li.hidden = i >= st.step; setClass(li, "current", i === st.step - 1); });
      return d;
    },
    compare(o) {
      const d = el("div", "obj obj-compare");
      const head = el("div", "cmp-head");
      head.append(el("div", "", ""), el("div", "", o.left), el("div", "", o.right));
      d.appendChild(head);
      const rows = o.rows.map((r) => {
        const row = el("div", "cmp-row");
        row.append(el("div", "lbl", r.label), el("div", "", rich(r.a)), el("div", "", rich(r.b)));
        d.appendChild(row);
        return row;
      });
      d._update = (st) => rows.forEach((r, i) => { r.hidden = i >= st.step; setClass(r, "current", i === st.step - 1); });
      return d;
    },
  };

  function create(name, o) {
    const external = { plot: root.Plot, surf: root.Surf, diagram: root.Diagram, figura: root.Figura }[o.kind];
    let node;
    if (makers[o.kind]) node = makers[o.kind](o);
    else if (external) node = external.create(o);
    else node = el("div", "obj", "[" + o.kind + "]");
    node.dataset.name = name;
    return node;
  }


  /** Adatta gli oggetti al palco: ognuno si riduce (zoom) se e' piu' largo della sua colonna,
      poi tutto si riduce se l'altezza non basta. Lo spazio dei passi non ancora mostrati e' gia' riservato
      (visibility), quindi la misura vale per l'oggetto completo e non cambia durante la slide. */
  const MIN_ZOOM = 0.5;
  function fitStage(container) {
    const measure = () => {
      const kids = [...container.children];
      kids.forEach((k) => { k.style.zoom = ""; });
      let lo = 1;
      kids.forEach((k) => {
        const w = k.clientWidth, sw = k.scrollWidth;
        if (w > 0 && sw > w + 1) { k.style.zoom = Math.max(MIN_ZOOM, w / sw).toFixed(3); }
      });
      for (let i = 0; i < 3; i++) {
        const h = container.clientHeight, sh = container.scrollHeight;
        if (h <= 0 || sh <= h + 1) break;
        const g = Math.max(MIN_ZOOM, (h / sh) * 0.99);
        kids.forEach((k) => { k.style.zoom = ((parseFloat(k.style.zoom) || 1) * g).toFixed(3); });
      }
      kids.forEach((k) => { lo = Math.min(lo, parseFloat(k.style.zoom) || 1); });
      const over = container.scrollHeight > container.clientHeight + 2 || kids.some((k) => k.scrollWidth > k.clientWidth + 2);
      container.dataset.zoom = lo.toFixed(2);
      container.dataset.over = over ? "1" : "0";
      return lo - (over ? 0.3 : 0);
    };
    const run = () => {
      const n = container.children.length;
      container.dataset.flow = "";
      let best = measure();
      if (n === 2 || n === 3) {                          // prova a impilare gli oggetti: vince la disposizione meno ridotta
        container.dataset.flow = "rows";
        const alt = measure();
        if (alt <= best + 0.02) { container.dataset.flow = ""; measure(); }
      }
    };
    run();
    clearTimeout(container._fitT);
    container._fitT = setTimeout(run, 700);                       // dopo le animazioni di ingresso
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { if (container._sig) run(); });
  }

  /** Aggiorna il palco in base allo stato; `cache` e' una Map nome->elemento. */
  function stage(container, lesson, state, t, cache) {
    const names = state.visible.map((v) => v.name);
    for (const [name, node] of cache) {
      if (!names.includes(name)) { node.remove(); cache.delete(name); }
    }
    state.visible.forEach((v) => {
      if (!cache.has(v.name)) {
        const o = lesson.objects[v.name];
        if (!o) return;
        const node = create(v.name, o);
        cache.set(v.name, node);
        container.appendChild(node);
      }
    });
    container.dataset.n = String(cache.size);
    const sig = names.join("|");
    if (container._sig !== sig) { container._sig = sig; fitStage(container); }
    state.visible.forEach((v) => {
      const node = cache.get(v.name);
      if (!node) return;
      setClass(node, "pulse", t >= v.lastRef && t - v.lastRef < 1200);
      if (node._update) node._update(v, t);
    });
  }

  root.Render = { math, rich, create, stage, el, fitStage };
})(typeof self !== "undefined" ? self : this);
