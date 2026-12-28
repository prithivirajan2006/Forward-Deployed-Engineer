"""Unit and HTTP integration tests for the advanced computational studio."""

from __future__ import annotations

import json
import math
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from backend.advanced import (
    calculus_compute,
    complex_compute,
    matrix_compute,
    number_theory_compute,
    plot_functions,
    solve_equation,
    stats_compute,
)
from backend.config import Settings
from backend.engine import CalculationError, convert_unit, evaluate_expression
from backend.server import create_server


class TestAdvancedModules(unittest.TestCase):
    def test_plot_roots_and_asymptotes(self) -> None:
        res = plot_functions(expressions=["x^2 - 4", "tan(x)"], x_min=-5, x_max=5, samples=200)
        self.assertEqual(len(res["curves"]), 2)
        quad = res["curves"][0]
        self.assertEqual(quad["y_intercept"], -4.0)
        # Expect roots near -2 and +2
        self.assertTrue(any(abs(r + 2.0) < 0.02 for r in quad["roots"]))
        self.assertTrue(any(abs(r - 2.0) < 0.02 for r in quad["roots"]))
        # Asymptotes produce null break points
        tan_curve = res["curves"][1]
        self.assertTrue(any(p["y"] is None for p in tan_curve["points"]))

    def test_calculus_operations(self) -> None:
        d = calculus_compute(op="derivative", expression="x^3 - 2*x + 1", x=2.0)
        self.assertAlmostEqual(d["f_x"], 5.0, places=6)
        self.assertAlmostEqual(d["first_derivative"], 10.0, places=5)
        self.assertAlmostEqual(d["second_derivative"], 12.0, places=3)

        integ = calculus_compute(op="integral", expression="x^2", a=0, b=3)
        self.assertAlmostEqual(integ["value"], 9.0, places=5)

        lim = calculus_compute(op="limit", expression="(x^2 - 1)/(x - 1)", x=1.0)
        self.assertTrue(lim["exists"])
        self.assertAlmostEqual(lim["limit"], 2.0, places=3)

        s = calculus_compute(op="sum", expression="x", a=1, b=100)
        self.assertEqual(s["value"], 5050.0)

        p = calculus_compute(op="product", expression="x", a=1, b=6)
        self.assertEqual(p["value"], 720.0)

    def test_equation_solvers(self) -> None:
        q = solve_equation("quadratic", {"a": 1, "b": -5, "c": 6})
        self.assertEqual(q["roots"], ["3", "2"])

        qc = solve_equation("quadratic", {"a": 1, "b": 0, "c": 1})
        self.assertIn("i", qc["roots"][0])

        cub = solve_equation("cubic", {"a": 1, "b": -6, "c": 11, "d": -6})
        numeric_roots = sorted(float(r) for r in cub["roots"])
        self.assertAlmostEqual(numeric_roots[0], 1.0, places=5)
        self.assertAlmostEqual(numeric_roots[1], 2.0, places=5)
        self.assertAlmostEqual(numeric_roots[2], 3.0, places=5)

        lin = solve_equation("linear_system", {"matrix": [[2, 3], [5, -1]], "rhs": [13, 7]})
        self.assertAlmostEqual(lin["solution"]["x"], 2.0, places=6)
        self.assertAlmostEqual(lin["solution"]["y"], 3.0, places=6)

        with self.assertRaises(CalculationError):
            solve_equation("linear_system", {"matrix": [[1, 2], [2, 4]], "rhs": [3, 6]})

        rf = solve_equation("root_find", {"expression": "cos(x) - x", "a": 0, "b": 2})
        self.assertEqual(len(rf["roots"]), 1)
        self.assertAlmostEqual(rf["roots"][0], 0.7390851, places=5)

    def test_matrix_operations(self) -> None:
        a = [[1, 2], [3, 4]]
        b = [[5, 6], [7, 8]]
        self.assertEqual(matrix_compute(op="add", matrix_a=a, matrix_b=b)["result_matrix"], [[6.0, 8.0], [10.0, 12.0]])
        self.assertEqual(matrix_compute(op="mul", matrix_a=a, matrix_b=b)["result_matrix"], [[19.0, 22.0], [43.0, 50.0]])
        self.assertAlmostEqual(matrix_compute(op="det", matrix_a=a)["value"], -2.0, places=6)
        self.assertEqual(matrix_compute(op="trace", matrix_a=a)["value"], 5.0)
        self.assertEqual(matrix_compute(op="transpose", matrix_a=a)["result_matrix"], [[1.0, 3.0], [2.0, 4.0]])
        inv = matrix_compute(op="inverse", matrix_a=a)["result_matrix"]
        self.assertEqual(inv, [[-2.0, 1.0], [1.5, -0.5]])
        rref = matrix_compute(op="rref", matrix_a=[[1, 2], [2, 4]])
        self.assertEqual(rref["rank"], 1)

    def test_stats_and_regression(self) -> None:
        st = stats_compute("10, 20, 30, 40, 50")
        self.assertEqual(st["mean"], 30.0)
        self.assertEqual(st["median"], 30.0)
        self.assertEqual(st["sum"], 150.0)
        self.assertTrue(len(st["histogram"]) >= 5)

        reg = stats_compute("1, 3\n2, 5\n3, 7\n4, 9", mode="regression")
        self.assertAlmostEqual(reg["slope"], 2.0, places=6)
        self.assertAlmostEqual(reg["intercept"], 1.0, places=6)
        self.assertAlmostEqual(reg["r_squared"], 1.0, places=6)

    def test_number_theory_and_complex(self) -> None:
        nt = number_theory_compute(360, 48)
        self.assertFalse(nt["is_prime"])
        self.assertEqual(nt["factorization"], "2^3 × 3^2 × 5")
        self.assertEqual(nt["totient"], 96)
        self.assertEqual(nt["gcd"], 24)
        self.assertEqual(nt["lcm"], 720)
        self.assertEqual(number_theory_compute(10)["fibonacci"], "55")
        self.assertTrue(number_theory_compute(97)["is_prime"])

        cx = complex_compute(op="mul", re1=3, im1=4, re2=1, im2=-2)
        self.assertEqual(cx["real"], 11.0)
        self.assertEqual(cx["imag"], -2.0)
        mag = complex_compute(op="conj", re1=3, im1=4)
        self.assertEqual(mag["magnitude"], 5.0)
        with self.assertRaises(CalculationError):
            complex_compute(op="div", re1=1, im1=1, re2=0, im2=0)

    def test_new_engine_constants_functions_and_units(self) -> None:
        self.assertEqual(evaluate_expression("gcd(24, 36)")["result"], "12")
        self.assertEqual(evaluate_expression("lcm(6, 8)")["result"], "24")
        self.assertEqual(evaluate_expression("hypot(3, 4)")["result"], "5")
        self.assertEqual(evaluate_expression("g0")["result"], "9.80665")
        self.assertEqual(convert_unit(category="pressure", value="1", from_unit="atm", to_unit="kPa")["result"], "101.325")
        self.assertEqual(convert_unit(category="energy", value="1", from_unit="kcal", to_unit="J")["result"], "4184")
        self.assertEqual(convert_unit(category="angle", value="180", from_unit="deg", to_unit="rad")["result"][:7], "3.14159")


class TestAdvancedAPI(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        settings = Settings("127.0.0.1", 0, Path(self._tmpdir.name) / "adv.db", 65536, 512, 50, 50, "CRITICAL", "*")
        self.server = create_server(settings, host="127.0.0.1", port=0)
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self._thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.server.store.close()
        self._thread.join(timeout=2)
        self._tmpdir.cleanup()

    def _post(self, path: str, body: dict) -> tuple[int, dict]:
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(body).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with self._opener.open(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_all_advanced_endpoints(self) -> None:
        s, p = self._post("/api/advanced/plot", {"expressions": ["sin(x)"], "x_min": -3, "x_max": 3})
        self.assertEqual(s, 200)
        self.assertTrue(p["ok"])

        s, c = self._post("/api/advanced/calculus", {"op": "integral", "expression": "x", "a": 0, "b": 4})
        self.assertEqual(s, 200)
        self.assertAlmostEqual(c["data"]["value"], 8.0, places=5)

        s, q = self._post("/api/advanced/solve", {"mode": "quadratic", "params": {"a": 1, "b": -3, "c": 2}})
        self.assertEqual(s, 200)
        self.assertEqual(q["data"]["roots"], ["2", "1"])

        s, m = self._post("/api/advanced/matrix", {"op": "det", "matrix_a": [[3, 1], [2, 4]]})
        self.assertEqual(s, 200)
        self.assertAlmostEqual(m["data"]["value"], 10.0, places=6)

        s, st = self._post("/api/advanced/stats", {"data": "2, 4, 6, 8", "mode": "descriptive"})
        self.assertEqual(s, 200)
        self.assertEqual(st["data"]["mean"], 5.0)

        s, nt = self._post("/api/advanced/number-theory", {"n": 28, "m": 12})
        self.assertEqual(s, 200)
        self.assertEqual(nt["data"]["gcd"], 4)

        s, cx = self._post("/api/advanced/complex", {"op": "add", "re1": 2, "im1": 3, "re2": 1, "im2": -1})
        self.assertEqual(s, 200)
        self.assertEqual(cx["data"]["cartesian"], "3 + 2i")

        # Verify aurora theme persists cleanly
        req = urllib.request.Request(
            f"{self.base_url}/api/preferences",
            data=json.dumps({"theme": "aurora", "mode": "graph"}).encode("utf-8"),
            method="PUT",
            headers={"Content-Type": "application/json"},
        )
        with self._opener.open(req, timeout=5) as resp:
            pref = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(pref["preferences"]["theme"], "aurora")
            self.assertEqual(pref["preferences"]["mode"], "graph")


if __name__ == "__main__":
    unittest.main()
