/* Figure SVG libere (ultima risorsa): ripulite da script e gestori di eventi, id evidenziabili. */
(function (root) {
  function sanitize(svg) {
    svg.querySelectorAll("script, foreignObject, iframe, object, embed").forEach((n) => n.remove());
    svg.querySelectorAll("*").forEach((n) => {
      [...n.attributes].forEach((a) => {
        const v = a.value.trim().toLowerCase();
        if (a.name.toLowerCase().startsWith("on") || ((a.name === "href" || a.name === "xlink:href") && v.startsWith("javascript:"))) {
          n.removeAttribute(a.name);
        }
      });
    });
    return svg;
  }

  function create(o) {
    const wrap = document.createElement("div");
    wrap.className = "obj figura";
    const doc = new DOMParser().parseFromString(o.svg, "image/svg+xml");
    if (doc.querySelector("parsererror")) {
      wrap.textContent = "[figura non valida]";
      return wrap;
    }
    wrap.appendChild(sanitize(document.importNode(doc.documentElement, true)));
    wrap._update = (st) => {
      o.ids.forEach((id) => {
        const el = wrap.querySelector("[id='" + id.replace(/'/g, "") + "']");
        if (!el) return;
        el.classList.toggle("on", st.hl.includes(id));
        el.classList.toggle("seen", st.seen.includes(id));
      });
    };
    return wrap;
  }

  root.Figura = { create, sanitize };
})(typeof self !== "undefined" ? self : this);
