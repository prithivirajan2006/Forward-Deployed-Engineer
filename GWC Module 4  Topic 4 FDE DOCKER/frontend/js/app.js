/**
 * CALK Precision Studio — Frontend Application Controller
 * Drives Standard, Scientific, Programmer, Unit Converter, Finance Tools,
 * History Tape, Memory Register, Keyboard Input, Audio Feedback, and Diagnostics.
 */

import { CalcAPI } from "./api.js";
import { addCommas, evaluateOffline } from "./fallback-engine.js";
import { createStudio } from "./studio.js";

const api = new CalcAPI();
let studio = null;

const UNITS = {
  length: ["mm", "cm", "m", "km", "in", "ft", "yd", "mi", "nmi"],
  mass: ["mg", "g", "kg", "t", "oz", "lb", "st"],
  temperature: ["C", "F", "K"],
  area: ["mm2", "cm2", "m2", "ha", "km2", "in2", "ft2", "acre", "mi2"],
  volume: ["ml", "l", "m3", "tsp", "tbsp", "cup", "pt", "qt", "gal"],
  speed: ["m/s", "km/h", "mph", "kn", "ft/s"],
  pressure: ["Pa", "kPa", "MPa", "bar", "atm", "psi", "mmHg"],
  energy: ["J", "kJ", "cal", "kcal", "Wh", "kWh", "eV", "BTU"],
  power: ["W", "kW", "MW", "hp", "BTU/h"],
  time: ["ms", "s", "min", "h", "d", "wk", "yr"],
  data: ["b", "B", "KB", "MB", "GB", "TB", "KiB", "MiB", "GiB", "TiB"],
  angle: ["deg", "rad", "grad", "turn", "arcmin", "arcsec"],
};

const ANGLE_MODES = ["DEG", "RAD", "GRAD"];
const LOCAL_HISTORY_KEY = "calk_offline_history_v1";
const LOCAL_PREFS_KEY = "calk_prefs_v1";

const state = {
  mode: "standard",
  theme: "dark",
  angleMode: "DEG",
  precision: 15,
  sound: false,
  second: false,

  // Expression calculator state
  expr: "",
  result: "0",
  display: "0",
  ans: "0",
  memory: "0",
  justEvaluated: false,
  lastOperator: null,
  lastOperand: null,
  hasError: false,

  // History
  history: [],
  filterPinned: false,
  searchQuery: "",

  // Programmer state
  progWordSize: 32,
  progBase: "DEC",
  progValue: "0",
  progAccumulator: null,
  progPendingOp: null,
  progResetNext: false,

  audioCtx: null,
};

const $ = (id) => document.getElementById(id);

const els = {
  html: document.documentElement,
  modeTabs: document.querySelectorAll(".mode-tab"),
  views: {
    expr: $("view-expr"),
    graph: $("view-graph"),
    solver: $("view-solver"),
    programmer: $("view-programmer"),
    converter: $("view-converter"),
  },
  sciPad: $("sci-pad"),
  constStrip: $("const-strip"),
  displayWell: $("display-well"),
  exprDisplay: $("expr-display"),
  resultDisplay: $("result-display"),
  previewDisplay: $("preview-display"),
  errorBanner: $("error-banner"),
  chipAngle: $("chip-angle"),
  chip2nd: $("chip-2nd"),
  chipMem: $("chip-mem"),
  chipMemVal: $("chip-mem-val"),
  chipParen: $("chip-paren"),
  chipAns: $("chip-ans"),
  btn2nd: $("btn-2nd"),
  btnAngleKey: $("btn-angle-key"),
  selectPrecision: $("select-precision"),

  historyPanel: $("history-panel"),
  historyBackdrop: $("history-backdrop"),
  historyList: $("history-list"),
  historyCount: $("history-count"),
  historySearch: $("history-search"),
  btnFilterPinned: $("btn-filter-pinned"),

  btnTheme: $("btn-theme"),
  iconSun: $("icon-theme-sun"),
  iconMoon: $("icon-theme-moon"),
  btnSound: $("btn-sound"),
  statusDot: $("status-dot"),
  statusText: $("status-text"),

  diagModal: $("diag-modal"),
  selfTestResults: $("self-test-results"),
  selfTestSummary: $("self-test-summary"),

  toast: $("toast"),
};

// ---------------------------------------------------------------------------
// Helpers: Toast, Subtle Click Sound, Formatting
// ---------------------------------------------------------------------------

let toastTimer = null;
function showToast(msg) {
  els.toast.textContent = msg;
  els.toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => els.toast.classList.remove("show"), 2000);
}

function playClick(kind = "num") {
  if (!state.sound) return;
  try {
    if (!state.audioCtx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      state.audioCtx = new AC();
    }
    const osc = state.audioCtx.createOscillator();
    const gain = state.audioCtx.createGain();
    osc.type = "triangle";
    osc.frequency.value = kind === "eq" ? 660 : kind === "op" ? 490 : 370;
    gain.gain.setValueAtTime(0.035, state.audioCtx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.0001, state.audioCtx.currentTime + 0.04);
    osc.connect(gain).connect(state.audioCtx.destination);
    osc.start();
    osc.stop(state.audioCtx.currentTime + 0.045);
  } catch {
    // Ignore audio errors
  }
}

function prettyExpr(expr) {
  return expr
    .replaceAll("*", " × ")
    .replaceAll("/", " ÷ ")
    .replace(/\s+/g, " ")
    .trim();
}

function autoScaleResult(el, text) {
  const len = String(text).length;
  el.classList.remove("len-md", "len-lg", "len-xl");
  if (len > 22) el.classList.add("len-xl");
  else if (len > 16) el.classList.add("len-lg");
  else if (len > 11) el.classList.add("len-md");
}

function countUnclosedParens(expr) {
  let depth = 0;
  for (const ch of expr) {
    if (ch === "(") depth++;
    else if (ch === ")") depth--;
  }
  return Math.max(0, depth);
}

function autoCloseParens(expr) {
  const missing = countUnclosedParens(expr);
  return missing > 0 ? expr + ")".repeat(missing) : expr;
}

function setError(message) {
  state.hasError = Boolean(message);
  els.displayWell.classList.toggle("is-error", state.hasError);
  if (message) {
    els.errorBanner.textContent = message;
    els.errorBanner.classList.remove("hidden");
    els.previewDisplay.textContent = "";
  } else {
    els.errorBanner.classList.add("hidden");
    els.errorBanner.textContent = "";
  }
}

function renderDisplay() {
  els.exprDisplay.textContent = state.expr ? prettyExpr(state.expr) : "\u00a0";
  const shown = state.display || state.result || "0";
  els.resultDisplay.textContent = shown;
  autoScaleResult(els.resultDisplay, shown);

  // Meta chips
  const showAngle = state.mode === "scientific";
  els.chipAngle.classList.toggle("hidden", !showAngle);
  els.chipAngle.textContent = state.angleMode;
  els.btnAngleKey.textContent = state.angleMode;

  els.chip2nd.classList.toggle("hidden", !(showAngle && state.second));
  els.btn2nd.classList.toggle("active", state.second);

  const memActive = state.memory !== "0" && state.memory !== "";
  els.chipMem.classList.toggle("hidden", !memActive);
  els.chipMemVal.textContent = state.memory;

  const unclosed = countUnclosedParens(state.expr);
  els.chipParen.classList.toggle("hidden", unclosed === 0);
  els.chipParen.textContent = `${unclosed} unclosed (`;

  els.chipAns.classList.toggle("hidden", state.ans === "0");
}

function updateSciLabels() {
  els.sciPad.querySelectorAll("[data-label]").forEach((btn) => {
    btn.textContent = state.second ? btn.dataset.altLabel : btn.dataset.label;
  });
}

// ---------------------------------------------------------------------------
// Theme, Mode & Preferences
// ---------------------------------------------------------------------------

function applyTheme(theme) {
  const mapped = theme === "aurora" ? "emerald" : theme;
  const valid = ["dark", "emerald", "light"];
  state.theme = valid.includes(mapped) ? mapped : "dark";
  els.html.setAttribute("data-theme", state.theme);
  document.querySelectorAll("[data-theme-pick]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.themePick === state.theme);
  });
  if (studio) studio.redrawGraph();
}

function applyMode(mode, persist = true) {
  state.mode = mode;
  els.modeTabs.forEach((tab) => {
    const active = tab.dataset.mode === mode;
    tab.classList.toggle("active", active);
    tab.setAttribute("aria-selected", String(active));
  });

  Object.values(els.views).forEach((v) => v?.classList.add("hidden"));

  if (mode === "standard" || mode === "scientific") {
    els.views.expr.classList.remove("hidden");
    els.sciPad.classList.toggle("hidden", mode !== "scientific");
    els.constStrip?.classList.toggle("hidden", mode !== "scientific");
  } else if (mode === "graph") {
    els.views.graph.classList.remove("hidden");
    studio?.onEnterGraph();
  } else if (mode === "solver") {
    els.views.solver.classList.remove("hidden");
    studio?.onEnterSolver();
  } else if (mode === "programmer") {
    els.views.programmer.classList.remove("hidden");
    refreshProgrammer();
  } else if (mode === "converter") {
    els.views.converter.classList.remove("hidden");
    runUnitConversion();
  }
  renderDisplay();
  if (persist) savePrefs({ mode });
}

function savePrefs(partial) {
  const current = {
    theme: state.theme,
    mode: state.mode,
    angle_mode: state.angleMode,
    precision: state.precision,
    sound: state.sound,
    ...partial,
  };
  localStorage.setItem(LOCAL_PREFS_KEY, JSON.stringify(current));
  if (api.online) {
    api.updatePreferences(partial).catch(() => { });
  }
}

// ---------------------------------------------------------------------------
// Live Preview & Expression Evaluation
// ---------------------------------------------------------------------------

let previewTimer = null;
function schedulePreview() {
  clearTimeout(previewTimer);
  if (state.justEvaluated || !state.expr) {
    els.previewDisplay.textContent = "";
    return;
  }
  // Only preview expressions that contain an operator or function
  if (!/[+\-*/^%!()]|[a-z]/i.test(state.expr)) {
    els.previewDisplay.textContent = "";
    return;
  }
  const candidate = autoCloseParens(state.expr).replace(/[+\-*/^]\s*$/, "");
  if (!candidate) {
    els.previewDisplay.textContent = "";
    return;
  }
  previewTimer = setTimeout(async () => {
    try {
      let res;
      if (api.online) {
        const resp = await api.evaluate(candidate, {
          angleMode: state.angleMode,
          precision: state.precision,
          ans: state.ans,
          saveHistory: false,
          calcMode: state.mode,
        });
        res = resp.data;
      } else {
        res = evaluateOffline(candidate, {
          angleMode: state.angleMode,
          precision: state.precision,
          ans: state.ans,
        });
      }
      if (!state.justEvaluated && !state.hasError) {
        els.previewDisplay.textContent = `= ${res.display}`;
      }
    } catch {
      els.previewDisplay.textContent = "";
    }
  }, 160);
}

function updateLiveMainFromExpr() {
  if (!state.expr) {
    state.result = "0";
    state.display = "0";
    renderDisplay();
    schedulePreview();
    return;
  }
  // Show trailing number segment in large readout if user is typing a pure number
  if (/^-?\d*\.?\d*$/.test(state.expr)) {
    state.display = state.expr === "-" ? "-" : state.expr;
  } else {
    state.display = prettyExpr(state.expr);
  }
  renderDisplay();
  schedulePreview();
}

function appendDigit(digit) {
  playClick("num");
  setError("");
  if (state.justEvaluated) {
    state.expr = digit;
    state.justEvaluated = false;
  } else {
    // Avoid leading double zero like "00" on standalone number
    if (state.expr === "0" && digit === "0") return;
    if (state.expr === "0" && digit !== "0") state.expr = digit;
    else state.expr += digit;
  }
  updateLiveMainFromExpr();
}

function appendDecimal() {
  playClick("num");
  setError("");
  if (state.justEvaluated) {
    state.expr = "0.";
    state.justEvaluated = false;
    updateLiveMainFromExpr();
    return;
  }
  const lastSegment = state.expr.split(/[+\-*/^()% ]/).pop();
  if (lastSegment.includes(".")) return;
  if (!state.expr || /[+\-*/^(\s]$/.test(state.expr)) state.expr += "0.";
  else state.expr += ".";
  updateLiveMainFromExpr();
}

function appendOperator(op) {
  playClick("op");
  setError("");
  if (state.justEvaluated) {
    state.expr = `${state.result}${op}`;
    state.justEvaluated = false;
    updateLiveMainFromExpr();
    return;
  }
  if (!state.expr) {
    if (op === "-") {
      state.expr = "-";
      updateLiveMainFromExpr();
    } else {
      state.expr = `${state.result}${op}`;
      updateLiveMainFromExpr();
    }
    return;
  }
  if (/[+\-*/^]$/.test(state.expr)) {
    if (op === "-" && !state.expr.endsWith("-")) {
      state.expr += op; // allow e.g. 5*-2
    } else {
      state.expr = state.expr.replace(/[+\-*/^]+$/, op);
    }
  } else {
    state.expr += op;
  }
  updateLiveMainFromExpr();
}

function insertToken(text) {
  playClick("op");
  setError("");
  if (state.justEvaluated) {
    if (text === "^" || text === "!" || text === " mod ") {
      state.expr = `${state.result}${text}`;
    } else {
      state.expr = text;
    }
    state.justEvaluated = false;
  } else {
    state.expr += text;
  }
  updateLiveMainFromExpr();
}

function clearAll() {
  playClick("util");
  setError("");
  state.expr = "";
  state.result = "0";
  state.display = "0";
  state.justEvaluated = false;
  state.lastOperator = null;
  state.lastOperand = null;
  els.previewDisplay.textContent = "";
  renderDisplay();
}

function clearEntry() {
  playClick("util");
  setError("");
  if (state.justEvaluated) {
    clearAll();
    return;
  }
  // Remove last number/token chunk
  state.expr = state.expr.replace(/(?:\d+(?:\.\d*)?|\.\d+|[a-z]+\(|[a-z]+|\smod\s|[+\-*/^()!%])$/i, "");
  updateLiveMainFromExpr();
}

function backspace() {
  playClick("util");
  setError("");
  if (state.justEvaluated) {
    state.expr = state.result.slice(0, -1);
    state.justEvaluated = false;
    updateLiveMainFromExpr();
    return;
  }
  state.expr = state.expr.slice(0, -1);
  updateLiveMainFromExpr();
}

async function evaluateCurrent() {
  playClick("eq");
  setError("");

  let toEval = state.expr.trim();
  // Repeat-equals support (classic calculator UX: 5 + 3 = 8, = 11, = 14)
  if (state.justEvaluated && state.lastOperator && state.lastOperand !== null) {
    toEval = `(${state.result})${state.lastOperator}(${state.lastOperand})`;
  } else if (!toEval) {
    return;
  } else {
    toEval = autoCloseParens(toEval);
    const repeatMatch = toEval.match(/^(.*?)([+\-*/^])(\d+(?:\.\d+)?|\.\d+)$/);
    if (repeatMatch && repeatMatch[1]) {
      state.lastOperator = repeatMatch[2];
      state.lastOperand = repeatMatch[3];
    } else {
      state.lastOperator = null;
      state.lastOperand = null;
    }
  }

  try {
    let data;
    let entry = null;
    if (api.online) {
      const resp = await api.evaluate(toEval, {
        angleMode: state.angleMode,
        precision: state.precision,
        ans: state.ans,
        saveHistory: true,
        calcMode: state.mode,
      });
      data = resp.data;
      entry = resp.history_entry;
      updateStatusUI(true);
    } else {
      data = evaluateOffline(toEval, {
        angleMode: state.angleMode,
        precision: state.precision,
        ans: state.ans,
      });
      entry = pushOfflineHistory(data);
    }

    state.expr = toEval;
    state.result = data.result;
    state.display = data.display;
    state.ans = data.result;
    state.justEvaluated = true;
    els.previewDisplay.textContent = "";
    renderDisplay();

    if (entry) {
      state.history.unshift(entry);
      renderHistory();
    }
  } catch (err) {
    setError(err.message || "Invalid expression.");
    if (!err.isApiError && api.online) {
      api.online = false;
      updateStatusUI(false);
    }
  }
}

async function applyUnaryAction(action) {
  playClick("op");
  setError("");
  const target = state.justEvaluated || !state.expr ? state.result : autoCloseParens(state.expr);
  let wrapped = null;

  if (action === "negate") {
    if (state.justEvaluated || !state.expr) {
      wrapped = `-(${state.result})`;
    } else if (/^-?\d+(\.\d+)?$/.test(state.expr)) {
      state.expr = state.expr.startsWith("-") ? state.expr.slice(1) : `-${state.expr}`;
      updateLiveMainFromExpr();
      return;
    } else {
      wrapped = `-(${target})`;
    }
  } else if (action === "percent") {
    wrapped = `(${target})%`;
  } else if (action === "recip") {
    wrapped = `1/(${target})`;
  } else if (action === "square") {
    wrapped = `(${target})^2`;
  } else if (action === "sqrt") {
    wrapped = `sqrt(${target})`;
  }

  if (wrapped) {
    state.expr = wrapped;
    state.justEvaluated = false;
    await evaluateCurrent();
  }
}

// ---------------------------------------------------------------------------
// Memory Register
// ---------------------------------------------------------------------------

async function handleMemory(action) {
  playClick("util");
  const val = state.result || "0";
  if (action === "MR") {
    if (state.memory === "0") {
      showToast("Memory is empty");
      return;
    }
    if (state.justEvaluated || !state.expr) {
      state.expr = state.memory;
      state.justEvaluated = false;
    } else {
      state.expr += state.memory;
    }
    updateLiveMainFromExpr();
    showToast(`Recalled ${state.memory}`);
    return;
  }

  if (api.online) {
    try {
      const res = await api.updateMemory(action, val);
      state.memory = res.value;
    } catch (err) {
      setError(err.message);
      return;
    }
  } else {
    const cur = Number(state.memory) || 0;
    const op = Number(val) || 0;
    if (action === "MC") state.memory = "0";
    else if (action === "MS") state.memory = String(op);
    else if (action === "M+") state.memory = String(cur + op);
    else if (action === "M-") state.memory = String(cur - op);
  }
  renderDisplay();
  showToast(action === "MC" ? "Memory cleared" : `Memory = ${state.memory}`);
}

// ---------------------------------------------------------------------------
// History Tape
// ---------------------------------------------------------------------------

function pushOfflineHistory(data) {
  const item = {
    id: Date.now(),
    expression: data.expression,
    result: data.result,
    display: data.display,
    angle_mode: data.angle_mode || state.angleMode,
    calc_mode: state.mode,
    pinned: false,
    created_at: new Date().toISOString(),
  };
  const saved = loadOfflineHistory();
  saved.unshift(item);
  localStorage.setItem(LOCAL_HISTORY_KEY, JSON.stringify(saved.slice(0, 200)));
  return item;
}

function loadOfflineHistory() {
  try {
    return JSON.parse(localStorage.getItem(LOCAL_HISTORY_KEY) || "[]");
  } catch {
    return [];
  }
}

async function fetchHistory() {
  if (api.online) {
    try {
      const res = await api.listHistory(state.searchQuery, 200);
      state.history = res.items || [];
      renderHistory();
      return;
    } catch {
      // Fallback below
    }
  }
  state.history = loadOfflineHistory();
  renderHistory();
}

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function renderHistory() {
  let items = [...state.history];
  if (state.filterPinned) {
    items = items.filter((h) => h.pinned);
  }
  if (state.searchQuery) {
    const q = state.searchQuery.toLowerCase();
    items = items.filter(
      (h) =>
        h.expression.toLowerCase().includes(q) ||
        h.result.toLowerCase().includes(q)
    );
  }
  // Keep pinned first
  items.sort((a, b) => Number(Boolean(b.pinned)) - Number(Boolean(a.pinned)));
  els.historyCount.textContent = String(state.history.length);

  if (!items.length) {
    els.historyList.innerHTML = `<li class="history-empty">${state.filterPinned ? "No pinned items yet." : state.searchQuery ? "No matches found." : "No calculations yet.<br /><span>Press <code>=</code> or <code>Enter</code> to record your tape.</span>"
      }</li>`;
    return;
  }

  els.historyList.innerHTML = items
    .map(
      (h) => `
      <li class="history-item ${h.pinned ? "pinned" : ""}" data-id="${h.id}">
        <div class="h-top">
          <span class="h-meta">${escapeHtml(h.calc_mode)} · ${escapeHtml(h.angle_mode)}</span>
          <div class="h-actions">
            <button class="h-act ${h.pinned ? "pin-on" : ""}" data-hact="pin" title="Pin/Unpin">${h.pinned ? "★" : "☆"}</button>
            <button class="h-act del" data-hact="del" title="Delete entry">✕</button>
          </div>
        </div>
        <div class="h-expr" data-hact="use-expr" title="Reuse expression">${escapeHtml(prettyExpr(h.expression))} =</div>
        <div class="h-res" data-hact="use-res" title="Use result">${escapeHtml(h.display)}</div>
      </li>`
    )
    .join("");
}

function exportHistory(format) {
  if (!state.history.length) {
    showToast("No history to export");
    return;
  }
  let content;
  let mime;
  if (format === "json") {
    content = JSON.stringify(state.history, null, 2);
    mime = "application/json";
  } else {
    const header = "id,expression,result,angle_mode,calc_mode,pinned,created_at";
    const rows = state.history.map((h) =>
      [h.id, `"${String(h.expression).replaceAll('"', '""')}"`, h.result, h.angle_mode, h.calc_mode, h.pinned, h.created_at].join(",")
    );
    content = [header, ...rows].join("\n");
    mime = "text/csv";
  }
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `calk-history.${format}`;
  a.click();
  URL.revokeObjectURL(url);
  showToast(`Exported ${format.toUpperCase()}`);
}

// ---------------------------------------------------------------------------
// Programmer Mode
// ---------------------------------------------------------------------------

function progLocalConvert(valStr, base, wordSize) {
  const radix = { DEC: 10, HEX: 16, OCT: 8, BIN: 2 }[base];
  const big = BigInt(base === "HEX" ? `0x${valStr}` : base === "OCT" ? `0o${valStr}` : base === "BIN" ? `0b${valStr}` : valStr);
  const mask = (1n << BigInt(wordSize)) - 1n;
  const unsigned = big & mask;
  const signBit = 1n << BigInt(wordSize - 1);
  const signed = unsigned & signBit ? unsigned - (1n << BigInt(wordSize)) : unsigned;
  const binPadded = unsigned.toString(2).padStart(wordSize, "0");
  return {
    dec: signed.toString(10),
    hex: unsigned.toString(16).toUpperCase(),
    oct: unsigned.toString(8),
    bin: unsigned.toString(2),
    bin_padded: binPadded,
    bin_grouped: binPadded.replace(/(.{4})/g, "$1 ").trim(),
  };
}

function updateProgAllowedKeys() {
  const allowed = {
    BIN: /^[01]$/,
    OCT: /^[0-7]$/,
    DEC: /^[0-9]$/,
    HEX: /^[0-9A-F]$/,
  }[state.progBase];
  document.querySelectorAll(".prog-digit").forEach((btn) => {
    btn.disabled = !allowed.test(btn.dataset.pdigit);
  });
}

function renderBitGrid(binPadded) {
  const grid = $("bit-grid");
  const bits = state.progWordSize;
  $("bit-range-label").textContent = `Bits ${bits - 1}–0 (click to flip)`;
  const nibbles = [];
  for (let i = 0; i < bits; i += 4) {
    const highIdx = bits - 1 - i;
    const chunk = binPadded.slice(i, i + 4);
    const buttons = chunk
      .split("")
      .map((b, j) => {
        const bitPos = highIdx - j;
        return `<button type="button" class="bit-btn ${b === "1" ? "on" : ""}" data-bit="${bitPos}" title="Toggle bit ${bitPos}">${b}</button>`;
      })
      .join("");
    nibbles.push(`<div class="nibble"><div class="nibble-bits">${buttons}</div><div class="bit-idx"><span>${highIdx}</span><span>${highIdx - 3}</span></div></div>`);
  }
  grid.innerHTML = nibbles.join("");
}

async function refreshProgrammer(op = "CONVERT", valueB = null) {
  const errEl = $("prog-error");
  errEl.classList.add("hidden");
  updateProgAllowedKeys();

  try {
    let data;
    if (api.online) {
      const resp = await api.programmer({
        value_a: op === "CONVERT" ? state.progValue : (state.progAccumulator ?? state.progValue),
        base: state.progBase,
        op,
        value_b: valueB,
        word_size: state.progWordSize,
      });
      data = resp.data;
    } else {
      data = progLocalConvert(state.progValue || "0", state.progBase, state.progWordSize);
    }

    $("base-hex").textContent = data.hex;
    $("base-dec").textContent = addCommas(data.dec);
    $("base-oct").textContent = data.oct;
    $("base-bin").textContent = data.bin_grouped;
    const shown =
      state.progBase === "HEX" ? data.hex :
        state.progBase === "OCT" ? data.oct :
          state.progBase === "BIN" ? data.bin :
            addCommas(data.dec);
    $("prog-main-val").textContent = shown;
    autoScaleResult($("prog-main-val"), shown);
    renderBitGrid(data.bin_padded);

    if (op !== "CONVERT") {
      state.progValue = data[state.progBase.toLowerCase()];
    }
    $("prog-pending-op").textContent = state.progPendingOp
      ? `${state.progAccumulator} ${state.progPendingOp}`
      : "";
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove("hidden");
  }
}

// ---------------------------------------------------------------------------
// Converter & Finance Tools
// ---------------------------------------------------------------------------

function populateUnitSelects() {
  const cat = $("conv-category").value;
  const list = UNITS[cat] || [];
  const fromEl = $("conv-from");
  const toEl = $("conv-to");
  fromEl.innerHTML = list.map((u) => `<option value="${u}">${u}</option>`).join("");
  toEl.innerHTML = list.map((u) => `<option value="${u}">${u}</option>`).join("");
  if (list.length > 1) toEl.selectedIndex = 1;
}

async function runUnitConversion() {
  const errEl = $("conv-error");
  errEl.classList.add("hidden");
  const val = $("conv-input").value;
  if (val === "") { $("conv-output").value = ""; return; }
  try {
    if (api.online) {
      const resp = await api.convert({
        category: $("conv-category").value,
        value: val,
        from_unit: $("conv-from").value,
        to_unit: $("conv-to").value,
      });
      $("conv-output").value = resp.data.display;
    } else {
      errEl.textContent = "Start the Python backend (server.py) for exact Decimal unit conversion.";
      errEl.classList.remove("hidden");
    }
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove("hidden");
  }
}

async function runLoanCalc() {
  const errEl = $("loan-error");
  errEl.classList.add("hidden");
  try {
    if (!api.online) return;
    const resp = await api.finance("loan", {
      principal: $("loan-principal").value,
      annual_rate: $("loan-rate").value,
      years: $("loan-years").value,
    });
    $("loan-monthly").textContent = `$${addCommas(resp.data.monthly_payment)}`;
    $("loan-interest").textContent = `$${addCommas(resp.data.total_interest)}`;
    $("loan-total").textContent = `$${addCommas(resp.data.total_payment)}`;
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove("hidden");
  }
}

async function runCompoundCalc() {
  const errEl = $("comp-error");
  errEl.classList.add("hidden");
  try {
    if (!api.online) return;
    const resp = await api.finance("compound", {
      principal: $("comp-principal").value,
      monthly_contribution: $("comp-monthly").value,
      annual_rate: $("comp-rate").value,
      years: $("comp-years").value,
      compounds_per_year: $("comp-freq").value,
    });
    $("comp-balance").textContent = `$${addCommas(resp.data.final_balance)}`;
    $("comp-contrib").textContent = `$${addCommas(resp.data.total_contributions)}`;
    $("comp-interest").textContent = `$${addCommas(resp.data.total_interest)}`;
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove("hidden");
  }
}

async function runTipCalc() {
  const errEl = $("tip-error");
  errEl.classList.add("hidden");
  try {
    if (!api.online) return;
    const resp = await api.finance("tip", {
      bill: $("tip-bill").value,
      tip_percent: $("tip-pct").value,
      people: $("tip-people").value,
    });
    $("tip-per-person").textContent = `$${addCommas(resp.data.total_per_person)}`;
    $("tip-amount").textContent = `$${addCommas(resp.data.tip_amount)}`;
    $("tip-total").textContent = `$${addCommas(resp.data.total_bill)}`;
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove("hidden");
  }
}

// ---------------------------------------------------------------------------
// FDE Diagnostics & Self-Test
// ---------------------------------------------------------------------------

function updateStatusUI(online) {
  els.statusDot.classList.toggle("online", online);
  els.statusDot.classList.toggle("offline", !online);
  if (online) {
    const ms = api.lastLatencyMs !== null ? ` · ${api.lastLatencyMs}ms` : "";
    els.statusText.textContent = `API Online${ms}`;
  } else {
    els.statusText.textContent = "Offline Fallback Mode";
  }
}

async function loadDiagnostics() {
  try {
    const h = await api.health();
    updateStatusUI(true);
    $("diag-service").textContent = `v${h.version}`;
    $("diag-db").textContent = h.database;
    $("diag-uptime").textContent = `${h.metrics.uptime_seconds}s`;
    $("diag-evals").textContent = String(h.metrics.total_evaluations);
    $("diag-latency").textContent = `${h.metrics.avg_latency_ms}ms`;
    $("diag-errors").textContent = String(h.metrics.total_errors);
  } catch {
    updateStatusUI(false);
    $("diag-service").textContent = "Offline";
    $("diag-db").textContent = "localStorage";
    $("diag-uptime").textContent = "—";
    $("diag-evals").textContent = "—";
    $("diag-latency").textContent = "—";
    $("diag-errors").textContent = "—";
  }
}

async function runSelfTest() {
  const cases = [
    { label: "Exact decimal: 0.1 + 0.2", expr: "0.1+0.2", expect: "0.3", mode: "DEG" },
    { label: "Precedence: 2 + 3 × 4", expr: "2+3*4", expect: "14", mode: "DEG" },
    { label: "Implicit mult: 2(3+4)", expr: "2(3+4)", expect: "14", mode: "DEG" },
    { label: "Trig exact: sin(180°)", expr: "sin(180)", expect: "0", mode: "DEG" },
    { label: "Trig exact: cos(60°)", expr: "cos(60)", expect: "0.5", mode: "DEG" },
    { label: "Factorial: 10!", expr: "10!", expect: "3628800", mode: "DEG" },
    { label: "Power right-assoc: 2^3^2", expr: "2^3^2", expect: "512", mode: "DEG" },
    { label: "Guard: 1/0 errors cleanly", expr: "1/0", expectError: true, mode: "DEG" },
    { label: "Guard: tan(90°) errors cleanly", expr: "tan(90)", expectError: true, mode: "DEG" },
    { label: "Security: reject code payload", expr: "__import__('os')", expectError: true, mode: "DEG" },
  ];

  let passed = 0;
  const rows = [];
  for (const tc of cases) {
    let ok = false;
    let actual = "";
    try {
      const res = api.online
        ? (await api.evaluate(tc.expr, { angleMode: tc.mode, saveHistory: false })).data
        : evaluateOffline(tc.expr, { angleMode: tc.mode });
      actual = res.result;
      ok = !tc.expectError && actual === tc.expect;
    } catch (err) {
      actual = err.message;
      ok = Boolean(tc.expectError);
    }
    if (ok) passed++;
    rows.push(
      `<div class="test-row"><span>${escapeHtml(tc.label)}</span><span class="${ok ? "test-pass" : "test-fail"}">${ok ? "PASS" : `FAIL (${escapeHtml(actual)})`}</span></div>`
    );
  }
  els.selfTestResults.innerHTML = rows.join("");
  els.selfTestResults.classList.remove("hidden");
  els.selfTestSummary.textContent = `${passed}/${cases.length} passed`;
  els.selfTestSummary.style.color = passed === cases.length ? "var(--ok)" : "var(--danger)";
}

// ---------------------------------------------------------------------------
// Visual Keyboard Flash & Event Wiring
// ---------------------------------------------------------------------------

function flashButton(selector) {
  const btn = document.querySelector(selector);
  if (!btn) return;
  btn.classList.add("is-pressed");
  setTimeout(() => btn.classList.remove("is-pressed"), 110);
}

function wireEvents() {
  // Mode tabs
  els.modeTabs.forEach((tab) => {
    tab.addEventListener("click", () => applyMode(tab.dataset.mode));
  });

  // Theme swatches
  document.querySelectorAll("[data-theme-pick]").forEach((btn) => {
    btn.addEventListener("click", () => {
      applyTheme(btn.dataset.themePick);
      savePrefs({ theme: state.theme });
    });
  });

  // Physical constants strip
  els.constStrip?.querySelectorAll("[data-insert]").forEach((btn) => {
    btn.addEventListener("click", () => insertToken(btn.dataset.insert));
  });

  // Sound toggle
  els.btnSound.addEventListener("click", () => {
    state.sound = !state.sound;
    els.btnSound.setAttribute("aria-pressed", String(state.sound));
    savePrefs({ sound: state.sound });
    showToast(state.sound ? "Key clicks enabled" : "Key clicks muted");
  });

  // Angle mode cycle
  const cycleAngle = () => {
    const idx = (ANGLE_MODES.indexOf(state.angleMode) + 1) % ANGLE_MODES.length;
    state.angleMode = ANGLE_MODES[idx];
    renderDisplay();
    savePrefs({ angle_mode: state.angleMode });
    schedulePreview();
  };
  els.chipAngle.addEventListener("click", cycleAngle);

  // Precision selector
  els.selectPrecision.addEventListener("change", () => {
    state.precision = Number(els.selectPrecision.value);
    savePrefs({ precision: state.precision });
    schedulePreview();
  });

  // Copy result
  $("btn-copy").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(state.result);
      showToast(`Copied ${state.result}`);
    } catch {
      showToast("Copy failed");
    }
  });

  // Memory bar
  document.querySelectorAll(".mem-btn").forEach((btn) => {
    btn.addEventListener("click", () => handleMemory(btn.dataset.mem));
  });

  // Standard keypad
  document.querySelectorAll(".keypad .key").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.digit !== undefined) appendDigit(btn.dataset.digit);
      else if (btn.dataset.op) appendOperator(btn.dataset.op);
      else if (btn.dataset.action === "decimal") appendDecimal();
      else if (btn.dataset.action === "equals") evaluateCurrent();
      else if (btn.dataset.action === "ac") clearAll();
      else if (btn.dataset.action === "ce") clearEntry();
      else if (btn.dataset.action === "backspace") backspace();
      else if (["negate", "percent", "recip", "square", "sqrt"].includes(btn.dataset.action)) {
        applyUnaryAction(btn.dataset.action);
      }
    });
  });

  // Scientific pad
  els.sciPad.querySelectorAll(".key").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.action === "second") {
        state.second = !state.second;
        updateSciLabels();
        renderDisplay();
      } else if (btn.dataset.action === "angle") {
        cycleAngle();
      } else {
        const text = state.second && btn.dataset.altInsert ? btn.dataset.altInsert : btn.dataset.insert;
        insertToken(text);
      }
    });
  });

  // Programmer mode wiring
  document.querySelectorAll("[data-word]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-word]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.progWordSize = Number(btn.dataset.word);
      refreshProgrammer();
    });
  });

  document.querySelectorAll(".base-row").forEach((row) => {
    row.addEventListener("click", () => {
      const nextBase = row.dataset.base;
      if (nextBase === state.progBase) return;
      const mapped = $(`base-${nextBase.toLowerCase()}`).textContent.replaceAll(",", "").replaceAll(" ", "");
      document.querySelectorAll(".base-row").forEach((r) => r.classList.remove("active"));
      row.classList.add("active");
      state.progBase = nextBase;
      state.progValue = mapped || "0";
      refreshProgrammer();
    });
  });

  document.querySelectorAll(".prog-digit").forEach((btn) => {
    btn.addEventListener("click", () => {
      playClick("num");
      const d = btn.dataset.pdigit;
      if (state.progResetNext || state.progValue === "0") {
        state.progValue = d;
        state.progResetNext = false;
      } else {
        state.progValue += d;
      }
      refreshProgrammer();
    });
  });

  document.querySelectorAll(".prog-op").forEach((btn) => {
    btn.addEventListener("click", async () => {
      playClick("op");
      const op = btn.dataset.pop;
      if (op === "NOT" || op === "NEG") {
        state.progAccumulator = state.progValue;
        await refreshProgrammer(op);
        state.progAccumulator = null;
        state.progPendingOp = null;
        state.progResetNext = true;
        return;
      }
      if (state.progPendingOp && !state.progResetNext) {
        await refreshProgrammer(state.progPendingOp, state.progValue);
      }
      state.progAccumulator = state.progValue;
      state.progPendingOp = op;
      state.progResetNext = true;
      $("prog-pending-op").textContent = `${state.progAccumulator} ${op}`;
    });
  });

  document.querySelectorAll("[data-paction]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const act = btn.dataset.paction;
      if (act === "clear") {
        state.progValue = "0";
        state.progAccumulator = null;
        state.progPendingOp = null;
        state.progResetNext = false;
        refreshProgrammer();
      } else if (act === "back") {
        state.progValue = state.progValue.length > 1 ? state.progValue.slice(0, -1) : "0";
        refreshProgrammer();
      } else if (act === "eq" && state.progPendingOp) {
        await refreshProgrammer(state.progPendingOp, state.progValue);
        state.progPendingOp = null;
        state.progAccumulator = null;
        state.progResetNext = true;
        $("prog-pending-op").textContent = "";
      }
    });
  });

  $("bit-grid").addEventListener("click", (e) => {
    const btn = e.target.closest(".bit-btn");
    if (!btn) return;
    playClick("util");
    const bitPos = BigInt(btn.dataset.bit);
    const curDec = BigInt($("base-dec").textContent.replaceAll(",", "") || "0");
    const mask = (1n << BigInt(state.progWordSize)) - 1n;
    const toggled = (curDec & mask) ^ (1n << bitPos);
    const radix = { DEC: 10, HEX: 16, OCT: 8, BIN: 2 }[state.progBase];
    state.progValue = toggled.toString(radix).toUpperCase();
    refreshProgrammer();
  });

  // Tools subtabs (scoped only to #view-converter so Math Lab tabs don't collide!)
  document.querySelectorAll("#view-converter .subtab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll("#view-converter .subtab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      const name = tab.dataset.tool;
      ["units", "loan", "compound", "tip", "percent"].forEach((id) => {
        $(`tool-${id}`).classList.toggle("hidden", id !== name);
      });
      if (name === "units") runUnitConversion();
      else if (name === "loan") runLoanCalc();
      else if (name === "compound") runCompoundCalc();
      else if (name === "tip") runTipCalc();
    });
  });

  $("conv-category").addEventListener("change", () => { populateUnitSelects(); runUnitConversion(); });
  $("conv-input").addEventListener("input", runUnitConversion);
  $("conv-from").addEventListener("change", runUnitConversion);
  $("conv-to").addEventListener("change", runUnitConversion);
  $("btn-conv-swap").addEventListener("click", () => {
    const f = $("conv-from").value;
    $("conv-from").value = $("conv-to").value;
    $("conv-to").value = f;
    runUnitConversion();
  });
  $("btn-send-conv").addEventListener("click", () => {
    const val = $("conv-output").value.replaceAll(",", "");
    if (!val) return;
    state.expr = val;
    state.result = val;
    state.display = $("conv-output").value;
    state.justEvaluated = false;
    applyMode("standard");
    showToast("Sent to calculator");
  });

  ["loan-principal", "loan-rate", "loan-years"].forEach((id) => $(id).addEventListener("input", runLoanCalc));
  ["comp-principal", "comp-monthly", "comp-rate", "comp-years", "comp-freq"].forEach((id) => $(id).addEventListener("input", runCompoundCalc));
  ["tip-bill", "tip-pct", "tip-people"].forEach((id) => $(id).addEventListener("input", runTipCalc));
  document.querySelectorAll("[data-tip]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-tip]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      $("tip-pct").value = btn.dataset.tip;
      runTipCalc();
    });
  });

  // History panel
  els.historySearch.addEventListener("input", () => {
    state.searchQuery = els.historySearch.value.trim();
    renderHistory();
  });

  els.btnFilterPinned.addEventListener("click", () => {
    state.filterPinned = !state.filterPinned;
    els.btnFilterPinned.classList.toggle("active", state.filterPinned);
    renderHistory();
  });

  els.historyList.addEventListener("click", async (e) => {
    const target = e.target.closest("[data-hact]");
    const itemEl = e.target.closest(".history-item");
    if (!target || !itemEl) return;
    const id = Number(itemEl.dataset.id);
    const entry = state.history.find((h) => h.id === id);
    if (!entry) return;
    const act = target.dataset.hact;

    if (act === "use-expr") {
      state.expr = entry.expression;
      state.justEvaluated = false;
      applyMode(entry.calc_mode === "scientific" ? "scientific" : "standard");
      updateLiveMainFromExpr();
      closeHistoryDrawer();
    } else if (act === "use-res") {
      state.expr = state.justEvaluated || !state.expr ? entry.result : state.expr + entry.result;
      state.justEvaluated = false;
      applyMode(state.mode === "converter" || state.mode === "programmer" ? "standard" : state.mode);
      updateLiveMainFromExpr();
      closeHistoryDrawer();
    } else if (act === "pin") {
      entry.pinned = !entry.pinned;
      renderHistory();
      if (api.online) {
        api.togglePin(id, entry.pinned).catch(() => { });
      } else {
        localStorage.setItem(LOCAL_HISTORY_KEY, JSON.stringify(state.history));
      }
    } else if (act === "del") {
      state.history = state.history.filter((h) => h.id !== id);
      renderHistory();
      if (api.online) {
        api.deleteHistory(id).catch(() => { });
      } else {
        localStorage.setItem(LOCAL_HISTORY_KEY, JSON.stringify(state.history));
      }
    }
  });

  $("btn-clear-history").addEventListener("click", async () => {
    if (!state.history.length) return;
    if (api.online) {
      await api.clearHistory(true).catch(() => { });
      await fetchHistory();
    } else {
      state.history = state.history.filter((h) => h.pinned);
      localStorage.setItem(LOCAL_HISTORY_KEY, JSON.stringify(state.history));
      renderHistory();
    }
    showToast("Cleared unpinned history");
  });

  $("btn-export-csv").addEventListener("click", () => exportHistory("csv"));
  $("btn-export-json").addEventListener("click", () => exportHistory("json"));

  // Mobile history drawer
  const openHistoryDrawer = () => {
    els.historyPanel.classList.add("open");
    els.historyBackdrop.classList.remove("hidden");
  };
  const closeHistoryDrawer = () => {
    els.historyPanel.classList.remove("open");
    els.historyBackdrop.classList.add("hidden");
  };
  $("btn-history-toggle").addEventListener("click", openHistoryDrawer);
  els.historyBackdrop.addEventListener("click", closeHistoryDrawer);

  // Diagnostics Modal
  const openDiag = () => {
    els.diagModal.classList.remove("hidden");
    loadDiagnostics();
  };
  const closeDiag = () => els.diagModal.classList.add("hidden");
  $("btn-diagnostics").addEventListener("click", openDiag);
  $("status-health-btn").addEventListener("click", openDiag);
  $("btn-close-diag").addEventListener("click", closeDiag);
  els.diagModal.addEventListener("click", (e) => {
    if (e.target === els.diagModal) closeDiag();
  });
  $("btn-self-test").addEventListener("click", runSelfTest);

  // Global keyboard handler
  document.addEventListener("keydown", (e) => {
    const activeTag = document.activeElement?.tagName;
    if (activeTag === "INPUT" || activeTag === "SELECT" || activeTag === "TEXTAREA") {
      if (e.key === "Escape") document.activeElement.blur();
      return;
    }
    if (e.key === "?") {
      e.preventDefault();
      if (els.diagModal.classList.contains("hidden")) openDiag();
      else closeDiag();
      return;
    }
    if (e.key === "Escape" && !els.diagModal.classList.contains("hidden")) {
      closeDiag();
      return;
    }
    if (state.mode !== "standard" && state.mode !== "scientific") return;
    if (e.ctrlKey || e.metaKey) return;

    if (/^[0-9]$/.test(e.key)) {
      appendDigit(e.key);
      flashButton(`[data-digit="${e.key}"]`);
    } else if (e.key === ".") {
      appendDecimal();
      flashButton('[data-action="decimal"]');
    } else if (["+", "-", "*", "/", "^"].includes(e.key)) {
      appendOperator(e.key);
      flashButton(`[data-op="${e.key}"]`);
    } else if (e.key === "Enter" || e.key === "=") {
      e.preventDefault();
      evaluateCurrent();
      flashButton('[data-action="equals"]');
    } else if (e.key === "Backspace") {
      e.preventDefault();
      backspace();
      flashButton('[data-action="backspace"]');
    } else if (e.key === "Escape") {
      clearAll();
      flashButton('[data-action="ac"]');
    } else if (e.key === "%") {
      insertToken("%");
    } else if (e.key === "(" || e.key === ")" || e.key === "!") {
      insertToken(e.key);
    }
  });

  // Paste expression support
  document.addEventListener("paste", (e) => {
    const activeTag = document.activeElement?.tagName;
    if (activeTag === "INPUT" || activeTag === "TEXTAREA") return;
    const text = (e.clipboardData?.getData("text") || "").trim();
    if (!text) return;
    if (state.mode === "standard" || state.mode === "scientific") {
      state.expr = state.justEvaluated ? text : state.expr + text;
      state.justEvaluated = false;
      updateLiveMainFromExpr();
      showToast("Pasted expression");
    }
  });
}

// ---------------------------------------------------------------------------
// Initialization
// ---------------------------------------------------------------------------

async function init() {
  populateUnitSelects();
  studio = createStudio(api, showToast);
  wireEvents();

  // Restore local preferences immediately to avoid flash
  try {
    const localPrefs = JSON.parse(localStorage.getItem(LOCAL_PREFS_KEY) || "{}");
    if (localPrefs.theme) applyTheme(localPrefs.theme);
    if (localPrefs.angle_mode) state.angleMode = localPrefs.angle_mode;
    if (localPrefs.precision) {
      state.precision = Number(localPrefs.precision);
      els.selectPrecision.value = String(state.precision);
    }
    if (typeof localPrefs.sound === "boolean") {
      state.sound = localPrefs.sound;
      els.btnSound.setAttribute("aria-pressed", String(state.sound));
    }
    if (localPrefs.mode) applyMode(localPrefs.mode, false);
  } catch {
    // Ignore storage errors
  }

  // Probe live backend API
  try {
    await api.health();
    updateStatusUI(true);
    const [prefsRes, memRes] = await Promise.all([
      api.getPreferences().catch(() => null),
      api.getMemory().catch(() => null),
    ]);
    if (prefsRes?.preferences) {
      const p = prefsRes.preferences;
      applyTheme(p.theme);
      state.angleMode = p.angle_mode;
      state.precision = Number(p.precision);
      els.selectPrecision.value = String(state.precision);
      state.sound = Boolean(p.sound);
      els.btnSound.setAttribute("aria-pressed", String(state.sound));
      applyMode(p.mode, false);
    }
    if (memRes?.value !== undefined) {
      state.memory = memRes.value;
    }
  } catch {
    updateStatusUI(false);
  }

  await fetchHistory();
  renderDisplay();
  runUnitConversion();
  runLoanCalc();
  runCompoundCalc();
  runTipCalc();
}

init();
