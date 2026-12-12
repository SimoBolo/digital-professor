/* Motore di stato del player: funzione pura del tempo, nessun DOM.
   Script classico (non modulo) cosi' funziona da file:// ; in Node si usa via require/import. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Engine = factory();
})(typeof self !== "undefined" ? self : this, function () {
  const STEPPED = new Set(["proof", "punti", "compare"]);

  function stepCount(obj) {
    return obj && obj.step_dwell ? obj.step_dwell.length : 1;
  }

  function sentenceAt(lesson, t) {
    let idx = -1;
    for (let i = 0; i < lesson.sentences.length; i++) {
      if (lesson.sentences[i].start_ms <= t) idx = i;
      else break;
    }
    return idx;
  }

  function stateAt(lesson, t) {
    let scene = lesson.scenes.length ? lesson.scenes[0].id : null;
    let visible = [];
    let predict = null;
    const events = lesson.events;
    for (let i = 0; i < events.length; i++) {
      const ev = events[i];
      if (ev.t_ms > t) break;
      if (ev.op === "scene") {
        scene = ev.scene;
        visible = [];
        predict = null;
      } else if (ev.op === "ref") {
        const obj = lesson.objects[ev.target] || {};
        const n = stepCount(obj);
        let v = visible.find((x) => x.name === ev.target);
        const isNew = !v;
        if (isNew) {
          v = { name: ev.target, step: 1, hl: [], seen: [], seenAt: {}, anim: null, anims: [], firstRef: ev.t_ms, lastRef: ev.t_ms };
          visible.push(v);
        }
        v.lastRef = ev.t_ms;
        if (ev.sub != null) {
          if (STEPPED.has(obj.kind) && /^\d+$/.test(ev.sub)) {
            v.step = Math.min(Math.max(+ev.sub, 1), n);
          } else {
            v.hl = [ev.sub];
            if (!v.seen.includes(ev.sub)) { v.seen.push(ev.sub); v.seenAt[ev.sub] = ev.t_ms; }
            if (ev.arg != null) {
              v.anim = { sub: ev.sub, to: ev.arg, t0: ev.t_ms };
              v.anims.push(v.anim);
            }
          }
        } else if (!isNew) {
          if (STEPPED.has(obj.kind)) v.step = Math.min(v.step + 1, n);
          else v.hl = [];
        }
      } else if (ev.op === "hide") {
        visible = visible.filter((x) => x.name !== ev.target);
      } else if (ev.op === "predict") {
        const ans = events.find((e) => e.op === "answer" && e.t_ms >= ev.t_ms);
        predict = { question: ev.arg, answer: null, t0: ev.t_ms, answerT: ans ? ans.t_ms : null };
      } else if (ev.op === "answer" && predict) {
        predict.answer = ev.arg;
      }
    }
    if (predict && predict.answerT !== null) {
      const resumed = lesson.sentences.some((s) => s.start_ms >= predict.answerT && s.start_ms <= t);
      if (resumed) predict = null;
    }
    return { scene, visible, predict };
  }

  function repeatTarget(lesson, t) {
    const i = sentenceAt(lesson, t);
    if (i < 0) return 0;
    const s = lesson.sentences[i];
    if (t - s.start_ms > 1500) return s.start_ms;
    return i > 0 ? lesson.sentences[i - 1].start_ms : 0;
  }

  function chapterStarts(lesson) {
    return lesson.scenes.map((s) => ({ id: s.id, title: s.title, t: s.start_ms }));
  }


  /** Sottotitoli: una frase lunga si spezza in blocchi bilanciati di al massimo `max` parole,
      preferendo un taglio dopo la punteggiatura vicino al punto ideale. Restituisce [inizio, fine) sugli indici. */
  function subtitleChunks(words, max) {
    max = max || 12;
    const n = words.length;
    if (n <= max) return [[0, n]];
    const k = Math.ceil(n / max);
    const cuts = [0];
    for (let i = 1; i < k; i++) {
      const ideal = Math.round((n * i) / k);
      let best = ideal, bestScore = Infinity;
      for (let c = Math.max(cuts[i - 1] + 3, ideal - 3); c <= Math.min(n - 3, ideal + 3); c++) {
        if (c - cuts[i - 1] > max) continue;
        const punct = /[,;:.!?]$/.test(words[c - 1].w) ? 0 : 2;
        const score = Math.abs(c - ideal) + punct;
        if (score < bestScore) { bestScore = score; best = c; }
      }
      cuts.push(best);
    }
    cuts.push(n);
    return cuts.slice(1).map((c, i) => [cuts[i], c]);
  }

  /** Parola evidenziata: l'ultima iniziata (resta accesa negli spazi tra parole: niente sfarfallio). */
  function activeWord(words, t) {
    let idx = -1;
    for (let i = 0; i < words.length; i++) {
      if (words[i].s <= t) idx = i;
      else break;
    }
    return idx;
  }

  /** Orologio liscio: l'audio avanza a scatti, qui si interpola con il tempo reale
      e ci si riallinea solo se lo scarto supera 120 ms (salti, buffering). */
  function makeClock() {
    let a = 0, p = 0, last = null, out = 0;
    return function clock(audioMs, playing, perfMs, rate) {
      if (!playing) { a = out = audioMs; p = perfMs; last = audioMs; return audioMs; }
      const predicted = a + (perfMs - p) * (rate || 1);
      if (audioMs !== last) {
        last = audioMs;
        if (Math.abs(audioMs - predicted) > 120) { a = out = audioMs; p = perfMs; return audioMs; }
        const corr = (audioMs - predicted) * 0.15;
        a = predicted + (corr < 0 ? Math.max(corr, -2) : corr);   // se si e' in anticipo si rallenta piano, mai a ritroso
        p = perfMs;
        return (out = Math.max(a, out));
      }
      return (out = Math.max(predicted, out));
    };
  }

  return { subtitleChunks, activeWord, makeClock, stateAt, sentenceAt, repeatTarget, chapterStarts, STEPPED, stepCount };
});
