/* Controllo automatico del layout (?audit): per ogni slide misura riduzione, sconfinamenti, sovrapposizioni,
   formule non valide e sottotitoli troppo lunghi, e scrive il risultato JSON in <pre id="audit-result">.
   Lo usa `dprof check` con un browser senza interfaccia: nessun giro di screenshot. */
(function () {
  if (!/[?&]audit\b/.test(location.search) || !window.__player) return;
  const P = window.__player, L = P.lesson, st = document.getElementById("stage"), subs = document.getElementById("subs");
  const overlap = (a, b) => {
    const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    return w > 0 && h > 0 ? (w * h) / Math.min(a.width * a.height, b.width * b.height) : 0;
  };
  async function run() {
    if (document.fonts && document.fonts.ready) await document.fonts.ready;
    const problems = [];
    L.scenes.forEach((sc, i) => {
      const end = L.scenes[i + 1] ? L.scenes[i + 1].start_ms : L.total_ms;
      const times = [...new Set(L.events.filter((e) => e.op === "ref" && e.t_ms >= sc.start_ms && e.t_ms < end).map((e) => e.t_ms + 30))];
      const worst = { zoom: 1, over: false, overlap: 0, errors: [], t: 0 };
      times.forEach((t) => {
        P.draw(t);
        Render.fitStage(st);
        const z = parseFloat(st.dataset.zoom) || 1;
        if (z < worst.zoom) { worst.zoom = z; worst.t = t; }
        if (st.dataset.over === "1") worst.over = true;
        const rs = [...st.children].map((c) => c.getBoundingClientRect());
        for (let a = 0; a < rs.length; a++) for (let b = a + 1; b < rs.length; b++) worst.overlap = Math.max(worst.overlap, overlap(rs[a], rs[b]));
        st.querySelectorAll(".katex-error").forEach((e) => { if (!worst.errors.includes(e.title)) worst.errors.push(e.title || e.textContent); });
        st.querySelectorAll(".obj").forEach((o) => { if (/^\[\w+\]$/.test(o.textContent.trim())) worst.errors.push("tipo non disegnabile " + o.textContent.trim()); });
      });
      problems.push({ scene: i + 1, title: sc.title || sc.id, zoom: +worst.zoom.toFixed(2), over: worst.over, overlap: +worst.overlap.toFixed(2), errors: worst.errors, t: worst.t });
    });
    let longSubs = 0;
    L.sentences.forEach((s) => {
      const chunks = Engine.subtitleChunks(s.words, 12);
      chunks.forEach(([a]) => {
        P.draw(s.words[a].s + 5);
        const inner = subs.firstChild;
        if (inner && inner.scrollHeight > subs.clientHeight + 2) longSubs++;
      });
    });
    const pre = document.createElement("pre");
    pre.id = "audit-result";
    pre.textContent = JSON.stringify({ scenes: problems, longSubs });
    document.body.appendChild(pre);
    console.log("DPAUDIT " + pre.textContent);          // letto da `dprof check` dal log del browser
  }
  run();
})();
