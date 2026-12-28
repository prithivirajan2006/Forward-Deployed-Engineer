/**
 * Safe offline fallback evaluator used ONLY when the backend API is unreachable
 * (e.g. if index.html is opened directly from disk via file://).
 * Never uses eval() or new Function().
 */

const CONSTS = {
  pi: Math.PI,
  tau: Math.PI * 2,
  e: Math.E,
  phi: (1 + Math.sqrt(5)) / 2,
};

function cleanNumber(n, precision = 15) {
  if (!Number.isFinite(n)) throw new Error("Result is undefined or infinite.");
  if (Math.abs(n) < 1e-14) return "0";
  const rounded = Number(n.toPrecision(Math.min(precision, 15)));
  const str = String(rounded);
  return str === "-0" ? "0" : str;
}

export function addCommas(plain) {
  if (plain.includes("e") || plain.includes("E")) return plain;
  const neg = plain.startsWith("-");
  const body = neg ? plain.slice(1) : plain;
  const [whole, frac] = body.split(".");
  const w = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${neg ? "-" : ""}${frac !== undefined ? `${w}.${frac}` : w}`;
}

export function normalizeExpr(expr) {
  return String(expr || "")
    .trim()
    .replaceAll("×", "*")
    .replaceAll("÷", "/")
    .replaceAll("−", "-")
    .replaceAll("–", "-")
    .replaceAll("π", "pi")
    .replaceAll("τ", "tau")
    .replaceAll("φ", "phi")
    .replaceAll("√", "sqrt")
    .replaceAll("²", "^2")
    .replaceAll("³", "^3")
    .replaceAll("**", "^")
    .replace(/(?<=\d),(?=\d{3}(?!\d))/g, "");
}

function tokenize(expr) {
  const out = [];
  let i = 0;
  while (i < expr.length) {
    const ch = expr[i];
    if (/\s/.test(ch)) { i++; continue; }
    if (/\d/.test(ch) || (ch === "." && /\d/.test(expr[i + 1] || ""))) {
      const m = expr.slice(i).match(/^(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?/);
      out.push({ t: "NUM", v: m[0] });
      i += m[0].length;
      continue;
    }
    if (/[A-Za-z_]/.test(ch)) {
      const m = expr.slice(i).match(/^[A-Za-z_][A-Za-z0-9_]*/);
      const id = m[0].toLowerCase();
      out.push(id === "mod" ? { t: "OP", v: "mod" } : { t: "ID", v: id });
      i += m[0].length;
      continue;
    }
    if (ch === "(" || ch === ")" || ch === ",") {
      out.push({ t: ch, v: ch });
      i++;
      continue;
    }
    if ("+-*/^%!".includes(ch)) {
      out.push({ t: "OP", v: ch });
      i++;
      continue;
    }
    throw new Error(`Unexpected character '${ch}'.`);
  }
  const withMul = [];
  for (const tok of out) {
    if (withMul.length) {
      const prev = withMul[withMul.length - 1];
      const prevEnd = prev.t === "NUM" || prev.t === ")" || (prev.t === "OP" && (prev.v === "!" || prev.v === "%")) || (prev.t === "ID" && (prev.v in CONSTS || prev.v === "ans"));
      const tokStart = tok.t === "NUM" || tok.t === "(" || tok.t === "ID";
      if (prevEnd && tokStart) withMul.push({ t: "OP", v: "*" });
    }
    withMul.push(tok);
  }
  withMul.push({ t: "EOF", v: "" });
  return withMul;
}

function factorial(x) {
  if (!Number.isInteger(x) || x < 0) throw new Error("Factorial requires a non-negative integer.");
  if (x > 170) throw new Error("Factorial overflows in offline mode.");
  let r = 1;
  for (let i = 2; i <= x; i++) r *= i;
  return r;
}

export function evaluateOffline(expr, { angleMode = "DEG", precision = 15, ans = 0 } = {}) {
  const norm = normalizeExpr(expr);
  if (!norm) throw new Error("Expression cannot be empty.");
  const tokens = tokenize(norm);
  let pos = 0;
  const peek = () => tokens[pos];
  const eat = () => tokens[pos++];

  const toRad = (v) => (angleMode === "DEG" ? (v * Math.PI) / 180 : angleMode === "GRAD" ? (v * Math.PI) / 200 : v);
  const fromRad = (v) => (angleMode === "DEG" ? (v * 180) / Math.PI : angleMode === "GRAD" ? (v * 200) / Math.PI : v);

  const fns = {
    sin: (x) => Math.sin(toRad(x)),
    cos: (x) => Math.cos(toRad(x)),
    tan: (x) => {
      if (angleMode === "DEG" && Math.abs((x % 180) - 90) < 1e-12) throw new Error("Tangent is undefined at this angle.");
      return Math.tan(toRad(x));
    },
    asin: (x) => { if (x < -1 || x > 1) throw new Error("asin domain is [-1, 1]."); return fromRad(Math.asin(x)); },
    acos: (x) => { if (x < -1 || x > 1) throw new Error("acos domain is [-1, 1]."); return fromRad(Math.acos(x)); },
    atan: (x) => fromRad(Math.atan(x)),
    sinh: Math.sinh, cosh: Math.cosh, tanh: Math.tanh,
    asinh: Math.asinh, acosh: Math.acosh, atanh: Math.atanh,
    sqrt: (x) => { if (x < 0) throw new Error("Square root of negative number."); return Math.sqrt(x); },
    cbrt: Math.cbrt, abs: Math.abs,
    ln: (x) => { if (x <= 0) throw new Error("Log requires positive input."); return Math.log(x); },
    log: (x) => { if (x <= 0) throw new Error("Log requires positive input."); return Math.log10(x); },
    log2: (x) => { if (x <= 0) throw new Error("Log requires positive input."); return Math.log2(x); },
    exp: Math.exp, floor: Math.floor, ceil: Math.ceil,
    round: (x, d = 0) => Number(x.toFixed(d)),
    fact: factorial,
  };

  function parseAdd() {
    let left = parseMul();
    while (peek().t === "OP" && (peek().v === "+" || peek().v === "-")) {
      const op = eat().v;
      const right = parseMul();
      left = op === "+" ? left + right : left - right;
    }
    return left;
  }

  function parseMul() {
    let left = parseUnary();
    while (peek().t === "OP" && (peek().v === "*" || peek().v === "/" || peek().v === "mod")) {
      const op = eat().v;
      const right = parseUnary();
      if (op === "*") left *= right;
      else if (op === "/") { if (right === 0) throw new Error("Cannot divide by zero."); left /= right; }
      else { if (right === 0) throw new Error("Modulo by zero."); left %= right; }
    }
    return left;
  }

  function parseUnary() {
    if (peek().t === "OP" && (peek().v === "+" || peek().v === "-")) {
      const op = eat().v;
      const v = parseUnary();
      return op === "+" ? v : -v;
    }
    return parsePow();
  }

  function parsePow() {
    const base = parsePostfix();
    if (peek().t === "OP" && peek().v === "^") {
      eat();
      const exp = parseUnary();
      return Math.pow(base, exp);
    }
    return base;
  }

  function parsePostfix() {
    let v = parsePrimary();
    while (peek().t === "OP" && (peek().v === "!" || peek().v === "%")) {
      const op = eat().v;
      v = op === "!" ? factorial(v) : v / 100;
    }
    return v;
  }

  function parsePrimary() {
    const tok = peek();
    if (tok.t === "NUM") { eat(); return Number(tok.v); }
    if (tok.t === "(") {
      eat();
      const v = parseAdd();
      if (peek().t !== ")") throw new Error("Missing closing parenthesis ')'.");
      eat();
      return v;
    }
    if (tok.t === "ID") {
      eat();
      if (tok.v === "ans") return Number(ans) || 0;
      if (tok.v in CONSTS) return CONSTS[tok.v];
      if (tok.v in fns) {
        if (peek().t !== "(") throw new Error(`Expected '(' after ${tok.v}.`);
        eat();
        const args = [];
        if (peek().t !== ")") {
          args.push(parseAdd());
          while (peek().t === ",") { eat(); args.push(parseAdd()); }
        }
        if (peek().t !== ")") throw new Error(`Missing ')' for ${tok.v}.`);
        eat();
        return fns[tok.v](...args);
      }
      throw new Error(`Unknown identifier '${tok.v}'.`);
    }
    throw new Error("Incomplete expression.");
  }

  const val = parseAdd();
  if (peek().t !== "EOF") throw new Error(`Unexpected token '${peek().v}'.`);
  const plain = cleanNumber(val, precision);
  return {
    expression: expr.trim(),
    result: plain,
    display: addCommas(plain),
    angle_mode: angleMode,
    offline: true,
  };
}
