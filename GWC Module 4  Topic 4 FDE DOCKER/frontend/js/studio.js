/**
 * CALK Computational Studio — Advanced Modules Controller
 * Handles: Interactive Canvas Grapher, Calculus (with shaded area SVG),
 * Equation Solver (Quadratic/Cubic/Linear Systems/Root Finder),
 * Matrix Studio (2x2–4x4), Statistics (Histogram & Linear Regression SVG),
 * Complex Numbers (Argand Polar SVG), Number Theory, and %/Date tools.
 */

const $ = (id) => document.getElementById(id);

function esc(s) {
  return String(s).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
}

function kvGrid(items) {
  return `<div class="kv-grid">${items
    .map(
      ([k, v, cls = ""]) =>
        `<div class="kv-item ${cls}"><span class="kv-k">${esc(k)}</span><span class="kv-v">${esc(v)}</span></div>`
    )
    .join("")}</div>`;
}

function matrixHtml(mat) {
  return `<table class="res-matrix-table">${mat
    .map((r) => `<tr>${r.map((v) => `<td>${esc(v)}</td>`).join("")}</tr>`)
    .join("")}</table>`;
}

export function createStudio(api, showToast) {
  let plotData = null;
  let graphBounds = { xMin: -10, xMax: 10, yMin: -5, yMax: 5 };
  let isDragging = false;
  let dragStart = null;
  let matSize = 2;
  let eqMode = "quadratic";
  let statsMode = "descriptive";

  // -------------------------------------------------------------------------
  // 1. Interactive HTML5 Canvas Function Grapher
  // -------------------------------------------------------------------------
  function drawGraph() {
    const canvas = $("graph-canvas");
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    const w = Math.max(300, Math.round(rect.width || 680));
    const h = Math.max(200, Math.round(rect.height || 310));
    if (canvas.width !== w * dpr || canvas.height !== h * dpr) {
      canvas.width = w * dpr;
      canvas.height = h * dpr;
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    const { xMin, xMax, yMin, yMax } = graphBounds;
    const toPx = (x, y) => [((x - xMin) / (xMax - xMin)) * w, h - ((y - yMin) / (yMax - yMin)) * h];

    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    const gridCol = isLight ? "rgba(20,22,28,0.08)" : "rgba(255,255,255,0.07)";
    const axisCol = isLight ? "rgba(20,22,28,0.35)" : "rgba(255,255,255,0.3)";
    const lblCol = isLight ? "rgba(20,22,28,0.55)" : "rgba(255,255,255,0.48)";

    // Nice tick step
    const niceStep = (span) => {
      const raw = span / 8;
      const pow = Math.pow(10, Math.floor(Math.log10(raw)));
      const n = raw / pow;
      return (n < 1.5 ? 1 : n < 3.5 ? 2 : n < 7.5 ? 5 : 10) * pow;
    };
    const xs = niceStep(xMax - xMin);
    const ys = niceStep(yMax - yMin);

    ctx.strokeStyle = gridCol;
    ctx.lineWidth = 1;
    ctx.font = '11px "JetBrains Mono", monospace';
    ctx.fillStyle = lblCol;

    for (let x = Math.ceil(xMin / xs) * xs; x <= xMax; x += xs) {
      const [px] = toPx(x, 0);
      ctx.beginPath(); ctx.moveTo(px, 0); ctx.lineTo(px, h); ctx.stroke();
      if (Math.abs(x) > 1e-9) ctx.fillText(Number(x.toFixed(2)).toString(), px + 3, Math.min(h - 6, Math.max(12, toPx(0, 0)[1] + 13)));
    }
    for (let y = Math.ceil(yMin / ys) * ys; y <= yMax; y += ys) {
      const [, py] = toPx(0, y);
      ctx.beginPath(); ctx.moveTo(0, py); ctx.lineTo(w, py); ctx.stroke();
      if (Math.abs(y) > 1e-9) ctx.fillText(Number(y.toFixed(2)).toString(), Math.min(w - 34, Math.max(4, toPx(0, 0)[0] + 5)), py - 4);
    }

    // Axes
    const [ax, ay] = toPx(0, 0);
    ctx.strokeStyle = axisCol;
    ctx.lineWidth = 1.4;
    if (ax >= 0 && ax <= w) { ctx.beginPath(); ctx.moveTo(ax, 0); ctx.lineTo(ax, h); ctx.stroke(); }
    if (ay >= 0 && ay <= h) { ctx.beginPath(); ctx.moveTo(0, ay); ctx.lineTo(w, ay); ctx.stroke(); }

    // Plot curves
    if (!plotData?.curves) return;
    for (const curve of plotData.curves) {
      ctx.save();
      ctx.strokeStyle = curve.color;
      ctx.lineWidth = 2.4;
      ctx.shadowColor = curve.color;
      ctx.shadowBlur = isLight ? 0 : 8;
      ctx.beginPath();
      let started = false;
      for (const pt of curve.points) {
        if (pt.y === null || !Number.isFinite(pt.y)) {
          started = false;
          continue;
        }
        const [px, py] = toPx(pt.x, pt.y);
        if (!started) { ctx.moveTo(px, py); started = true; }
        else ctx.lineTo(px, py);
      }
      ctx.stroke();
      ctx.restore();

      // Highlight roots
      ctx.fillStyle = curve.color;
      for (const r of curve.roots || []) {
        const [px, py] = toPx(r, 0);
        if (px >= 0 && px <= w && py >= 0 && py <= h) {
          ctx.beginPath(); ctx.arc(px, py, 3.6, 0, Math.PI * 2); ctx.fill();
        }
      }
    }
  }

  async function runPlot(autoY = true) {
    const errEl = $("graph-error");
    errEl.classList.add("hidden");
    const exprs = [$("graph-eq-1").value, $("graph-eq-2").value, $("graph-eq-3").value].filter((s) => s.trim());
    if (!exprs.length) { errEl.textContent = "Enter at least one expression."; errEl.classList.remove("hidden"); return; }
    const xMin = Number($("graph-xmin").value);
    const xMax = Number($("graph-xmax").value);
    try {
      const resp = await api.plot({
        expressions: exprs,
        x_min: xMin,
        x_max: xMax,
        samples: 280,
        angle_mode: $("graph-angle").value,
      });
      plotData = resp.data;
      graphBounds.xMin = plotData.x_min;
      graphBounds.xMax = plotData.x_max;
      if (autoY) {
        const allY = plotData.curves.flatMap((c) => c.points.map((p) => p.y).filter((v) => v !== null && Math.abs(v) < 1e4));
        if (allY.length) {
          allY.sort((a, b) => a - b);
          const lo = allY[Math.floor(allY.length * 0.03)];
          const hi = allY[Math.ceil(allY.length * 0.97) - 1];
          const pad = Math.max(1, (hi - lo) * 0.22);
          graphBounds.yMin = lo - pad;
          graphBounds.yMax = hi + pad;
        }
      }
      drawGraph();

      const pills = [];
      for (const c of plotData.curves) {
        if (c.roots?.length) pills.push(`<span class="insight-pill" style="border-color:${c.color}55">${esc(c.expression)} roots: ${c.roots.slice(0, 5).join(", ")}</span>`);
        if (c.y_intercept !== null) pills.push(`<span class="insight-pill">y(0) = ${c.y_intercept}</span>`);
      }
      $("graph-insights").innerHTML = pills.join("");
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  }

  function wireGraph() {
    $("btn-plot").addEventListener("click", () => runPlot(true));
    ["graph-eq-1", "graph-eq-2", "graph-eq-3"].forEach((id) => {
      $(id).addEventListener("keydown", (e) => { if (e.key === "Enter") runPlot(true); });
    });

    const presets = {
      waves: ["sin(x)", "0.5*cos(2x)", ""],
      poly: ["x^3 - 3x", "x", ""],
      decay: ["exp(-0.2*x)*sin(3x)", "exp(-0.2*x)", "-exp(-0.2*x)"],
      asym: ["tan(x)", "1/x", ""],
    };
    document.querySelectorAll("[data-gpreset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const p = presets[btn.dataset.gpreset];
        $("graph-eq-1").value = p[0];
        $("graph-eq-2").value = p[1];
        $("graph-eq-3").value = p[2];
        $("graph-xmin").value = btn.dataset.gpreset === "decay" ? "0" : "-10";
        $("graph-xmax").value = btn.dataset.gpreset === "decay" ? "14" : "10";
        runPlot(true);
      });
    });

    const zoom = (factor) => {
      const cx = (graphBounds.xMin + graphBounds.xMax) / 2;
      const hx = ((graphBounds.xMax - graphBounds.xMin) / 2) * factor;
      const cy = (graphBounds.yMin + graphBounds.yMax) / 2;
      const hy = ((graphBounds.yMax - graphBounds.yMin) / 2) * factor;
      $("graph-xmin").value = +(cx - hx).toFixed(2);
      $("graph-xmax").value = +(cx + hx).toFixed(2);
      graphBounds.yMin = cy - hy;
      graphBounds.yMax = cy + hy;
      runPlot(false);
    };
    $("graph-zoom-in").addEventListener("click", () => zoom(0.7));
    $("graph-zoom-out").addEventListener("click", () => zoom(1.4));
    $("graph-reset").addEventListener("click", () => {
      $("graph-xmin").value = "-10";
      $("graph-xmax").value = "10";
      runPlot(true);
    });

    const canvas = $("graph-canvas");
    const tip = $("graph-tooltip");
    canvas.addEventListener("mousedown", (e) => { isDragging = true; dragStart = { x: e.clientX, y: e.clientY, b: { ...graphBounds } }; });
    window.addEventListener("mouseup", () => {
      if (isDragging) {
        isDragging = false;
        $("graph-xmin").value = +graphBounds.xMin.toFixed(2);
        $("graph-xmax").value = +graphBounds.xMax.toFixed(2);
        runPlot(false);
      }
    });
    canvas.addEventListener("mousemove", (e) => {
      const rect = canvas.getBoundingClientRect();
      if (isDragging && dragStart) {
        const dx = ((e.clientX - dragStart.x) / rect.width) * (dragStart.b.xMax - dragStart.b.xMin);
        const dy = ((e.clientY - dragStart.y) / rect.height) * (dragStart.b.yMax - dragStart.b.yMin);
        graphBounds.xMin = dragStart.b.xMin - dx;
        graphBounds.xMax = dragStart.b.xMax - dx;
        graphBounds.yMin = dragStart.b.yMin + dy;
        graphBounds.yMax = dragStart.b.yMax + dy;
        drawGraph();
        return;
      }
      if (!plotData?.curves?.length) return;
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;
      const xVal = graphBounds.xMin + (mx / rect.width) * (graphBounds.xMax - graphBounds.xMin);
      const yVal = graphBounds.yMax - (my / rect.height) * (graphBounds.yMax - graphBounds.yMin);
      let best = null;
      for (const c of plotData.curves) {
        for (const p of c.points) {
          if (p.y === null) continue;
          const d = Math.hypot(p.x - xVal, p.y - yVal);
          if (!best || d < best.d) best = { d, x: p.x, y: p.y, expr: c.expression };
        }
      }
      if (best) {
        tip.textContent = `${best.expr}: (${best.x.toFixed(2)}, ${best.y.toFixed(2)})`;
        tip.style.left = `${Math.min(rect.width - 170, Math.max(6, mx + 12))}px`;
        tip.style.top = `${Math.max(6, my - 28)}px`;
        tip.classList.remove("hidden");
      }
    });
    canvas.addEventListener("mouseleave", () => tip.classList.add("hidden"));
    canvas.addEventListener("wheel", (e) => { e.preventDefault(); zoom(e.deltaY > 0 ? 1.18 : 0.85); }, { passive: false });
  }

  // -------------------------------------------------------------------------
  // 2. Calculus (Derivative, Integral w/ SVG area chart, Limit, Sum, Product)
  // -------------------------------------------------------------------------
  function renderIntegralSvg(samples) {
    if (!samples || samples.length < 2) return "";
    const W = 500, H = 140, pad = 18;
    const xs = samples.map((p) => p.x), ys = [...samples.map((p) => p.y), 0];
    const x0 = Math.min(...xs), x1 = Math.max(...xs);
    const y0 = Math.min(...ys), y1 = Math.max(...ys);
    const sx = (x) => pad + ((x - x0) / (x1 - x0 || 1)) * (W - pad * 2);
    const sy = (y) => H - pad - ((y - y0) / (y1 - y0 || 1)) * (H - pad * 2);
    const pathD = samples.map((p, i) => `${i === 0 ? "M" : "L"}${sx(p.x).toFixed(1)},${sy(p.y).toFixed(1)}`).join(" ");
    const areaD = `${pathD} L${sx(samples[samples.length - 1].x).toFixed(1)},${sy(0).toFixed(1)} L${sx(samples[0].x).toFixed(1)},${sy(0).toFixed(1)} Z`;
    return `<svg viewBox="0 0 ${W} ${H}">
      <line x1="${pad}" y1="${sy(0)}" x2="${W - pad}" y2="${sy(0)}" stroke="rgba(148,163,184,0.4)" stroke-width="1"/>
      <path d="${areaD}" fill="var(--accent)" fill-opacity="0.22"/>
      <path d="${pathD}" fill="none" stroke="var(--accent)" stroke-width="2.4"/>
    </svg>`;
  }

  async function runCalculus() {
    const errEl = $("calc-error");
    const chartWrap = $("calc-chart-wrap");
    errEl.classList.add("hidden");
    chartWrap.classList.add("hidden");
    const op = $("calc-op").value;
    try {
      const resp = await api.calculus({
        op,
        expression: $("calc-expr").value,
        x: Number($("calc-x").value),
        a: Number($("calc-a").value),
        b: Number($("calc-b").value),
        angle_mode: $("calc-angle").value,
      });
      const d = resp.data;
      if (op === "derivative") {
        $("calc-output").innerHTML = kvGrid([
          ["f(x₀)", d.f_x],
          ["f'(x₀)", d.first_derivative, "accent"],
          ["f''(x₀)", d.second_derivative, "teal"],
          ["Tangent Line", d.tangent_line],
        ]);
      } else if (op === "integral") {
        $("calc-output").innerHTML = kvGrid([
          [`∫[${d.a}, ${d.b}] f(x)dx`, d.value, "accent"],
          ["Est. Error", d.estimated_error],
        ]);
        chartWrap.innerHTML = renderIntegralSvg(d.samples);
        chartWrap.classList.remove("hidden");
      } else if (op === "limit") {
        $("calc-output").innerHTML = kvGrid([
          ["Left Limit", d.left_limit],
          ["Right Limit", d.right_limit],
          ["Limit", d.limit, d.exists ? "accent" : ""],
        ]);
      } else {
        $("calc-output").innerHTML = kvGrid([
          [op === "sum" ? `Σ[${d.a}..${d.b}]` : `Π[${d.a}..${d.b}]`, d.value, "accent"],
        ]);
      }
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  }

  function wireCalculus() {
    $("calc-op").addEventListener("change", () => {
      const op = $("calc-op").value;
      const isRange = op === "integral" || op === "sum" || op === "product";
      $("calc-x-wrap").classList.toggle("hidden", isRange);
      $("calc-a-wrap").classList.toggle("hidden", !isRange);
      $("calc-b-wrap").classList.toggle("hidden", !isRange);
    });
    $("btn-run-calculus").addEventListener("click", runCalculus);
  }

  // -------------------------------------------------------------------------
  // 3. Equations Solver
  // -------------------------------------------------------------------------
  function buildSys3() {
    const defaults = [[1, 1, 1, 6], [2, -1, 1, 3], [1, 2, -1, 2]];
    const html = [];
    for (let r = 0; r < 3; r++) {
      html.push(
        `<input id="l3-${r}0" type="number" step="any" value="${defaults[r][0]}"/><span>x+</span>`,
        `<input id="l3-${r}1" type="number" step="any" value="${defaults[r][1]}"/><span>y+</span>`,
        `<input id="l3-${r}2" type="number" step="any" value="${defaults[r][2]}"/><span>z=</span>`,
        `<input id="l3-b${r}" type="number" step="any" value="${defaults[r][3]}"/>`
      );
    }
    $("sys3-grid").innerHTML = html.join("");
  }

  async function runSolveEquation() {
    const errEl = $("eq-error");
    errEl.classList.add("hidden");
    try {
      let mode = eqMode;
      let params = {};
      if (eqMode === "quadratic") {
        params = { a: Number($("q-a").value), b: Number($("q-b").value), c: Number($("q-c").value) };
      } else if (eqMode === "cubic") {
        params = { a: Number($("c-a").value), b: Number($("c-b").value), c: Number($("c-c").value), d: Number($("c-d").value) };
      } else if (eqMode === "linear2") {
        mode = "linear_system";
        params = {
          matrix: [[Number($("l2-00").value), Number($("l2-01").value)], [Number($("l2-10").value), Number($("l2-11").value)]],
          rhs: [Number($("l2-b0").value), Number($("l2-b1").value)],
        };
      } else if (eqMode === "linear3") {
        mode = "linear_system";
        params = {
          matrix: [0, 1, 2].map((r) => [0, 1, 2].map((c) => Number($(`l3-${r}${c}`).value))),
          rhs: [0, 1, 2].map((r) => Number($(`l3-b${r}`).value)),
        };
      } else {
        params = { expression: $("rf-expr").value, a: Number($("rf-a").value), b: Number($("rf-b").value), angle_mode: "RAD" };
      }
      const d = (await api.solve(mode, params)).data;
      if (mode === "quadratic") {
        $("eq-output").innerHTML = kvGrid([
          ["Root x₁", d.roots[0], "accent"],
          ["Root x₂", d.roots[1] ?? "—", "accent"],
          ["Discriminant Δ", d.discriminant ?? "—"],
          ["Vertex", d.vertex ?? "—", "teal"],
          ["Nature", d.nature ?? "Linear"],
        ]);
      } else if (mode === "cubic") {
        $("eq-output").innerHTML = kvGrid(d.roots.map((r, i) => [`Root x${i + 1}`, r, "accent"]));
      } else if (mode === "linear_system") {
        $("eq-output").innerHTML = kvGrid([
          ...Object.entries(d.solution).map(([k, v]) => [k, v, "accent"]),
          ["Determinant", d.determinant, "teal"],
        ]);
      } else {
        $("eq-output").innerHTML = d.roots.length
          ? kvGrid(d.roots.map((r, i) => [`Root ${i + 1}`, r, "accent"]))
          : `<span class="kv-k">No real roots found in [${d.interval[0]}, ${d.interval[1]}].</span>`;
      }
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  }

  function wireEquations() {
    buildSys3();
    document.querySelectorAll("[data-eqmode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-eqmode]").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        eqMode = btn.dataset.eqmode;
        ["quadratic", "cubic", "linear2", "linear3", "root_find"].forEach((id) => {
          $(`eq-inputs-${id}`).classList.toggle("hidden", id !== eqMode);
        });
      });
    });
    $("btn-solve-eq").addEventListener("click", runSolveEquation);
  }

  // -------------------------------------------------------------------------
  // 4. Matrix Studio
  // -------------------------------------------------------------------------
  function renderMatrices(fill = "default") {
    for (const [id, tag] of [["matrix-a-grid", "ma"], ["matrix-b-grid", "mb"]]) {
      const el = $(id);
      el.style.gridTemplateColumns = `repeat(${matSize}, minmax(0, 1fr))`;
      const cells = [];
      for (let r = 0; r < matSize; r++) {
        for (let c = 0; c < matSize; c++) {
          let val = 0;
          if (fill === "id") val = r === c ? 1 : 0;
          else if (fill === "rand") val = Math.floor(Math.random() * 11) - 5;
          else if (fill === "clear") val = 0;
          else val = tag === "ma" ? (r * matSize + c + 1) : (r === c ? 2 : r + c);
          cells.push(`<input id="${tag}-${r}-${c}" type="number" step="any" value="${val}" />`);
        }
      }
      el.innerHTML = cells.join("");
    }
  }

  function readMatrix(tag) {
    return Array.from({ length: matSize }, (_, r) =>
      Array.from({ length: matSize }, (_, c) => Number($(`${tag}-${r}-${c}`).value || 0))
    );
  }

  function wireMatrices() {
    renderMatrices("default");
    document.querySelectorAll("[data-msize]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-msize]").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        matSize = Number(btn.dataset.msize);
        renderMatrices("default");
      });
    });
    $("mat-fill-id").addEventListener("click", () => renderMatrices("id"));
    $("mat-fill-rand").addEventListener("click", () => renderMatrices("rand"));
    $("mat-clear").addEventListener("click", () => renderMatrices("clear"));
    document.querySelectorAll("[data-mop]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const errEl = $("matrix-error");
        errEl.classList.add("hidden");
        try {
          const op = btn.dataset.mop;
          const resp = await api.matrix({ op, matrix_a: readMatrix("ma"), matrix_b: readMatrix("mb") });
          const d = resp.data;
          if (d.result_matrix) {
            const extra = d.rank !== undefined ? `<div style="text-align:center;color:var(--teal);font-size:0.76rem">Rank = ${d.rank}</div>` : "";
            $("matrix-output").innerHTML = matrixHtml(d.result_matrix) + extra;
          } else {
            $("matrix-output").innerHTML = kvGrid([[`${op}(A)`, d.value, "accent"]]);
          }
        } catch (err) {
          errEl.textContent = err.message;
          errEl.classList.remove("hidden");
        }
      });
    });
  }

  // -------------------------------------------------------------------------
  // 5. Statistics + SVG Histogram & Linear Regression Scatter Plot
  // -------------------------------------------------------------------------
  function renderHistogramSvg(bins) {
    if (!bins?.length) return "";
    const W = 500, H = 140, pad = 22;
    const maxC = Math.max(...bins.map((b) => b.count), 1);
    const bw = (W - pad * 2) / bins.length;
    return `<svg viewBox="0 0 ${W} ${H}">${bins
      .map((b, i) => {
        const bh = (b.count / maxC) * (H - pad * 2);
        const x = pad + i * bw + 3;
        const y = H - pad - bh;
        return `<rect x="${x}" y="${y}" width="${Math.max(4, bw - 6)}" height="${bh}" rx="4" fill="var(--accent)" fill-opacity="0.78"/>
          <text x="${x + (bw - 6) / 2}" y="${H - 6}" text-anchor="middle" fill="var(--text-dim)" font-size="9" font-family="JetBrains Mono, monospace">${esc(b.label)}</text>`;
      })
      .join("")}</svg>`;
  }

  function renderRegressionSvg(pts, slope, intercept) {
    const W = 500, H = 150, pad = 22;
    const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y);
    const x0 = Math.min(...xs), x1 = Math.max(...xs);
    const ly0 = slope * x0 + intercept, ly1 = slope * x1 + intercept;
    const y0 = Math.min(...ys, ly0), y1 = Math.max(...ys, ly1);
    const sx = (x) => pad + ((x - x0) / (x1 - x0 || 1)) * (W - pad * 2);
    const sy = (y) => H - pad - ((y - y0) / (y1 - y0 || 1)) * (H - pad * 2);
    return `<svg viewBox="0 0 ${W} ${H}">
      <line x1="${sx(x0)}" y1="${sy(ly0)}" x2="${sx(x1)}" y2="${sy(ly1)}" stroke="var(--teal)" stroke-width="2.2"/>
      ${pts.map((p) => `<circle cx="${sx(p.x)}" cy="${sy(p.y)}" r="4.5" fill="var(--accent)"/>`).join("")}
    </svg>`;
  }

  async function runStats() {
    const errEl = $("stats-error");
    const chartWrap = $("stats-chart-wrap");
    errEl.classList.add("hidden");
    try {
      const d = (await api.stats($("stats-input").value, statsMode)).data;
      if (statsMode === "regression") {
        $("stats-output").innerHTML = kvGrid([
          ["Equation", d.equation, "accent"],
          ["R²", d.r_squared, "teal"],
          ["Correlation r", d.r],
          ["Slope / Intercept", `${d.slope} / ${d.intercept}`],
        ]);
        chartWrap.innerHTML = renderRegressionSvg(d.points, d.slope, d.intercept);
        chartWrap.classList.remove("hidden");
      } else {
        $("stats-output").innerHTML = kvGrid([
          ["Count", d.count],
          ["Mean", d.mean, "accent"],
          ["Median", d.median, "teal"],
          ["Std Dev (s)", d.sample_stddev],
          ["Std Dev (σ)", d.pop_stddev],
          ["Min / Max", `${d.min} / ${d.max}`],
          ["Q1 / Q3 / IQR", `${d.q1} / ${d.q3} / ${d.iqr}`],
          ["Sum", d.sum],
        ]);
        chartWrap.innerHTML = renderHistogramSvg(d.histogram);
        chartWrap.classList.remove("hidden");
      }
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  }

  function wireStats() {
    document.querySelectorAll("[data-smode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-smode]").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        statsMode = btn.dataset.smode;
        $("stats-label").textContent = statsMode === "regression"
          ? "Pairs (x, y — one per line)"
          : "Dataset (comma, space, or newline separated)";
        $("stats-input").value = statsMode === "regression"
          ? "1, 2.1\n2, 3.9\n3, 6.2\n4, 7.8\n5, 10.3"
          : "12, 15, 18, 22, 22, 25, 29, 31, 35, 42";
        runStats();
      });
    });
    $("stats-sample-btn").addEventListener("click", () => {
      $("stats-input").value = statsMode === "regression"
        ? "0, 1.2\n1, 3.5\n2, 5.1\n3, 7.4\n4, 8.9\n5, 11.4"
        : "4, 8, 15, 16, 23, 42, 16, 19, 27, 31, 38";
      runStats();
    });
    $("btn-run-stats").addEventListener("click", runStats);
  }

  // -------------------------------------------------------------------------
  // 6. Complex Numbers (with Argand SVG) & Number Theory
  // -------------------------------------------------------------------------
  function renderPolarSvg(re, im) {
    const W = 240, H = 150, cx = W / 2, cy = H / 2;
    const mag = Math.hypot(re, im) || 1;
    const scale = 52 / mag;
    const px = cx + re * scale, py = cy - im * scale;
    return `<svg viewBox="0 0 ${W} ${H}">
      <line x1="20" y1="${cy}" x2="${W - 20}" y2="${cy}" stroke="rgba(148,163,184,0.35)"/>
      <line x1="${cx}" y1="10" x2="${cx}" y2="${H - 10}" stroke="rgba(148,163,184,0.35)"/>
      <circle cx="${cx}" cy="${cy}" r="52" fill="none" stroke="rgba(148,163,184,0.22)" stroke-dasharray="3 3"/>
      <line x1="${cx}" y1="${cy}" x2="${px}" y2="${py}" stroke="var(--accent)" stroke-width="2.6"/>
      <circle cx="${px}" cy="${py}" r="4.5" fill="var(--teal)"/>
    </svg>`;
  }

  function wireComplexAndNT() {
    document.querySelectorAll("[data-cxop]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        $("cx-error").classList.add("hidden");
        try {
          const d = (await api.complex({
            op: btn.dataset.cxop,
            re1: Number($("cx-re1").value),
            im1: Number($("cx-im1").value),
            re2: Number($("cx-re2").value),
            im2: Number($("cx-im2").value),
          })).data;
          $("cx-output").innerHTML = kvGrid([
            ["Result", d.cartesian, "accent"],
            ["Polar", d.polar, "teal"],
            ["|z|", d.magnitude],
            ["arg(z)", `${d.angle_deg}°`],
          ]);
          $("cx-polar-svg").innerHTML = renderPolarSvg(d.real, d.imag);
          $("cx-polar-svg").classList.remove("hidden");
        } catch (err) {
          $("cx-error").textContent = err.message;
          $("cx-error").classList.remove("hidden");
        }
      });
    });

    const runNT = async () => {
      $("cx-error").classList.add("hidden");
      try {
        const d = (await api.numberTheory($("nt-n").value, $("nt-m").value)).data;
        const rows = [
          ["Prime?", d.is_prime ? "YES" : "NO", d.is_prime ? "teal" : ""],
          ["Factors", d.factorization, "accent"],
          ["φ(n)", d.totient],
          ["Divisors", d.divisor_count ?? "—"],
        ];
        if (d.gcd !== null) rows.push(["GCD / LCM", `${d.gcd} / ${d.lcm}`]);
        if (d.fibonacci !== null) rows.push([`F(${d.n})`, d.fibonacci.length > 16 ? `${d.fibonacci.slice(0, 12)}…` : d.fibonacci]);
        $("nt-output").innerHTML = kvGrid(rows);
      } catch (err) {
        $("cx-error").textContent = err.message;
        $("cx-error").classList.remove("hidden");
      }
    };
    $("btn-run-nt").addEventListener("click", runNT);
  }

  // -------------------------------------------------------------------------
  // 7. Percentage Change & Date Difference
  // -------------------------------------------------------------------------
  function wirePercentAndDate() {
    const updatePct = () => {
      const a = Number($("pct-from").value);
      const b = Number($("pct-to").value);
      const diff = b - a;
      $("pct-diff").textContent = `${diff >= 0 ? "+" : ""}${+diff.toFixed(4)}`;
      $("pct-change").textContent = a !== 0 ? `${diff >= 0 ? "+" : ""}${+((diff / Math.abs(a)) * 100).toFixed(2)}%` : "—";
      $("pct-ratio").textContent = a !== 0 ? `${+(b / a).toFixed(3)}×` : "—";
    };
    const updateDate = () => {
      const s = new Date($("date-start").value);
      const e = new Date($("date-end").value);
      if (isNaN(s) || isNaN(e)) return;
      const days = Math.round((e - s) / 86400000);
      $("date-days").textContent = `${days}`;
      $("date-weeks").textContent = `${(days / 7).toFixed(1)}`;
      $("date-hours").textContent = `${(days * 24).toLocaleString()}`;
    };
    const today = new Date();
    const nextMonth = new Date(today.getTime() + 30 * 86400000);
    $("date-start").value = today.toISOString().slice(0, 10);
    $("date-end").value = nextMonth.toISOString().slice(0, 10);
    ["pct-from", "pct-to"].forEach((id) => $(id).addEventListener("input", updatePct));
    ["date-start", "date-end"].forEach((id) => $(id).addEventListener("change", updateDate));
    updatePct();
    updateDate();
  }

  // Wire Lab sub-tabs
  document.querySelectorAll("[data-lab]").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll("[data-lab]").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      const name = tab.dataset.lab;
      ["calculus", "equations", "matrix", "stats", "complex"].forEach((id) => {
        $(`lab-${id}`).classList.toggle("hidden", id !== name);
      });
    });
  });

  wireGraph();
  wireCalculus();
  wireEquations();
  wireMatrices();
  wireStats();
  wireComplexAndNT();
  wirePercentAndDate();

  window.addEventListener("resize", () => { if (plotData) drawGraph(); });

  return {
    onEnterGraph: () => { if (plotData) drawGraph(); else runPlot(true); },
    redrawGraph: drawGraph,
    onEnterSolver: () => { if (!$("calc-output").innerHTML && api.online) runCalculus(); },
  };
}
