"""Advanced computational modules: Graphing, Calculus, Equation Solving,
Linear Algebra (Matrices), Statistics & Regression, Number Theory, and Complex Math.

All expression-based operations reuse the safe recursive-descent parser in
``backend.engine`` (no ``eval`` or ``exec``).
"""

from __future__ import annotations

import cmath
import math
import re
from collections import Counter
from decimal import Decimal, localcontext
from typing import Any

from .engine import (
    CalculationError,
    evaluate_expression,
    format_decimal,
    normalize_expression,
    tokenize,
    _Parser,
)


def _eval_real(expr: str, x: float, angle_mode: str = "RAD") -> float:
    """Fast safe numeric evaluation of f(x) returning a Python float."""
    res = evaluate_expression(
        expr,
        angle_mode=angle_mode,
        precision=15,
        variables={"x": x},
    )
    return float(res["result"])


def _compile_expr_tokens(expr: str):
    """Normalize and tokenize once for fast repeated sampling (plots/integrals)."""
    norm = normalize_expression(expr)
    return tokenize(norm), norm


def _eval_compiled(tokens, var_name: str, var_val: float, angle_mode: str = "RAD") -> float | None:
    """Evaluate pre-tokenized expression at a variable value; returns None on domain errors."""
    try:
        dec_x = Decimal(str(var_val))
        with localcontext() as ctx:
            ctx.prec = 40
            val = _Parser(
                tokens,
                angle_mode=angle_mode,
                variables={var_name: dec_x},
            ).parse()
        f = float(val)
        if math.isnan(f) or math.isinf(f) or abs(f) > 1e12:
            return None
        return f
    except Exception:
        return None


def _fmt(v: float, digits: int = 8) -> float | str:
    if math.isnan(v):
        return "NaN"
    if math.isinf(v):
        return "Infinity" if v > 0 else "-Infinity"
    if abs(v) < 1e-12:
        return 0.0
    rounded = round(v, digits)
    return 0.0 if rounded == 0 else rounded


def _fmt_complex(z: complex, digits: int = 6) -> str:
    re_p = 0.0 if abs(z.real) < 1e-10 else round(z.real, digits)
    im_p = 0.0 if abs(z.imag) < 1e-10 else round(z.imag, digits)
    if im_p == 0:
        return f"{re_p:g}"
    if re_p == 0:
        return f"{im_p:g}i"
    sign = "+" if im_p > 0 else "−"
    return f"{re_p:g} {sign} {abs(im_p):g}i"


# ---------------------------------------------------------------------------
# 1. Multi-Curve Function Grapher
# ---------------------------------------------------------------------------

def plot_functions(
    *,
    expressions: list[str],
    x_min: float = -10.0,
    x_max: float = 10.0,
    samples: int = 240,
    angle_mode: str = "RAD",
) -> dict[str, Any]:
    """Sample multiple functions over [x_min, x_max] with discontinuity breaks and root detection."""
    if not expressions:
        raise CalculationError("Provide at least one expression to plot.", "INVALID_ARGS")
    if len(expressions) > 4:
        raise CalculationError("Maximum of 4 simultaneous curves supported.", "INVALID_ARGS")
    x_min = float(x_min)
    x_max = float(x_max)
    if not (math.isfinite(x_min) and math.isfinite(x_max)) or x_min >= x_max:
        raise CalculationError("x_min must be strictly less than x_max.", "INVALID_RANGE")
    samples = max(40, min(int(samples), 600))
    mode = str(angle_mode or "RAD").upper()
    if mode not in ("DEG", "RAD", "GRAD"):
        mode = "RAD"

    step = (x_max - x_min) / (samples - 1)
    xs = [x_min + i * step for i in range(samples)]
    curves: list[dict[str, Any]] = []

    palette = ["#ef4444", "#fb923c", "#f472b6", "#10b981"]

    for idx, raw in enumerate(expressions):
        expr = str(raw).strip()
        if not expr:
            continue
        tokens, norm = _compile_expr_tokens(expr)
        points: list[dict[str, float | None]] = []
        valid_ys: list[float] = []
        roots: list[float] = []
        extrema: list[dict[str, Any]] = []

        ys = [_eval_compiled(tokens, "x", x, mode) for x in xs]

        # Break lines cleanly across huge asymptote jumps (e.g. tan(x), 1/x)
        y_span_est = 100.0
        finite_ys = [y for y in ys if y is not None]
        if finite_ys:
            s_ys = sorted(finite_ys)
            p10 = s_ys[max(0, int(len(s_ys) * 0.1))]
            p90 = s_ys[min(len(s_ys) - 1, int(len(s_ys) * 0.9))]
            y_span_est = max(10.0, (p90 - p10) * 6.0)

        prev_y: float | None = None
        for i, (x, y) in enumerate(zip(xs, ys)):
            if y is not None and prev_y is not None and abs(y - prev_y) > y_span_est:
                points.append({"x": round(x, 6), "y": None})
            points.append({"x": round(x, 6), "y": None if y is None else round(y, 6)})
            if y is not None:
                valid_ys.append(y)
                # Sign-change root refinement (bisection)
                if prev_y is not None and abs(y - prev_y) <= y_span_est:
                    if prev_y == 0:
                        roots.append(round(xs[i - 1], 4))
                    elif (prev_y < 0 < y) or (prev_y > 0 > y):
                        lo, hi = xs[i - 1], x
                        flo = prev_y
                        for _ in range(18):
                            mid = 0.5 * (lo + hi)
                            fmid = _eval_compiled(tokens, "x", mid, mode)
                            if fmid is None:
                                break
                            if (flo < 0 < fmid) or (flo > 0 > fmid):
                                hi = mid
                            else:
                                lo, flo = mid, fmid
                        r = round(0.5 * (lo + hi), 4)
                        if not roots or abs(r - roots[-1]) > step * 0.5:
                            roots.append(r)
            prev_y = y

        # Detect local extrema
        for i in range(1, len(ys) - 1):
            y0, y1, y2 = ys[i - 1], ys[i], ys[i + 1]
            if y0 is None or y1 is None or y2 is None:
                continue
            if abs(y1 - y0) > y_span_est or abs(y2 - y1) > y_span_est:
                continue
            if y1 > y0 and y1 > y2:
                extrema.append({"type": "max", "x": round(xs[i], 4), "y": round(y1, 4)})
            elif y1 < y0 and y1 < y2:
                extrema.append({"type": "min", "x": round(xs[i], 4), "y": round(y1, 4)})

        y_int = _eval_compiled(tokens, "x", 0.0, mode) if (x_min <= 0 <= x_max) else None

        curves.append({
            "expression": expr,
            "normalized": norm,
            "color": palette[idx % len(palette)],
            "points": points,
            "y_min": round(min(valid_ys), 4) if valid_ys else None,
            "y_max": round(max(valid_ys), 4) if valid_ys else None,
            "y_intercept": round(y_int, 4) if y_int is not None else None,
            "roots": roots[:12],
            "extrema": extrema[:8],
        })

    if not curves:
        raise CalculationError("No valid expressions provided.", "INVALID_ARGS")

    return {
        "x_min": x_min,
        "x_max": x_max,
        "angle_mode": mode,
        "curves": curves,
    }


# ---------------------------------------------------------------------------
# 2. Calculus Engine (Derivative, Integral, Limit, Sum, Product)
# ---------------------------------------------------------------------------

def calculus_compute(
    *,
    op: str,
    expression: str,
    x: float = 0.0,
    a: float = 0.0,
    b: float = 1.0,
    angle_mode: str = "RAD",
) -> dict[str, Any]:
    """Perform numerical calculus operations with high accuracy."""
    op_l = str(op).lower().strip()
    mode = str(angle_mode or "RAD").upper()
    tokens, norm = _compile_expr_tokens(expression)

    def f(val: float) -> float:
        r = _eval_compiled(tokens, "x", val, mode)
        if r is None:
            raise CalculationError(f"Function is undefined at x = {val:g}.", "DOMAIN_ERROR")
        return r

    if op_l == "derivative":
        x0 = float(x)
        fx0 = f(x0)
        h = max(1e-5, abs(x0) * 1e-5)
        # 5-point central difference stencil for f'(x0)
        d1 = (-f(x0 + 2 * h) + 8 * f(x0 + h) - 8 * f(x0 - h) + f(x0 - 2 * h)) / (12 * h)
        # 5-point stencil for f''(x0)
        h2 = max(1e-4, abs(x0) * 1e-4)
        d2 = (-f(x0 + 2 * h2) + 16 * f(x0 + h2) - 30 * fx0 + 16 * f(x0 - h2) - f(x0 - 2 * h2)) / (12 * h2 * h2)
        intercept = fx0 - d1 * x0
        sign = "+" if intercept >= 0 else "−"
        return {
            "op": "derivative",
            "expression": expression,
            "x": x0,
            "f_x": _fmt(fx0, 10),
            "first_derivative": _fmt(d1, 8),
            "second_derivative": _fmt(d2, 6),
            "tangent_line": f"y = {_fmt(d1, 4)}x {sign} {abs(_fmt(intercept, 4))}",
        }

    if op_l == "integral":
        lo, hi = float(a), float(b)
        if not (math.isfinite(lo) and math.isfinite(hi)):
            raise CalculationError("Integration bounds must be finite.", "INVALID_RANGE")
        reverse = lo > hi
        if reverse:
            lo, hi = hi, lo
        if lo == hi:
            return {
                "op": "integral",
                "expression": expression,
                "a": float(a),
                "b": float(b),
                "value": 0.0,
                "estimated_error": 0.0,
                "samples": [{"x": lo, "y": _fmt(f(lo), 6)}],
            }

        def simpson(n: int) -> float:
            h = (hi - lo) / n
            total = f(lo) + f(hi)
            for i in range(1, n):
                total += (4.0 if i % 2 == 1 else 2.0) * f(lo + i * h)
            return total * h / 3.0

        s1 = simpson(100)
        s2 = simpson(200)
        err = abs(s2 - s1) / 15.0
        val = -s2 if reverse else s2

        # Curve sample points for shaded area visualization
        sample_n = 80
        step = (hi - lo) / (sample_n - 1)
        pts = [{"x": round(lo + i * step, 5), "y": round(f(lo + i * step), 5)} for i in range(sample_n)]
        return {
            "op": "integral",
            "expression": expression,
            "a": float(a),
            "b": float(b),
            "value": _fmt(val, 10),
            "estimated_error": _fmt(err, 12),
            "samples": pts,
        }

    if op_l == "limit":
        x0 = float(x)
        eps = 1e-6
        left_vals = [_eval_compiled(tokens, "x", x0 - eps * (10 ** (-k)), mode) for k in range(3)]
        right_vals = [_eval_compiled(tokens, "x", x0 + eps * (10 ** (-k)), mode) for k in range(3)]
        left_clean = [v for v in left_vals if v is not None]
        right_clean = [v for v in right_vals if v is not None]
        left = left_clean[-1] if left_clean else None
        right = right_clean[-1] if right_clean else None
        exists = (left is not None and right is not None and abs(left - right) < 1e-3)
        return {
            "op": "limit",
            "expression": expression,
            "x": x0,
            "left_limit": _fmt(left, 8) if left is not None else "undefined",
            "right_limit": _fmt(right, 8) if right is not None else "undefined",
            "limit": _fmt(0.5 * (left + right), 8) if exists else "Does not exist (jump/asymptote)",
            "exists": exists,
        }

    if op_l in ("sum", "product"):
        start = int(round(float(a)))
        end = int(round(float(b)))
        if start > end:
            raise CalculationError("Lower bound must be ≤ upper bound.", "INVALID_RANGE")
        if end - start > 10000:
            raise CalculationError("Range limited to 10,000 terms.", "OVERFLOW")
        total = 0.0 if op_l == "sum" else 1.0
        for k in range(start, end + 1):
            val = _eval_compiled(tokens, "x", float(k), mode)
            if val is None:
                raise CalculationError(f"Term undefined at k = {k}.", "DOMAIN_ERROR")
            if op_l == "sum":
                total += val
            else:
                total *= val
                if not math.isfinite(total):
                    raise CalculationError("Product overflows finite precision.", "OVERFLOW")
        return {
            "op": op_l,
            "expression": expression,
            "a": start,
            "b": end,
            "value": _fmt(total, 10),
        }

    raise CalculationError(f"Unknown calculus operation '{op}'.", "INVALID_OP")


# ---------------------------------------------------------------------------
# 3. Equation Solver (Quadratic, Cubic, 2x2 / 3x3 Linear, Nonlinear f(x)=0)
# ---------------------------------------------------------------------------

def solve_equation(mode: str, params: dict[str, Any]) -> dict[str, Any]:
    mode_l = str(mode).lower().strip()

    if mode_l == "quadratic":
        a = float(params.get("a", 1))
        b = float(params.get("b", 0))
        c = float(params.get("c", 0))
        if a == 0:
            if b == 0:
                raise CalculationError("Coefficient 'a' and 'b' cannot both be zero.", "INVALID_ARGS")
            root = -c / b
            return {"mode": "quadratic", "kind": "linear", "roots": [_fmt(root, 8)], "discriminant": None}
        disc = b * b - 4 * a * c
        sqrt_d = cmath.sqrt(disc)
        r1 = (-b + sqrt_d) / (2 * a)
        r2 = (-b - sqrt_d) / (2 * a)
        vx = -b / (2 * a)
        vy = a * vx * vx + b * vx + c
        return {
            "mode": "quadratic",
            "equation": f"{a:g}x² + {b:g}x + {c:g} = 0",
            "discriminant": _fmt(disc, 8),
            "nature": "Two distinct real roots" if disc > 0 else ("One repeated real root" if disc == 0 else "Two complex conjugate roots"),
            "roots": [_fmt_complex(r1), _fmt_complex(r2)],
            "vertex": f"({_fmt(vx, 4)}, {_fmt(vy, 4)})",
            "axis_of_symmetry": f"x = {_fmt(vx, 4)}",
        }

    if mode_l == "cubic":
        a = float(params.get("a", 1))
        b = float(params.get("b", 0))
        c = float(params.get("c", 0))
        d = float(params.get("d", 0))
        if a == 0:
            return solve_equation("quadratic", {"a": b, "b": c, "c": d})
        # Depressed cubic t^3 + p t + q = 0 where x = t - b/(3a)
        b1, c1, d1 = b / a, c / a, d / a
        p = c1 - b1 * b1 / 3.0
        q = (2 * b1 ** 3) / 27.0 - (b1 * c1) / 3.0 + d1
        disc = (q / 2.0) ** 2 + (p / 3.0) ** 3
        sqrt_d = cmath.sqrt(disc)
        u_cube = -q / 2.0 + sqrt_d
        u = u_cube ** (1 / 3) if abs(u_cube) > 0 else 0j
        if abs(u) < 1e-12:
            v = (-q / 2.0 - sqrt_d) ** (1 / 3)
        else:
            v = -p / (3.0 * u)
        omega = complex(-0.5, math.sqrt(3) / 2.0)
        shift = b1 / 3.0
        roots = [
            u + v - shift,
            u * omega + v * (omega ** 2) - shift,
            u * (omega ** 2) + v * omega - shift,
        ]
        # Polish real roots with Newton steps for extra accuracy
        polished = []
        for r in roots:
            z = r
            for _ in range(10):
                fv = ((a * z + b) * z + c) * z + d
                dfv = (3 * a * z + 2 * b) * z + c
                if abs(dfv) < 1e-14:
                    break
                z -= fv / dfv
            polished.append(_fmt_complex(z))
        return {
            "mode": "cubic",
            "equation": f"{a:g}x³ + {b:g}x² + {c:g}x + {d:g} = 0",
            "roots": polished,
        }

    if mode_l == "linear_system":
        matrix = params.get("matrix")
        rhs = params.get("rhs")
        if not isinstance(matrix, list) or not isinstance(rhs, list) or len(matrix) != len(rhs):
            raise CalculationError("Provide matching square matrix and RHS vector.", "INVALID_ARGS")
        n = len(matrix)
        if n not in (2, 3, 4):
            raise CalculationError("Linear system supports 2×2, 3×3, or 4×4 systems.", "INVALID_ARGS")
        aug = [[float(v) for v in row] + [float(rhs[i])] for i, row in enumerate(matrix)]
        det = _matrix_det([[float(v) for v in row] for row in matrix])
        if abs(det) < 1e-12:
            raise CalculationError("System is singular (determinant ≈ 0): no unique solution.", "SINGULAR_MATRIX")
        # Gaussian elimination with partial pivoting
        for col in range(n):
            piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
            aug[col], aug[piv] = aug[piv], aug[col]
            pv = aug[col][col]
            for j in range(col, n + 1):
                aug[col][j] /= pv
            for r in range(n):
                if r != col:
                    factor = aug[r][col]
                    for j in range(col, n + 1):
                        aug[r][j] -= factor * aug[col][j]
        names = ["x", "y", "z", "w"][:n]
        solution = {names[i]: _fmt(aug[i][n], 8) for i in range(n)}
        return {
            "mode": "linear_system",
            "determinant": _fmt(det, 8),
            "solution": solution,
        }

    if mode_l == "root_find":
        expr = str(params.get("expression", "")).strip()
        a = float(params.get("a", -10))
        b = float(params.get("b", 10))
        angle_mode = str(params.get("angle_mode", "RAD")).upper()
        if a >= b:
            raise CalculationError("Lower bound 'a' must be less than 'b'.", "INVALID_RANGE")
        tokens, _ = _compile_expr_tokens(expr)
        steps = 400
        dx = (b - a) / steps
        roots: list[float] = []
        prev_x = a
        prev_y = _eval_compiled(tokens, "x", prev_x, angle_mode)
        for i in range(1, steps + 1):
            cur_x = a + i * dx
            cur_y = _eval_compiled(tokens, "x", cur_x, angle_mode)
            if prev_y is not None and cur_y is not None:
                if abs(cur_y) < 1e-10:
                    r = round(cur_x, 7)
                    if not roots or abs(r - roots[-1]) > 1e-4:
                        roots.append(r)
                elif (prev_y < 0 < cur_y) or (prev_y > 0 > cur_y):
                    lo, hi = prev_x, cur_x
                    flo = prev_y
                    for _ in range(40):
                        mid = 0.5 * (lo + hi)
                        fmid = _eval_compiled(tokens, "x", mid, angle_mode)
                        if fmid is None:
                            break
                        if abs(fmid) < 1e-12:
                            lo = hi = mid
                            break
                        if (flo < 0 < fmid) or (flo > 0 > fmid):
                            hi = mid
                        else:
                            lo, flo = mid, fmid
                    r = round(0.5 * (lo + hi), 7)
                    if not roots or abs(r - roots[-1]) > 1e-4:
                        roots.append(r)
            prev_x, prev_y = cur_x, cur_y
        return {
            "mode": "root_find",
            "expression": expr,
            "interval": [a, b],
            "roots": roots[:20],
        }

    raise CalculationError(f"Unknown solver mode '{mode}'.", "INVALID_MODE")


# ---------------------------------------------------------------------------
# 4. Matrix & Linear Algebra
# ---------------------------------------------------------------------------

def _validate_matrix(mat: Any, name: str) -> list[list[float]]:
    if not isinstance(mat, list) or not mat or not all(isinstance(r, list) and r for r in mat):
        raise CalculationError(f"Matrix {name} must be a non-empty 2D array.", "INVALID_MATRIX")
    cols = len(mat[0])
    if any(len(r) != cols for r in mat):
        raise CalculationError(f"Matrix {name} rows must have equal length.", "INVALID_MATRIX")
    if len(mat) > 5 or cols > 5:
        raise CalculationError("Matrix dimensions supported up to 5×5.", "INVALID_MATRIX")
    return [[float(v) for v in r] for r in mat]


def _matrix_det(m: list[list[float]]) -> float:
    n = len(m)
    a = [row[:] for row in m]
    det = 1.0
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(a[r][i]))
        if abs(a[piv][i]) < 1e-13:
            return 0.0
        if piv != i:
            a[i], a[piv] = a[piv], a[i]
            det = -det
        det *= a[i][i]
        for r in range(i + 1, n):
            factor = a[r][i] / a[i][i]
            for c in range(i, n):
                a[r][c] -= factor * a[i][c]
    return det


def _matrix_rref(m: list[list[float]]) -> tuple[list[list[float]], int]:
    a = [row[:] for row in m]
    rows, cols = len(a), len(a[0])
    r = 0
    for c in range(cols):
        if r >= rows:
            break
        piv = max(range(r, rows), key=lambda i: abs(a[i][c]))
        if abs(a[piv][c]) < 1e-12:
            continue
        a[r], a[piv] = a[piv], a[r]
        pv = a[r][c]
        a[r] = [v / pv for v in a[r]]
        for i in range(rows):
            if i != r:
                f = a[i][c]
                a[i] = [a[i][j] - f * a[r][j] for j in range(cols)]
        r += 1
    return [[_fmt(v, 6) for v in row] for row in a], r


def _matrix_inverse(m: list[list[float]]) -> list[list[float]]:
    n = len(m)
    aug = [m[i][:] + [1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) < 1e-12:
            raise CalculationError("Matrix is singular and cannot be inverted.", "SINGULAR_MATRIX")
        aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        aug[col] = [v / pv for v in aug[col]]
        for r in range(n):
            if r != col:
                factor = aug[r][col]
                aug[r] = [aug[r][j] - factor * aug[col][j] for j in range(2 * n)]
    return [[_fmt(v, 6) for v in row[n:]] for row in aug]


def matrix_compute(
    *,
    op: str,
    matrix_a: Any,
    matrix_b: Any = None,
    scalar: float = 1.0,
) -> dict[str, Any]:
    op_l = str(op).lower().strip()
    a = _validate_matrix(matrix_a, "A")
    ra, ca = len(a), len(a[0])

    if op_l in ("add", "sub"):
        b = _validate_matrix(matrix_b, "B")
        if (ra, ca) != (len(b), len(b[0])):
            raise CalculationError("Matrices must have identical dimensions.", "DIMENSION_MISMATCH")
        sign = 1.0 if op_l == "add" else -1.0
        res = [[_fmt(a[i][j] + sign * b[i][j], 6) for j in range(ca)] for i in range(ra)]
        return {"op": op_l, "result_matrix": res}

    if op_l == "mul":
        b = _validate_matrix(matrix_b, "B")
        rb, cb = len(b), len(b[0])
        if ca != rb:
            raise CalculationError(f"Cannot multiply {ra}×{ca} by {rb}×{cb}.", "DIMENSION_MISMATCH")
        res = [
            [_fmt(sum(a[i][k] * b[k][j] for k in range(ca)), 6) for j in range(cb)]
            for i in range(ra)
        ]
        return {"op": "mul", "result_matrix": res}

    if op_l == "scalar":
        s = float(scalar)
        res = [[_fmt(v * s, 6) for v in row] for row in a]
        return {"op": "scalar", "scalar": s, "result_matrix": res}

    if op_l == "transpose":
        res = [[_fmt(a[i][j], 6) for i in range(ra)] for j in range(ca)]
        return {"op": "transpose", "result_matrix": res}

    if op_l == "det":
        if ra != ca:
            raise CalculationError("Determinant requires a square matrix.", "DIMENSION_MISMATCH")
        return {"op": "det", "value": _fmt(_matrix_det(a), 8)}

    if op_l == "trace":
        if ra != ca:
            raise CalculationError("Trace requires a square matrix.", "DIMENSION_MISMATCH")
        return {"op": "trace", "value": _fmt(sum(a[i][i] for i in range(ra)), 8)}

    if op_l == "inverse":
        if ra != ca:
            raise CalculationError("Inverse requires a square matrix.", "DIMENSION_MISMATCH")
        return {"op": "inverse", "result_matrix": _matrix_inverse(a)}

    if op_l in ("rref", "rank"):
        rref, rank = _matrix_rref(a)
        return {"op": op_l, "rank": rank, "result_matrix": rref}

    raise CalculationError(f"Unknown matrix operation '{op}'.", "INVALID_OP")


# ---------------------------------------------------------------------------
# 5. Statistics & Linear Regression
# ---------------------------------------------------------------------------

def stats_compute(raw_data: str, *, mode: str = "descriptive") -> dict[str, Any]:
    text = str(raw_data or "").strip()
    if not text:
        raise CalculationError("Enter numeric data values separated by commas, spaces, or newlines.", "EMPTY_DATA")

    if mode == "regression":
        lines = [ln.strip() for ln in re.split(r"[\n;]+", text) if ln.strip()]
        pairs: list[tuple[float, float]] = []
        for ln in lines:
            parts = [p for p in re.split(r"[,\s]+", ln) if p]
            if len(parts) != 2:
                raise CalculationError(f"Expected 'x, y' pair on line '{ln}'.", "INVALID_DATA")
            pairs.append((float(parts[0]), float(parts[1])))
        if len(pairs) < 2:
            raise CalculationError("Need at least 2 (x, y) pairs for linear regression.", "INVALID_DATA")
        n = len(pairs)
        xs = [p[0] for p in pairs]
        ys = [p[1] for p in pairs]
        mx = sum(xs) / n
        my = sum(ys) / n
        sxx = sum((x - mx) ** 2 for x in xs)
        if sxx == 0:
            raise CalculationError("All x values are identical; regression slope is undefined.", "DOMAIN_ERROR")
        sxy = sum((x - mx) * (y - my) for x, y in pairs)
        syy = sum((y - my) ** 2 for y in ys)
        slope = sxy / sxx
        intercept = my - slope * mx
        r = (sxy / math.sqrt(sxx * syy)) if syy > 0 else 1.0
        r2 = r * r
        sign = "+" if intercept >= 0 else "−"
        return {
            "mode": "regression",
            "n": n,
            "slope": _fmt(slope, 6),
            "intercept": _fmt(intercept, 6),
            "r": _fmt(r, 6),
            "r_squared": _fmt(r2, 6),
            "equation": f"y = {_fmt(slope, 4)}x {sign} {abs(_fmt(intercept, 4))}",
            "points": [{"x": x, "y": y} for x, y in pairs],
        }

    # Descriptive statistics
    nums_raw = [t for t in re.split(r"[,\s;]+", text) if t]
    try:
        nums = [float(t) for t in nums_raw]
    except ValueError as exc:
        raise CalculationError("Data must contain only valid numbers.", "INVALID_DATA") from exc
    if not nums:
        raise CalculationError("No numbers found in input.", "EMPTY_DATA")

    n = len(nums)
    s = sorted(nums)
    total = sum(s)
    mean = total / n
    median = s[n // 2] if n % 2 == 1 else (s[n // 2 - 1] + s[n // 2]) / 2.0

    counts = Counter(s)
    max_freq = max(counts.values())
    modes = [k for k, v in counts.items() if v == max_freq] if max_freq > 1 else []

    pop_var = sum((x - mean) ** 2 for x in s) / n
    sample_var = sum((x - mean) ** 2 for x in s) / (n - 1) if n > 1 else 0.0

    def percentile(p: float) -> float:
        idx = (p / 100.0) * (n - 1)
        lo = int(math.floor(idx))
        hi = int(math.ceil(idx))
        if lo == hi:
            return s[lo]
        return s[lo] + (s[hi] - s[lo]) * (idx - lo)

    q1, q3 = percentile(25), percentile(75)
    geom_mean = (math.exp(sum(math.log(x) for x in s) / n)) if all(x > 0 for x in s) else None
    harm_mean = (n / sum(1.0 / x for x in s)) if all(x != 0 for x in s) else None

    # Build histogram bins (6–10 bins)
    lo_v, hi_v = s[0], s[-1]
    bins_n = min(10, max(5, int(math.ceil(math.sqrt(n)))))
    histogram = []
    if lo_v == hi_v:
        histogram.append({"label": f"{lo_v:g}", "count": n})
    else:
        w = (hi_v - lo_v) / bins_n
        counts_bin = [0] * bins_n
        for v in s:
            bi = min(bins_n - 1, int((v - lo_v) / w))
            counts_bin[bi] += 1
        for i in range(bins_n):
            b0 = lo_v + i * w
            b1 = b0 + w
            histogram.append({"label": f"{b0:g}–{b1:g}", "count": counts_bin[i]})

    return {
        "mode": "descriptive",
        "count": n,
        "sum": _fmt(total, 8),
        "mean": _fmt(mean, 8),
        "median": _fmt(median, 8),
        "modes": modes[:5],
        "min": _fmt(s[0], 8),
        "max": _fmt(s[-1], 8),
        "range": _fmt(s[-1] - s[0], 8),
        "pop_variance": _fmt(pop_var, 8),
        "pop_stddev": _fmt(math.sqrt(pop_var), 8),
        "sample_variance": _fmt(sample_var, 8),
        "sample_stddev": _fmt(math.sqrt(sample_var), 8),
        "q1": _fmt(q1, 8),
        "q3": _fmt(q3, 8),
        "iqr": _fmt(q3 - q1, 8),
        "geometric_mean": _fmt(geom_mean, 8) if geom_mean is not None else "N/A",
        "harmonic_mean": _fmt(harm_mean, 8) if harm_mean is not None else "N/A",
        "histogram": histogram,
    }


# ---------------------------------------------------------------------------
# 6. Number Theory & Complex Numbers
# ---------------------------------------------------------------------------

def _is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n in (2, 3):
        return True
    if n % 2 == 0 or n % 3 == 0:
        return False
    i = 5
    while i * i <= n:
        if n % i == 0 or n % (i + 2) == 0:
            return False
        i += 6
    return True


def _factorize(n: int) -> list[tuple[int, int]]:
    factors: list[tuple[int, int]] = []
    d = 2
    while d * d <= n:
        exp = 0
        while n % d == 0:
            n //= d
            exp += 1
        if exp:
            factors.append((d, exp))
        d = 3 if d == 2 else d + 2
    if n > 1:
        factors.append((n, 1))
    return factors


def number_theory_compute(n_raw: Any, m_raw: Any = None) -> dict[str, Any]:
    try:
        n = int(str(n_raw).strip())
    except ValueError as exc:
        raise CalculationError("Enter a valid integer for n.", "INVALID_INTEGER") from exc
    if n < 0 or n > 10**12:
        raise CalculationError("n must be between 0 and 1,000,000,000,000.", "OVERFLOW")

    prime = _is_prime(n)
    factors = _factorize(n) if n >= 2 else []
    factor_str = " × ".join(f"{p}^{e}" if e > 1 else str(p) for p, e in factors) if factors else str(n)

    # Divisors (only enumerate cleanly for reasonable n)
    divisors: list[int] = []
    if 1 <= n <= 10**7:
        for i in range(1, int(math.isqrt(n)) + 1):
            if n % i == 0:
                divisors.append(i)
                if i != n // i:
                    divisors.append(n // i)
        divisors.sort()

    # Euler's totient φ(n)
    phi = n
    if n >= 1:
        for p, _ in factors:
            phi -= phi // p

    # Fibonacci F(n) for modest n
    fib = None
    if n <= 200:
        a, b = 0, 1
        for _ in range(n):
            a, b = b, a + b
        fib = str(a)

    # Optional GCD / LCM with m
    gcd_val = lcm_val = None
    if m_raw is not None and str(m_raw).strip() != "":
        m = int(str(m_raw).strip())
        gcd_val = math.gcd(n, m)
        lcm_val = math.lcm(n, m) if (n != 0 and m != 0) else 0

    return {
        "n": n,
        "is_prime": prime,
        "factorization": factor_str,
        "factors": [{"prime": p, "exp": e} for p, e in factors],
        "divisor_count": len(divisors) if divisors else None,
        "divisors": divisors[:60],
        "totient": phi,
        "fibonacci": fib,
        "gcd": gcd_val,
        "lcm": lcm_val,
    }


def complex_compute(
    *,
    op: str,
    re1: float,
    im1: float,
    re2: float = 0.0,
    im2: float = 0.0,
    power: float = 2.0,
) -> dict[str, Any]:
    z1 = complex(float(re1), float(im1))
    z2 = complex(float(re2), float(im2))
    op_l = str(op).lower().strip()

    if op_l == "add":
        res = z1 + z2
    elif op_l == "sub":
        res = z1 - z2
    elif op_l == "mul":
        res = z1 * z2
    elif op_l == "div":
        if abs(z2) == 0:
            raise CalculationError("Cannot divide by complex zero (0 + 0i).", "DIVISION_BY_ZERO")
        res = z1 / z2
    elif op_l == "conj":
        res = z1.conjugate()
    elif op_l == "pow":
        res = z1 ** float(power)
    elif op_l == "sqrt":
        res = cmath.sqrt(z1)
    elif op_l == "exp":
        res = cmath.exp(z1)
    else:
        raise CalculationError(f"Unknown complex operation '{op}'.", "INVALID_OP")

    mag = abs(res)
    phase_rad = cmath.phase(res)
    phase_deg = math.degrees(phase_rad)

    return {
        "op": op_l,
        "real": _fmt(res.real, 8),
        "imag": _fmt(res.imag, 8),
        "cartesian": _fmt_complex(res, 6),
        "magnitude": _fmt(mag, 6),
        "angle_deg": _fmt(phase_deg, 4),
        "angle_rad": _fmt(phase_rad, 6),
        "polar": f"{_fmt(mag, 4)} ∠ {_fmt(phase_deg, 2)}°",
    }
