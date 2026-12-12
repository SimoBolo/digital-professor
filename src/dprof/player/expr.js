/* Valutatore di espressioni per i grafici: niente eval. Stessa grammatica del controllo Python
   (blocks.validate_expr): + - * / ^ ( ), sin cos tan exp ln sqrt abs, pi e, moltiplicazione implicita. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Expr = factory();
})(typeof self !== "undefined" ? self : this, function () {
  const sinc = (x) => (x === 0 ? 1 : Math.sin(Math.PI * x) / (Math.PI * x));
  // nome -> [numero di argomenti, funzione]; stessa lista di blocks.FUNCS (Python)
  const FUNCS = {
    sin: [1, Math.sin], cos: [1, Math.cos], tan: [1, Math.tan], exp: [1, Math.exp], ln: [1, Math.log],
    sqrt: [1, Math.sqrt], abs: [1, Math.abs], asin: [1, Math.asin], acos: [1, Math.acos], atan: [1, Math.atan],
    sinh: [1, Math.sinh], cosh: [1, Math.cosh], tanh: [1, Math.tanh], log10: [1, Math.log10], log2: [1, Math.log2],
    step: [1, (x) => (x >= 0 ? 1 : 0)],
    rect: [1, (x) => (Math.abs(x) < 0.5 ? 1 : Math.abs(x) === 0.5 ? 0.5 : 0)],
    tri: [1, (x) => Math.max(0, 1 - Math.abs(x))],
    sinc: [1, sinc], sgn: [1, Math.sign], floor: [1, Math.floor],
    min: [2, Math.min], max: [2, Math.max], atan2: [2, Math.atan2],
  };
  const CONSTS = { pi: Math.PI, e: Math.E };

  function tokenize(src) {
    const toks = [];
    let i = 0;
    while (i < src.length) {
      const c = src[i];
      if (/\s/.test(c)) { i++; continue; }
      let m;
      if ((m = /^(\d+\.?\d*|\.\d+)/.exec(src.slice(i)))) { toks.push({ t: "num", v: parseFloat(m[1]) }); i += m[1].length; }
      else if ((m = /^[A-Za-z_]\w*/.exec(src.slice(i)))) { toks.push({ t: "id", v: m[0] }); i += m[0].length; }
      else if ("+-*/^(),".includes(c)) { toks.push({ t: "op", v: c }); i++; }
      else throw new Error("carattere non valido: " + c);
    }
    return toks;
  }

  function parse(src, names) {
    names = names || ["x"];
    const toks = tokenize(src);
    let p = 0;
    const peek = () => toks[p];
    const isOp = (v) => peek() && peek().t === "op" && peek().v === v;

    function expr() {
      let l = term();
      while (isOp("+") || isOp("-")) {
        const op = toks[p++].v, a = l, b = term();
        l = op === "+" ? (vars) => a(vars) + b(vars) : (vars) => a(vars) - b(vars);
      }
      return l;
    }
    function term() {
      let l = unary();
      for (;;) {
        const t = peek();
        if (isOp("*") || isOp("/")) {
          const op = toks[p++].v, a = l, b = unary();
          l = op === "*" ? (vars) => a(vars) * b(vars) : (vars) => a(vars) / b(vars);
        } else if (t && (t.t === "num" || t.t === "id" || (t.t === "op" && t.v === "("))) {
          const a = l, b = unary();
          l = (vars) => a(vars) * b(vars);
        } else return l;
      }
    }
    function unary() {
      if (isOp("-")) { p++; const a = unary(); return (vars) => -a(vars); }
      if (isOp("+")) { p++; return unary(); }
      return power();
    }
    function power() {
      const base = atom();
      if (isOp("^")) { p++; const ex = unary(); return (vars) => Math.pow(base(vars), ex(vars)); }
      return base;
    }
    function atom() {
      const t = toks[p++];
      if (!t) throw new Error("espressione incompleta");
      if (t.t === "num") return () => t.v;
      if (t.t === "op" && t.v === "(") {
        const inner = expr();
        if (!isOp(")")) throw new Error("manca )");
        p++;
        return inner;
      }
      if (t.t === "id") {
        if (Object.prototype.hasOwnProperty.call(FUNCS, t.v)) {
          if (!isOp("(")) throw new Error("la funzione " + t.v + " vuole le parentesi");
          p++;
          const args = [expr()];
          while (isOp(",")) { p++; args.push(expr()); }
          if (!isOp(")")) throw new Error("manca )");
          p++;
          const [arity, f] = FUNCS[t.v];
          if (args.length !== arity) throw new Error(t.v + " vuole " + arity + " argomento/i");
          return arity === 1 ? (vars) => f(args[0](vars)) : (vars) => f(args[0](vars), args[1](vars));
        }
        if (Object.prototype.hasOwnProperty.call(CONSTS, t.v)) { const c = CONSTS[t.v]; return () => c; }
        if (names.includes(t.v)) { const n = t.v; return (vars) => vars[n]; }
        throw new Error("identificatore sconosciuto: " + t.v);
      }
      throw new Error("token inatteso: " + t.v);
    }

    const f = expr();
    if (p < toks.length) throw new Error("token inatteso: " + toks[p].v);
    return f;
  }

  function evaluate(src, vars) { return parse(src, Object.keys(vars || {}).concat("x"))(vars || {}); }
  /** y = f(v) con la variabile chiamata `name` (default x). */
  function compile(src, name) { const n = name || "x", f = parse(src, [n]); return (v) => f({ [n]: v }); }
  /** f(a, b, ...) con piu' variabili nell'ordine di `names`. */
  function compileN(src, names) { const f = parse(src, names); return (...a) => { const v = {}; names.forEach((n, i) => { v[n] = a[i]; }); return f(v); }; }
  return { evaluate, compile, compileN };
});
