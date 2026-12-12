/* Controlli del player: slide scalata, orologio guidato dall'audio, barra, tasti, schermo intero, sottotitoli. */
(function () {
  const lesson = JSON.parse(document.getElementById("lesson-data").textContent);
  const $ = (id) => document.getElementById(id);
  const audio = $("audio"), stageEl = $("stage"), subsEl = $("subs"), slide = $("slide");
  const cache = new Map();
  const sceneIdx = Object.fromEntries(lesson.scenes.map((s, i) => [s.id, i]));
  let subIdx = -2, subKey = "", seeking = false, lastScene = null, idleTimer = null;

  const title = lesson.title || "Lezione";
  document.title = title;
  $("cover-title").textContent = title;
  $("foot-title").textContent = title;

  const fmt = (ms) => { const s = Math.max(0, Math.round(ms / 1000)); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); };
  const now = () => audio.currentTime * 1000;
  function seekTo(ms) {
    audio.currentTime = Math.min(Math.max(ms, 0), lesson.total_ms) / 1000;
    draw(now());
  }

  // la slide 1280x720 si scala per stare nella finestra (o a tutto schermo)
  function fit() {
    const vp = $("viewport");
    const fs = !!document.fullscreenElement;
    const margin = fs ? 0 : 28;
    const s = Math.min((vp.clientWidth - margin) / 1280, (vp.clientHeight - margin) / 720);
    const box = $("slide-box");
    box.style.width = 1280 * s + "px";
    box.style.height = 720 * s + "px";
    slide.style.transform = "scale(" + s + ")";
  }
  window.addEventListener("resize", fit);
  document.addEventListener("fullscreenchange", () => {
    document.body.classList.toggle("is-fs", !!document.fullscreenElement);
    document.body.classList.remove("idle");
    fit();
  });
  function toggleFs() {
    if (document.fullscreenElement) document.exitFullscreen();
    else document.documentElement.requestFullscreen().catch(() => {});
  }
  document.addEventListener("mousemove", () => {
    document.body.classList.remove("idle");
    clearTimeout(idleTimer);
    idleTimer = setTimeout(() => document.body.classList.add("idle"), 2500);
  });

  // slide (= scene) nel menu
  lesson.scenes.forEach((c, i) => {
    const o = document.createElement("option");
    o.value = String(c.start_ms);
    o.textContent = (i + 1) + ". " + (c.title || c.id);
    $("chapters").appendChild(o);
  });
  $("chapters").addEventListener("change", (e) => seekTo(+e.target.value));

  // pannello termini e formule
  const box = $("study");
  (lesson.study || []).forEach((s) => {
    box.appendChild(Render.el("h3", "", s.scene));
    s.items.forEach((it) => {
      const d = Render.el("div", "st-item");
      d.appendChild(Render.el("strong", "", it.title));
      if (it.latex) d.appendChild(Render.el("div", "", Render.math(it.latex, false)));
      if (it.text) d.appendChild(Render.el("div", "", Render.rich(it.text)));
      (it.lines || []).forEach((l) => d.appendChild(Render.el("div", "", Render.rich(l))));
      box.appendChild(d);
    });
  });
  if (!box.children.length) box.appendChild(Render.el("p", "", "Nessun termine o formula in questa lezione."));
  function toggleStudy() {
    box.hidden = !box.hidden;
    $("btn-study").setAttribute("aria-pressed", String(!box.hidden));
  }
  $("btn-study").addEventListener("click", toggleStudy);

  // sottotitoli: blocchi corti (max 12 parole), la parola corrente resta evidenziata fino alla successiva
  const chunkCache = new Map();
  function drawSubs(t) {
    const i = Engine.sentenceAt(lesson, t);
    const s = lesson.sentences[i];
    if (!s) { if (subIdx !== -1) { subIdx = -1; subKey = ""; subsEl.textContent = ""; } return; }
    if (!chunkCache.has(i)) chunkCache.set(i, Engine.subtitleChunks(s.words, 12));
    const chunks = chunkCache.get(i);
    const wi = Engine.activeWord(s.words, t);
    let ci = chunks.findIndex(([a, b]) => wi >= a && wi < b);
    if (ci < 0) ci = wi < 0 ? 0 : chunks.length - 1;
    const key = i + ":" + ci;
    if (key !== subKey) {
      subKey = key; subIdx = i;
      subsEl.textContent = "";
      const inner = Render.el("span", "subs-in");
      const [a, b] = chunks[ci];
      s.words.slice(a, b).forEach((w, k) => { const sp = Render.el("span", "w", w.w + " "); sp.dataset.i = String(a + k); inner.appendChild(sp); });
      subsEl.appendChild(inner);
    }
    const inner = subsEl.firstChild;
    if (!inner) return;
    for (const sp of inner.children) {
      const k = +sp.dataset.i;
      setCls(sp, "done", k < wi);
      setCls(sp, "now", k === wi);
    }
  }
  function setCls(n, c, on) { if (n.classList.contains(c) !== on) n.classList.toggle(c, on); }
  $("btn-subs").addEventListener("click", () => {
    const off = document.body.classList.toggle("subs-off");
    $("btn-subs").setAttribute("aria-pressed", String(!off));
  });

  function drawPredict(state) {
    const p = state.predict, el = $("predict");
    el.hidden = !p;
    if (!p) return;
    const q = $("predict-q");
    if (q.dataset.q !== p.question) { q.dataset.q = p.question; q.textContent = ""; q.appendChild(Render.rich(p.question)); }
    const a = $("predict-a");
    a.hidden = p.answer === null;
    if (p.answer !== null && a.dataset.a !== p.answer) { a.dataset.a = p.answer; a.textContent = ""; a.appendChild(Render.rich(p.answer)); }
    $("predict-go").hidden = p.answer !== null || p.answerT === null;
    $("predict-go").onclick = () => seekTo(p.answerT);
  }

  function draw(t) {
    const state = Engine.stateAt(lesson, t);
    if (state.scene !== lastScene) {
      lastScene = state.scene;
      const sc = lesson.scenes[sceneIdx[state.scene]] || { title: "" };
      $("slide-title").textContent = sc.title || "";
      $("foot-num").textContent = (sceneIdx[state.scene] + 1) + " / " + lesson.scenes.length;
      slide.classList.remove("slide-enter");
      void slide.offsetWidth;
      slide.classList.add("slide-enter");
    }
    $("cover").classList.toggle("gone", t > 300);
    Render.stage(stageEl, lesson, state, t, cache);
    drawSubs(t);
    drawPredict(state);
    drawTimeline(t);
    $("time").textContent = fmt(t) + " / " + fmt(lesson.total_ms);
    const ci = lesson.scenes.reduce((acc, c, i) => (c.start_ms <= t ? i : acc), 0);
    if ($("chapters").selectedIndex !== ci) $("chapters").selectedIndex = ci;
    $("btn-play").innerHTML = audio.paused ? "&#9654;" : "&#10074;&#10074;";
  }

  // argomenti (slide) e sottopunti (prima volta che un oggetto viene presentato)
  const plain = (s) => String(s || "").replace(/\$/g, "");
  const KIND = { formula: "Formula", plot: "Grafico", surf: "Grafico 3D", diagram: "Schema", compare: "Confronto", figura: "Figura", proof: "Dimostrazione", punti: "Punti chiave", def: "Definizione" };
  function labelOf(name) {
    const o = lesson.objects[name] || {};
    if (o.label) return plain(o.label);
    if (o.kind === "def") return "Definizione: " + plain(o.term);
    if (o.title && (o.kind === "proof" || o.kind === "punti")) return KIND[o.kind] + ": " + plain(o.title);
    return KIND[o.kind] || name;
  }
  const marks = [];
  (function buildTimeline() {
    const host = $("tl-marks"), total = lesson.total_ms || 1;
    const add = (t, cls, label, parent) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "tl-dot " + cls;
      b.style.left = (t / total) * 100 + "%";
      b.setAttribute("aria-label", label);
      b.addEventListener("click", (e) => { e.stopPropagation(); seekTo(t); });
      b.addEventListener("pointerenter", () => showTip(b, label, parent));
      b.addEventListener("focus", () => showTip(b, label, parent));
      b.addEventListener("pointerleave", hideTip);
      b.addEventListener("blur", hideTip);
      host.appendChild(b);
      marks.push({ t, el: b });
    };
    const seen = new Set();
    lesson.events.forEach((ev) => {
      if (ev.op === "predict") add(ev.t_ms, "sub pred", "Prova a prevedere", lesson.scenes[sceneIdx[ev.scene]]);
      else if (ev.op === "ref" && ev.target && !seen.has(ev.target) && lesson.objects[ev.target]) {
        seen.add(ev.target);
        add(ev.t_ms, "sub", labelOf(ev.target), lesson.scenes[sceneIdx[lesson.objects[ev.target].scene]]);
      }
    });
    lesson.scenes.forEach((c, i) => add(c.start_ms, "topic", (i + 1) + ". " + (c.title || c.id), null));
  })();
  function showTip(el, label, scene) {
    const tip = $("tl-tip");
    tip.textContent = label;
    if (scene && scene.title) { const s = document.createElement("small"); s.textContent = scene.title; tip.appendChild(s); }
    tip.hidden = false;
    const w = tip.offsetWidth, x = el.offsetLeft + 8, max = tl.clientWidth - w / 2;
    tip.style.left = Math.min(Math.max(x, w / 2), max) + "px";
  }
  function hideTip() { $("tl-tip").hidden = true; }
  function drawTimeline(t) {
    $("tl-fill").style.width = Math.min(t / (lesson.total_ms || 1), 1) * 100 + "%";
    for (const m of marks) m.el.classList.toggle("done", m.t <= t);
  }

  function toggle() { if (audio.paused) audio.play(); else audio.pause(); }
  function nextSentence() {
    const s = lesson.sentences[Engine.sentenceAt(lesson, now()) + 1];
    if (s) seekTo(s.start_ms);
  }
  const repeat = () => seekTo(Engine.repeatTarget(lesson, now()));

  $("btn-play").addEventListener("click", toggle);
  $("btn-repeat").addEventListener("click", repeat);
  $("btn-prev").addEventListener("click", repeat);
  $("btn-next").addEventListener("click", nextSentence);
  $("btn-fs").addEventListener("click", toggleFs);
  $("speed").addEventListener("change", (e) => { audio.playbackRate = +e.target.value; audio.preservesPitch = true; });
  // trascinamento sulla linea del tempo
  const tl = $("timeline"), track = $("tl-track");
  const msAt = (ev) => { const r = track.getBoundingClientRect(); return Math.min(Math.max((ev.clientX - r.left) / r.width, 0), 1) * lesson.total_ms; };
  tl.addEventListener("pointerdown", (e) => { if (e.target.closest(".tl-dot")) return; seeking = true; tl.setPointerCapture(e.pointerId); seekTo(msAt(e)); });
  tl.addEventListener("pointermove", (e) => { if (seeking) seekTo(msAt(e)); });
  tl.addEventListener("pointerup", () => { seeking = false; });
  audio.addEventListener("ended", () => draw(now()));
  document.addEventListener("keydown", (e) => {
    const tag = e.target.tagName;
    if (tag === "SELECT" || (tag === "INPUT" && e.target.type !== "range")) return;
    const k = e.key.toLowerCase();
    if (e.code === "Space") { e.preventDefault(); toggle(); }
    else if (k === "arrowleft" || k === "r") { e.preventDefault(); repeat(); }
    else if (k === "arrowright") { e.preventDefault(); nextSentence(); }
    else if (k === "s") $("btn-subs").click();
    else if (k === "t") toggleStudy();
    else if (k === "f") toggleFs();
  });

  fit();
  const clock = Engine.makeClock();
  function loop() {
    const playing = !audio.paused && !audio.ended && audio.readyState >= 3;
    draw(clock(now(), playing, performance.now(), audio.playbackRate));
    requestAnimationFrame(loop);
  }
  // ?t=ms mostra lo stato a quel tempo senza animazioni (schermate e controlli); ?audit lo usa audit.js
  const params = new URLSearchParams(location.search);
  const frozen = params.has("audit") || params.has("t");
  if (frozen) document.body.classList.add("still");
  if (params.has("t")) draw(+params.get("t") || 0);
  else if (!frozen) loop();
  window.__player = { lesson, seekTo, draw, audio, fit };
})();
