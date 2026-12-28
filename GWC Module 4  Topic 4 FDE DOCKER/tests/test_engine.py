"""Unit tests for the high-precision Decimal math, programmer, unit, and finance engine."""

from __future__ import annotations

import unittest

from backend.engine import (
    CalculationError,
    calculate_finance,
    convert_unit,
    evaluate_expression,
    programmer_calculate,
)


class TestExpressionEngine(unittest.TestCase):
    def test_exact_decimal_arithmetic(self) -> None:
        self.assertEqual(evaluate_expression("0.1 + 0.2")["result"], "0.3")
        self.assertEqual(evaluate_expression("0.3 - 0.1")["result"], "0.2")
        self.assertEqual(evaluate_expression("1.005 * 100")["result"], "100.5")
        self.assertEqual(evaluate_expression("19.99 * 3")["result"], "59.97")

    def test_precedence_and_associativity(self) -> None:
        self.assertEqual(evaluate_expression("2 + 3 * 4")["result"], "14")
        self.assertEqual(evaluate_expression("(2 + 3) * 4")["result"], "20")
        self.assertEqual(evaluate_expression("2^3^2")["result"], "512")
        self.assertEqual(evaluate_expression("-2^2")["result"], "-4")
        self.assertEqual(evaluate_expression("(-2)^2")["result"], "4")
        self.assertEqual(evaluate_expression("10 mod 3")["result"], "1")

    def test_implicit_multiplication_and_unicode(self) -> None:
        self.assertEqual(evaluate_expression("2(3+4)")["result"], "14")
        self.assertEqual(evaluate_expression("(2+1)(3+2)")["result"], "15")
        self.assertEqual(evaluate_expression("2×3÷2")["result"], "3")
        self.assertEqual(evaluate_expression("√(144)")["result"], "12")
        self.assertEqual(evaluate_expression("5²")["result"], "25")
        self.assertEqual(evaluate_expression("2π", precision=8)["result"], "6.2831853")
        self.assertEqual(evaluate_expression("1,200 + 300")["result"], "1500")

    def test_scientific_functions_and_angles(self) -> None:
        self.assertEqual(evaluate_expression("sin(0)", angle_mode="DEG")["result"], "0")
        self.assertEqual(evaluate_expression("sin(30)", angle_mode="DEG")["result"], "0.5")
        self.assertEqual(evaluate_expression("sin(90)", angle_mode="DEG")["result"], "1")
        self.assertEqual(evaluate_expression("sin(180)", angle_mode="DEG")["result"], "0")
        self.assertEqual(evaluate_expression("cos(90)", angle_mode="DEG")["result"], "0")
        self.assertEqual(evaluate_expression("cos(60)", angle_mode="DEG")["result"], "0.5")
        self.assertEqual(evaluate_expression("tan(45)", angle_mode="DEG")["result"], "1")
        self.assertEqual(evaluate_expression("sin(pi)", angle_mode="RAD")["result"], "0")
        self.assertEqual(evaluate_expression("cos(pi/2)", angle_mode="RAD")["result"], "0")
        self.assertEqual(evaluate_expression("asin(0.5)", angle_mode="DEG")["result"], "30")
        self.assertEqual(evaluate_expression("acos(0.5)", angle_mode="DEG")["result"], "60")
        self.assertEqual(evaluate_expression("atan(1)", angle_mode="DEG")["result"], "45")
        self.assertEqual(evaluate_expression("sin(100)", angle_mode="GRAD")["result"], "1")

    def test_logs_roots_combinatorics_and_postfix(self) -> None:
        self.assertEqual(evaluate_expression("log(1000)")["result"], "3")
        self.assertEqual(evaluate_expression("log2(256)")["result"], "8")
        self.assertEqual(evaluate_expression("ln(e^5)")["result"], "5")
        self.assertEqual(evaluate_expression("cbrt(-8)")["result"], "-2")
        self.assertEqual(evaluate_expression("5!")["result"], "120")
        self.assertEqual(evaluate_expression("0!")["result"], "1")
        self.assertEqual(evaluate_expression("10!")["result"], "3628800")
        self.assertEqual(evaluate_expression("ncr(5, 2)")["result"], "10")
        self.assertEqual(evaluate_expression("npr(5, 2)")["result"], "20")
        self.assertEqual(evaluate_expression("25%")["result"], "0.25")
        self.assertEqual(evaluate_expression("ans * 4", ans="12.5")["result"], "50")
        self.assertEqual(evaluate_expression("round(3.14159, 2)")["result"], "3.14")
        self.assertEqual(evaluate_expression("avg(10, 20, 30)")["result"], "20")

    def test_display_formatting(self) -> None:
        res = evaluate_expression("1000000 + 2345.67")
        self.assertEqual(res["result"], "1002345.67")
        self.assertEqual(res["display"], "1,002,345.67")
        tiny = evaluate_expression("1e-9")
        self.assertEqual(tiny["result"], "1e-9")

    def test_error_and_security_guards(self) -> None:
        bad_cases = [
            ("", "EMPTY_EXPRESSION"),
            ("1 / 0", "DIVISION_BY_ZERO"),
            ("10 mod 0", "DIVISION_BY_ZERO"),
            ("tan(90)", "DOMAIN_ERROR"),
            ("sqrt(-4)", "DOMAIN_ERROR"),
            ("ln(0)", "DOMAIN_ERROR"),
            ("(-1)!", "DOMAIN_ERROR"),
            ("1001!", "OVERFLOW"),
            ("asin(2)", "DOMAIN_ERROR"),
            ("2 + (3 * 4", "SYNTAX_ERROR"),
            ("__import__('os').system('echo hi')", "SYNTAX_ERROR"),
            ("exec('1+1')", "SYNTAX_ERROR"),
            ("foo(1)", "UNKNOWN_IDENTIFIER"),
            ("2^99999", "OVERFLOW"),
            ("x" * 600, "EXPRESSION_TOO_LONG"),
        ]
        for expr, expected_code in bad_cases:
            with self.subTest(expr=expr):
                with self.assertRaises(CalculationError) as ctx:
                    evaluate_expression(expr, angle_mode="DEG")
                self.assertEqual(ctx.exception.code, expected_code)


class TestProgrammerAndTools(unittest.TestCase):
    def test_programmer_conversions_and_bitwise(self) -> None:
        res = programmer_calculate(value_a="255", base="DEC", word_size=8)
        self.assertEqual(res["hex"], "FF")
        self.assertEqual(res["bin"], "11111111")
        self.assertEqual(res["dec"], "-1")  # signed 8-bit 0xFF = -1

        r_and = programmer_calculate(value_a="F0", base="HEX", op="AND", value_b="0F", word_size=8)
        self.assertEqual(r_and["hex"], "0")

        r_xor = programmer_calculate(value_a="1010", base="BIN", op="XOR", value_b="1100", word_size=8)
        self.assertEqual(r_xor["bin"], "110")

        r_shl = programmer_calculate(value_a="1", base="DEC", op="SHL", value_b="4", word_size=8)
        self.assertEqual(r_shl["dec"], "16")

        r_not = programmer_calculate(value_a="0", base="DEC", op="NOT", word_size=8)
        self.assertEqual(r_not["hex"], "FF")

    def test_unit_conversions(self) -> None:
        self.assertEqual(convert_unit(category="length", value="1", from_unit="km", to_unit="m")["result"], "1000")
        self.assertEqual(convert_unit(category="length", value="1", from_unit="in", to_unit="cm")["result"], "2.54")
        self.assertEqual(convert_unit(category="temperature", value="-40", from_unit="C", to_unit="F")["result"], "-40")
        self.assertEqual(convert_unit(category="temperature", value="100", from_unit="C", to_unit="K")["result"], "373.15")
        self.assertEqual(convert_unit(category="data", value="1", from_unit="KiB", to_unit="B")["result"], "1024")
        with self.assertRaises(CalculationError):
            convert_unit(category="temperature", value="-300", from_unit="C", to_unit="K")

    def test_finance_calculators(self) -> None:
        loan = calculate_finance("loan", {"principal": "10000", "annual_rate": "0", "years": "1"})
        self.assertEqual(loan["monthly_payment"], "833.33")
        self.assertEqual(loan["total_interest"], "0.00")

        loan2 = calculate_finance("loan", {"principal": "25000", "annual_rate": "6.5", "years": "5"})
        self.assertEqual(loan2["monthly_payment"], "489.15")

        tip = calculate_finance("tip", {"bill": "100", "tip_percent": "20", "people": "4"})
        self.assertEqual(tip["tip_amount"], "20.00")
        self.assertEqual(tip["total_per_person"], "30.00")

        comp = calculate_finance(
            "compound",
            {"principal": "1000", "annual_rate": "10", "years": "2", "monthly_contribution": "0", "compounds_per_year": "1"},
        )
        self.assertEqual(comp["final_balance"], "1210.00")
        self.assertEqual(comp["total_interest"], "210.00")


if __name__ == "__main__":
    unittest.main()
