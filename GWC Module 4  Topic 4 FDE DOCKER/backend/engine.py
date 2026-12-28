"""High-precision, safe mathematical expression engine.

Uses a hand-written tokenizer and recursive-descent parser backed by
``decimal.Decimal`` so no ``eval`` or dynamic code execution is ever used
and decimal arithmetic avoids IEEE-754 binary rounding artifacts such as
``0.1 + 0.2 == 0.30000000000000004``.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from decimal import (
    Decimal,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    ROUND_HALF_UP,
    localcontext,
)
from typing import Any, Callable

WORKING_PRECISION = 60
DISPLAY_PRECISION = 15
MAX_EXPRESSION_LENGTH = 512
MAX_FACTORIAL = 1000
MAX_EXPONENT_MAGNITUDE = 10000

PI = Decimal("3.141592653589793238462643383279502884197169399375105820974944")
TAU = PI * Decimal(2)
E = Decimal("2.718281828459045235360287471352662497757247093699959574966967")
PHI = (Decimal(1) + Decimal(5).sqrt()) / Decimal(2)


class CalculationError(ValueError):
    """Raised when an expression is syntactically or mathematically invalid."""

    def __init__(self, message: str, code: str = "CALC_ERROR") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


@dataclass(frozen=True)
class Token:
    kind: str  # NUMBER, IDENT, OP, LPAREN, RPAREN, COMMA, EOF
    value: str
    pos: int


_UNICODE_MAP = str.maketrans(
    {
        "×": "*",
        "÷": "/",
        "−": "-",
        "–": "-",
        "—": "-",
        "π": "pi",
        "τ": "tau",
        "φ": "phi",
        "√": "sqrt",
        "∛": "cbrt",
        "²": "^2",
        "³": "^3",
        "°": "deg",
        "\u00a0": " ",
    }
)

_NUMBER_RE = re.compile(
    r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
)
_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

VALID_ANGLE_MODES = ("DEG", "RAD", "GRAD")

CONSTANTS: dict[str, Decimal] = {
    "pi": PI,
    "tau": TAU,
    "e": E,
    "phi": PHI,
    "c0": Decimal("299792458"),           # Speed of light (m/s)
    "g0": Decimal("9.80665"),             # Standard gravity (m/s^2)
    "na": Decimal("6.02214076e23"),       # Avogadro constant
    "kb": Decimal("1.380649e-23"),        # Boltzmann constant (J/K)
    "hp": Decimal("6.62607015e-34"),      # Planck constant (J*s)
}


def normalize_expression(expr: str) -> str:
    """Normalize unicode symbols and whitespace prior to tokenization."""
    if not isinstance(expr, str):
        raise CalculationError("Expression must be a string.", "INVALID_TYPE")
    cleaned = expr.strip()
    if not cleaned:
        raise CalculationError("Expression cannot be empty.", "EMPTY_EXPRESSION")
    if len(cleaned) > MAX_EXPRESSION_LENGTH:
        raise CalculationError(
            f"Expression exceeds maximum length of {MAX_EXPRESSION_LENGTH} characters.",
            "EXPRESSION_TOO_LONG",
        )
    # Remove thousands-separator commas inside numbers like 1,000.50 ONLY when
    # unambiguously formatted as grouping (not function arguments like ncr(5,2)).
    cleaned = cleaned.translate(_UNICODE_MAP)
    cleaned = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", cleaned)
    # Support ** as power operator
    cleaned = cleaned.replace("**", "^")
    return cleaned


def tokenize(expr: str) -> list[Token]:
    """Tokenize a normalized mathematical expression."""
    tokens: list[Token] = []
    i = 0
    n = len(expr)

    while i < n:
        ch = expr[i]
        if ch.isspace():
            i += 1
            continue

        if ch.isdigit() or (ch == "." and i + 1 < n and expr[i + 1].isdigit()):
            m = _NUMBER_RE.match(expr, i)
            if not m:
                raise CalculationError(f"Invalid number at position {i + 1}.", "SYNTAX_ERROR")
            tokens.append(Token("NUMBER", m.group(0), i))
            i = m.end()
            continue

        if ch.isalpha() or ch == "_":
            m = _IDENT_RE.match(expr, i)
            assert m is not None
            word = m.group(0)
            lower = word.lower()
            if lower == "mod":
                tokens.append(Token("OP", "mod", i))
            else:
                tokens.append(Token("IDENT", lower, i))
            i = m.end()
            continue

        if ch == "(":
            tokens.append(Token("LPAREN", ch, i))
            i += 1
            continue

        if ch == ")":
            tokens.append(Token("RPAREN", ch, i))
            i += 1
            continue

        if ch == ",":
            tokens.append(Token("COMMA", ch, i))
            i += 1
            continue

        if ch in "+-*/^%!":
            tokens.append(Token("OP", ch, i))
            i += 1
            continue

        raise CalculationError(f"Unexpected character '{ch}' at position {i + 1}.", "SYNTAX_ERROR")

    tokens.append(Token("EOF", "", n))
    return _insert_implicit_multiplication(tokens)


def _is_value_end(tok: Token) -> bool:
    if tok.kind in ("NUMBER", "RPAREN"):
        return True
    if tok.kind == "OP" and tok.value in ("!", "%"):
        return True
    if tok.kind == "IDENT" and tok.value in (*CONSTANTS.keys(), "ans", "deg", "x", "y", "z", "k", "n"):
        return True
    return False


def _is_value_start(tok: Token) -> bool:
    return tok.kind in ("NUMBER", "LPAREN", "IDENT")


def _insert_implicit_multiplication(tokens: list[Token]) -> list[Token]:
    """Allow intuitive math notation like ``2pi``, ``3(4+5)``, ``(2)(3)``, ``2sqrt(9)``."""
    out: list[Token] = []
    for idx, tok in enumerate(tokens):
        if out:
            prev = out[-1]
            # Don't insert '*' between function name and '(' (e.g. sin(30))
            if _is_value_end(prev) and _is_value_start(tok):
                # Also avoid treating `50%2` (modulo-like? no, percent * 2) vs `5!2`
                if not (tok.kind == "IDENT" and tok.value == "deg"):
                    out.append(Token("OP", "*", tok.pos))
        out.append(tok)
    return out


def _clean_zero(val: Decimal) -> Decimal:
    """Snap infinitesimal rounding noise (e.g. sin(pi) ~ 1e-58) to exact 0."""
    if val.is_zero():
        return Decimal(0)
    if abs(val) < Decimal("1e-45"):
        return Decimal(0)
    return val


def _to_float_checked(val: Decimal) -> float:
    try:
        f = float(val)
    except (OverflowError, ValueError) as exc:
        raise CalculationError("Value exceeds supported range.", "OVERFLOW") from exc
    if math.isnan(f) or math.isinf(f):
        raise CalculationError("Result is undefined or infinite.", "OVERFLOW")
    return f


def _decimal_from_float(f: float) -> Decimal:
    if math.isnan(f):
        raise CalculationError("Result is undefined (NaN).", "DOMAIN_ERROR")
    if math.isinf(f):
        raise CalculationError("Result overflows finite bounds.", "OVERFLOW")
    # Convert with 15 significant digits to strip binary float dust like 0.5000000000000001
    if f == 0.0:
        return Decimal(0)
    return _clean_zero(Decimal(f"{f:.15g}"))


def _angle_to_rad(val: Decimal, mode: str) -> Decimal:
    if mode == "DEG":
        return val * PI / Decimal(180)
    if mode == "GRAD":
        return val * PI / Decimal(200)
    return val


def _rad_to_angle(rad: Decimal, mode: str) -> Decimal:
    if mode == "DEG":
        return rad * Decimal(180) / PI
    if mode == "GRAD":
        return rad * Decimal(200) / PI
    return rad


def _exact_deg_mod(val: Decimal, mode: str) -> Decimal | None:
    """Return angle normalized to [0, 360) in degrees if exact mode allows trig snapping."""
    if mode == "DEG":
        return val % Decimal(360)
    if mode == "GRAD":
        return (val * Decimal("0.9")) % Decimal(360)
    # In RAD, detect exact multiples of pi/2 only if close to 1e-40
    ratio = val / (PI / Decimal(2))
    nearest = ratio.to_integral_value(rounding=ROUND_HALF_UP)
    if abs(ratio - nearest) < Decimal("1e-40"):
        return (nearest * Decimal(90)) % Decimal(360)
    return None


def _exact_int(val: Decimal, name: str) -> int:
    if val != val.to_integral_value():
        raise CalculationError(f"{name} requires an integer argument.", "DOMAIN_ERROR")
    try:
        return int(val)
    except (OverflowError, ValueError) as exc:
        raise CalculationError(f"{name} argument is out of range.", "OVERFLOW") from exc


def _factorial_decimal(val: Decimal) -> Decimal:
    n = _exact_int(val, "Factorial")
    if n < 0:
        raise CalculationError("Factorial is undefined for negative numbers.", "DOMAIN_ERROR")
    if n > MAX_FACTORIAL:
        raise CalculationError(f"Factorial argument exceeds maximum ({MAX_FACTORIAL}).", "OVERFLOW")
    return Decimal(math.factorial(n))


def _ncr(n_val: Decimal, r_val: Decimal) -> Decimal:
    n = _exact_int(n_val, "nCr")
    r = _exact_int(r_val, "nCr")
    if n < 0 or r < 0 or r > n:
        raise CalculationError("nCr requires integers with 0 ≤ r ≤ n.", "DOMAIN_ERROR")
    if n > MAX_FACTORIAL:
        raise CalculationError(f"nCr argument exceeds maximum ({MAX_FACTORIAL}).", "OVERFLOW")
    return Decimal(math.comb(n, r))


def _npr(n_val: Decimal, r_val: Decimal) -> Decimal:
    n = _exact_int(n_val, "nPr")
    r = _exact_int(r_val, "nPr")
    if n < 0 or r < 0 or r > n:
        raise CalculationError("nPr requires integers with 0 ≤ r ≤ n.", "DOMAIN_ERROR")
    if n > MAX_FACTORIAL:
        raise CalculationError(f"nPr argument exceeds maximum ({MAX_FACTORIAL}).", "OVERFLOW")
    return Decimal(math.perm(n, r))


def _pow_decimal(base: Decimal, exp: Decimal) -> Decimal:
    if base.is_zero():
        if exp < 0:
            raise CalculationError("Division by zero (0 raised to a negative power).", "DIVISION_BY_ZERO")
        if exp.is_zero():
            return Decimal(1)  # Standard calculator convention: 0^0 = 1
        return Decimal(0)

    if exp.is_zero():
        return Decimal(1)

    if abs(exp) > Decimal(MAX_EXPONENT_MAGNITUDE):
        raise CalculationError(
            f"Exponent magnitude exceeds safe limit ({MAX_EXPONENT_MAGNITUDE}).",
            "OVERFLOW",
        )

    # Exact integer exponent path keeps full Decimal precision
    if exp == exp.to_integral_value():
        n = int(exp)
        try:
            return base ** n
        except (InvalidOperation, Overflow) as exc:
            raise CalculationError("Power result overflows precision limits.", "OVERFLOW") from exc

    # Negative base with fractional exponent
    if base < 0:
        # Handle odd roots cleanly like (-8)^(1/3) = -2
        inv = Decimal(1) / exp
        if abs(inv - inv.to_integral_value()) < Decimal("1e-12"):
            root_n = int(inv.to_integral_value())
            if root_n % 2 == 1:
                return -((-base) ** exp)
        raise CalculationError("Even root of a negative number is not real.", "DOMAIN_ERROR")

    try:
        return (exp * base.ln()).exp()
    except (InvalidOperation, Overflow) as exc:
        raise CalculationError("Power result overflows precision limits.", "OVERFLOW") from exc


def format_decimal(val: Decimal, precision: int = DISPLAY_PRECISION) -> str:
    """Format a Decimal cleanly without trailing zeros or binary float noise."""
    if not val.is_finite():
        raise CalculationError("Result is undefined or infinite.", "OVERFLOW")

    val = _clean_zero(val)
    if val.is_zero():
        return "0"

    precision = max(1, min(int(precision), 30))

    with localcontext() as ctx:
        ctx.prec = precision
        ctx.rounding = ROUND_HALF_UP
        rounded = +val

    abs_val = abs(rounded)
    # Use scientific notation for very large or very small numbers
    if abs_val >= Decimal(f"1e{precision}") or (abs_val < Decimal("1e-6") and abs_val > 0):
        exp_str = f"{rounded:.{precision - 1}E}"
        mantissa, exponent = exp_str.split("E")
        mantissa = mantissa.rstrip("0").rstrip(".")
        exp_int = int(exponent)
        return f"{mantissa}e{exp_int:+d}"

    # Fixed plain notation without trailing zeros
    text = format(rounded, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def format_display_with_commas(plain: str) -> str:
    """Add thousands separators to the integer part of a formatted number string."""
    if "e" in plain or "E" in plain:
        return plain
    sign = ""
    if plain.startswith("-"):
        sign = "-"
        plain = plain[1:]
    if "." in plain:
        whole, frac = plain.split(".", 1)
        return f"{sign}{int(whole):,}.{frac}"
    return f"{sign}{int(plain):,}"


class _Parser:
    def __init__(
        self,
        tokens: list[Token],
        angle_mode: str = "DEG",
        ans: Decimal = Decimal(0),
        variables: dict[str, Decimal] | None = None,
    ) -> None:
        self.tokens = tokens
        self.pos = 0
        self.angle_mode = angle_mode
        self.ans = ans
        self.variables = {k.lower(): v for k, v in (variables or {}).items()}
        self.functions: dict[str, Callable[..., Decimal]] = {
            "sin": self._fn_sin,
            "cos": self._fn_cos,
            "tan": self._fn_tan,
            "csc": lambda x: self._recip(self._fn_sin(x), "csc"),
            "sec": lambda x: self._recip(self._fn_cos(x), "sec"),
            "cot": lambda x: self._recip(self._fn_tan(x), "cot"),
            "asin": self._fn_asin,
            "arcsin": self._fn_asin,
            "acos": self._fn_acos,
            "arccos": self._fn_acos,
            "atan": self._fn_atan,
            "arctan": self._fn_atan,
            "sinh": self._fn_sinh,
            "cosh": self._fn_cosh,
            "tanh": self._fn_tanh,
            "asinh": lambda x: _decimal_from_float(math.asinh(_to_float_checked(x))),
            "acosh": self._fn_acosh,
            "atanh": self._fn_atanh,
            "sqrt": self._fn_sqrt,
            "cbrt": lambda x: _pow_decimal(x, Decimal(1) / Decimal(3)),
            "abs": lambda x: abs(x),
            "ln": self._fn_ln,
            "log": self._fn_log10,
            "log10": self._fn_log10,
            "log2": self._fn_log2,
            "exp": self._fn_exp,
            "floor": lambda x: Decimal(math.floor(x)),
            "ceil": lambda x: Decimal(math.ceil(x)),
            "round": self._fn_round,
            "fact": _factorial_decimal,
            "factorial": _factorial_decimal,
            "ncr": _ncr,
            "npr": _npr,
            "pow": _pow_decimal,
            "mod": self._fn_mod,
            "min": lambda *args: self._variadic_minmax(args, is_min=True),
            "max": lambda *args: self._variadic_minmax(args, is_min=False),
            "avg": self._fn_avg,
            "sum": self._fn_sum,
            "recip": lambda x: self._recip(x, "1/x"),
            "sign": lambda x: Decimal(0) if x.is_zero() else (Decimal(1) if x > 0 else Decimal(-1)),
            "hypot": lambda a, b: (a * a + b * b).sqrt(),
            "gcd": lambda a, b: Decimal(math.gcd(_exact_int(a, "gcd"), _exact_int(b, "gcd"))),
            "lcm": lambda a, b: Decimal(math.lcm(_exact_int(a, "lcm"), _exact_int(b, "lcm"))),
            "rad": lambda x: x * PI / Decimal(180),
            "deg": lambda x: x * Decimal(180) / PI,
            "clamp": lambda v, lo, hi: max(lo, min(hi, v)),
        }

    # --- helpers ---
    def _peek(self) -> Token:
        return self.tokens[self.pos]

    def _consume(self) -> Token:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def _expect(self, kind: str, value: str | None = None) -> Token:
        tok = self._peek()
        if tok.kind != kind or (value is not None and tok.value != value):
            expected = f"'{value}'" if value else kind.lower()
            found = f"'{tok.value}'" if tok.value else "end of expression"
            raise CalculationError(f"Expected {expected}, got {found}.", "SYNTAX_ERROR")
        return self._consume()

    # --- grammar ---
    # expr       := add_sub EOF
    # add_sub    := mul_div (('+' | '-') mul_div)*
    # mul_div    := unary (('*' | '/' | 'mod') unary)*
    # unary      := ('+' | '-') unary | power
    # power      := postfix ('^' unary)?     (right-associative; -2^2 == -(2^2))
    # postfix    := primary ('!' | '%' | 'deg')*
    # primary    := NUMBER | CONST | 'ans' | FUNC '(' arg_list? ')' | '(' add_sub ')'

    def parse(self) -> Decimal:
        value = self._parse_add_sub()
        if self._peek().kind != "EOF":
            tok = self._peek()
            raise CalculationError(
                f"Unexpected token '{tok.value}' at position {tok.pos + 1}.",
                "SYNTAX_ERROR",
            )
        return _clean_zero(value)

    def _parse_add_sub(self) -> Decimal:
        left = self._parse_mul_div()
        while self._peek().kind == "OP" and self._peek().value in ("+", "-"):
            op = self._consume().value
            right = self._parse_mul_div()
            if op == "+":
                left = left + right
            else:
                left = left - right
        return left

    def _parse_mul_div(self) -> Decimal:
        left = self._parse_unary()
        while self._peek().kind == "OP" and self._peek().value in ("*", "/", "mod"):
            op = self._consume().value
            right = self._parse_unary()
            if op == "*":
                left = left * right
            elif op == "/":
                if right.is_zero():
                    raise CalculationError("Cannot divide by zero.", "DIVISION_BY_ZERO")
                left = left / right
            else:
                left = self._fn_mod(left, right)
        return left

    def _parse_unary(self) -> Decimal:
        if self._peek().kind == "OP" and self._peek().value in ("+", "-"):
            op = self._consume().value
            operand = self._parse_unary()
            return operand if op == "+" else -operand
        return self._parse_power()

    def _parse_power(self) -> Decimal:
        base = self._parse_postfix()
        if self._peek().kind == "OP" and self._peek().value == "^":
            self._consume()
            exp = self._parse_unary()
            return _pow_decimal(base, exp)
        return base

    def _parse_postfix(self) -> Decimal:
        val = self._parse_primary()
        while True:
            tok = self._peek()
            if tok.kind == "OP" and tok.value == "!":
                self._consume()
                val = _factorial_decimal(val)
            elif tok.kind == "OP" and tok.value == "%":
                self._consume()
                val = val / Decimal(100)
            elif tok.kind == "IDENT" and tok.value == "deg":
                self._consume()
                val = val * PI / Decimal(180)
            else:
                break
        return val

    def _parse_primary(self) -> Decimal:
        tok = self._peek()

        if tok.kind == "NUMBER":
            self._consume()
            try:
                return Decimal(tok.value)
            except InvalidOperation as exc:
                raise CalculationError(f"Invalid numeric literal '{tok.value}'.", "SYNTAX_ERROR") from exc

        if tok.kind == "LPAREN":
            self._consume()
            val = self._parse_add_sub()
            self._expect("RPAREN", ")")
            return val

        if tok.kind == "IDENT":
            name = tok.value
            self._consume()

            if name == "ans":
                return self.ans
            if name in self.variables:
                return self.variables[name]
            if name in CONSTANTS:
                return CONSTANTS[name]

            if name in self.functions:
                self._expect("LPAREN", "(")
                args: list[Decimal] = []
                if self._peek().kind != "RPAREN":
                    args.append(self._parse_add_sub())
                    while self._peek().kind == "COMMA":
                        self._consume()
                        args.append(self._parse_add_sub())
                self._expect("RPAREN", ")")
                try:
                    return self.functions[name](*args)
                except TypeError as exc:
                    raise CalculationError(
                        f"Wrong number of arguments for function '{name}'.",
                        "INVALID_ARGS",
                    ) from exc

            raise CalculationError(f"Unknown identifier or function '{name}'.", "UNKNOWN_IDENTIFIER")

        if tok.kind == "EOF":
            raise CalculationError("Incomplete expression.", "SYNTAX_ERROR")

        raise CalculationError(
            f"Unexpected token '{tok.value}' at position {tok.pos + 1}.",
            "SYNTAX_ERROR",
        )

    # --- math functions ---
    def _recip(self, x: Decimal, name: str) -> Decimal:
        if _clean_zero(x).is_zero():
            raise CalculationError(f"{name} is undefined at this value.", "DOMAIN_ERROR")
        return Decimal(1) / x

    def _fn_sin(self, x: Decimal) -> Decimal:
        deg_mod = _exact_deg_mod(x, self.angle_mode)
        if deg_mod == Decimal(0) or deg_mod == Decimal(180):
            return Decimal(0)
        if deg_mod == Decimal(90):
            return Decimal(1)
        if deg_mod == Decimal(270):
            return Decimal(-1)
        if deg_mod == Decimal(30) or deg_mod == Decimal(150):
            return Decimal("0.5")
        if deg_mod == Decimal(210) or deg_mod == Decimal(330):
            return Decimal("-0.5")
        rad = _angle_to_rad(x, self.angle_mode)
        return _decimal_from_float(math.sin(_to_float_checked(rad)))

    def _fn_cos(self, x: Decimal) -> Decimal:
        deg_mod = _exact_deg_mod(x, self.angle_mode)
        if deg_mod == Decimal(90) or deg_mod == Decimal(270):
            return Decimal(0)
        if deg_mod == Decimal(0):
            return Decimal(1)
        if deg_mod == Decimal(180):
            return Decimal(-1)
        if deg_mod == Decimal(60) or deg_mod == Decimal(300):
            return Decimal("0.5")
        if deg_mod == Decimal(120) or deg_mod == Decimal(240):
            return Decimal("-0.5")
        rad = _angle_to_rad(x, self.angle_mode)
        return _decimal_from_float(math.cos(_to_float_checked(rad)))

    def _fn_tan(self, x: Decimal) -> Decimal:
        deg_mod = _exact_deg_mod(x, self.angle_mode)
        if deg_mod == Decimal(90) or deg_mod == Decimal(270):
            raise CalculationError("Tangent is undefined at this angle.", "DOMAIN_ERROR")
        if deg_mod == Decimal(0) or deg_mod == Decimal(180):
            return Decimal(0)
        if deg_mod == Decimal(45) or deg_mod == Decimal(225):
            return Decimal(1)
        if deg_mod == Decimal(135) or deg_mod == Decimal(315):
            return Decimal(-1)
        s = self._fn_sin(x)
        c = self._fn_cos(x)
        if _clean_zero(c).is_zero():
            raise CalculationError("Tangent is undefined at this angle.", "DOMAIN_ERROR")
        return s / c

    def _fn_asin(self, x: Decimal) -> Decimal:
        if x < Decimal(-1) or x > Decimal(1):
            raise CalculationError("asin domain is [-1, 1].", "DOMAIN_ERROR")
        if x == Decimal("0.5"):
            return _rad_to_angle(PI / Decimal(6), self.angle_mode)
        if x == Decimal("-0.5"):
            return _rad_to_angle(-PI / Decimal(6), self.angle_mode)
        if x == Decimal(1):
            return _rad_to_angle(PI / Decimal(2), self.angle_mode)
        if x == Decimal(-1):
            return _rad_to_angle(-PI / Decimal(2), self.angle_mode)
        rad = _decimal_from_float(math.asin(_to_float_checked(x)))
        return _rad_to_angle(rad, self.angle_mode)

    def _fn_acos(self, x: Decimal) -> Decimal:
        if x < Decimal(-1) or x > Decimal(1):
            raise CalculationError("acos domain is [-1, 1].", "DOMAIN_ERROR")
        if x == Decimal("0.5"):
            return _rad_to_angle(PI / Decimal(3), self.angle_mode)
        if x == Decimal("-0.5"):
            return _rad_to_angle(Decimal(2) * PI / Decimal(3), self.angle_mode)
        if x == Decimal(1):
            return Decimal(0)
        if x == Decimal(-1):
            return _rad_to_angle(PI, self.angle_mode)
        if x == Decimal(0):
            return _rad_to_angle(PI / Decimal(2), self.angle_mode)
        rad = _decimal_from_float(math.acos(_to_float_checked(x)))
        return _rad_to_angle(rad, self.angle_mode)

    def _fn_atan(self, x: Decimal) -> Decimal:
        if x == Decimal(1):
            return _rad_to_angle(PI / Decimal(4), self.angle_mode)
        if x == Decimal(-1):
            return _rad_to_angle(-PI / Decimal(4), self.angle_mode)
        rad = _decimal_from_float(math.atan(_to_float_checked(x)))
        return _rad_to_angle(rad, self.angle_mode)

    def _fn_sinh(self, x: Decimal) -> Decimal:
        return _decimal_from_float(math.sinh(_to_float_checked(x)))

    def _fn_cosh(self, x: Decimal) -> Decimal:
        return _decimal_from_float(math.cosh(_to_float_checked(x)))

    def _fn_tanh(self, x: Decimal) -> Decimal:
        return _decimal_from_float(math.tanh(_to_float_checked(x)))

    def _fn_acosh(self, x: Decimal) -> Decimal:
        if x < Decimal(1):
            raise CalculationError("acosh requires x ≥ 1.", "DOMAIN_ERROR")
        return _decimal_from_float(math.acosh(_to_float_checked(x)))

    def _fn_atanh(self, x: Decimal) -> Decimal:
        if x <= Decimal(-1) or x >= Decimal(1):
            raise CalculationError("atanh requires -1 < x < 1.", "DOMAIN_ERROR")
        return _decimal_from_float(math.atanh(_to_float_checked(x)))

    def _fn_sqrt(self, x: Decimal) -> Decimal:
        if x < 0:
            raise CalculationError("Square root of a negative number is not real.", "DOMAIN_ERROR")
        return x.sqrt()

    def _fn_ln(self, x: Decimal) -> Decimal:
        if x <= 0:
            raise CalculationError("Natural log requires a positive number.", "DOMAIN_ERROR")
        return x.ln()

    def _fn_log10(self, x: Decimal) -> Decimal:
        if x <= 0:
            raise CalculationError("Logarithm requires a positive number.", "DOMAIN_ERROR")
        return x.log10()

    def _fn_log2(self, x: Decimal) -> Decimal:
        if x <= 0:
            raise CalculationError("Logarithm requires a positive number.", "DOMAIN_ERROR")
        return x.ln() / Decimal(2).ln()

    def _fn_exp(self, x: Decimal) -> Decimal:
        if abs(x) > Decimal(MAX_EXPONENT_MAGNITUDE):
            raise CalculationError("exp argument exceeds safe limit.", "OVERFLOW")
        try:
            return x.exp()
        except (InvalidOperation, Overflow) as exc:
            raise CalculationError("exp result overflows precision limits.", "OVERFLOW") from exc

    def _fn_round(self, x: Decimal, digits: Decimal = Decimal(0)) -> Decimal:
        d = _exact_int(digits, "round")
        if d < -20 or d > 20:
            raise CalculationError("round digits must be between -20 and 20.", "INVALID_ARGS")
        quant = Decimal(10) ** (-d)
        return x.quantize(quant, rounding=ROUND_HALF_UP)

    def _fn_mod(self, a: Decimal, b: Decimal) -> Decimal:
        if b.is_zero():
            raise CalculationError("Modulo by zero is undefined.", "DIVISION_BY_ZERO")
        return a % b

    def _variadic_minmax(self, args: tuple[Decimal, ...], is_min: bool) -> Decimal:
        if not args:
            raise CalculationError("Function requires at least one argument.", "INVALID_ARGS")
        return min(args) if is_min else max(args)

    def _fn_avg(self, *args: Decimal) -> Decimal:
        if not args:
            raise CalculationError("avg requires at least one argument.", "INVALID_ARGS")
        return sum(args, Decimal(0)) / Decimal(len(args))

    def _fn_sum(self, *args: Decimal) -> Decimal:
        if not args:
            raise CalculationError("sum requires at least one argument.", "INVALID_ARGS")
        return sum(args, Decimal(0))


def evaluate_expression(
    expr: str,
    *,
    angle_mode: str = "DEG",
    precision: int = DISPLAY_PRECISION,
    ans: str | int | float | Decimal = Decimal(0),
    variables: dict[str, str | int | float | Decimal] | None = None,
) -> dict[str, Any]:
    """Safely evaluate a mathematical expression with high-precision Decimal math."""
    mode = str(angle_mode or "DEG").upper()
    if mode not in VALID_ANGLE_MODES:
        raise CalculationError(
            f"Invalid angle mode '{angle_mode}'. Use DEG, RAD, or GRAD.",
            "INVALID_ANGLE_MODE",
        )

    try:
        ans_dec = ans if isinstance(ans, Decimal) else Decimal(str(ans))
    except InvalidOperation:
        ans_dec = Decimal(0)

    dec_vars: dict[str, Decimal] = {}
    if variables:
        for k, v in variables.items():
            dec_vars[k] = v if isinstance(v, Decimal) else Decimal(str(v))

    normalized = normalize_expression(expr)
    tokens = tokenize(normalized)

    with localcontext() as ctx:
        ctx.prec = WORKING_PRECISION
        ctx.rounding = ROUND_HALF_UP
        try:
            result = _Parser(tokens, angle_mode=mode, ans=ans_dec, variables=dec_vars).parse()
        except DivisionByZero as exc:
            raise CalculationError("Cannot divide by zero.", "DIVISION_BY_ZERO") from exc
        except Overflow as exc:
            raise CalculationError("Result overflows precision limits.", "OVERFLOW") from exc
        except InvalidOperation as exc:
            raise CalculationError("Invalid mathematical operation.", "INVALID_OPERATION") from exc

    plain = format_decimal(result, precision=precision)
    exact_full = format_decimal(result, precision=30)
    return {
        "expression": expr.strip(),
        "normalized": normalized,
        "result": plain,
        "display": format_display_with_commas(plain),
        "exact": exact_full,
        "angle_mode": mode,
        "precision": max(1, min(int(precision), 30)),
    }


# ---------------------------------------------------------------------------
# Programmer Mode (base conversions & bitwise math)
# ---------------------------------------------------------------------------

VALID_BASES = {"DEC": 10, "HEX": 16, "OCT": 8, "BIN": 2}
VALID_WORD_SIZES = (8, 16, 32, 64)


def _to_signed(val: int, bits: int) -> int:
    mask = (1 << bits) - 1
    masked = val & mask
    sign_bit = 1 << (bits - 1)
    return masked - (1 << bits) if (masked & sign_bit) else masked


def _to_unsigned(val: int, bits: int) -> int:
    return val & ((1 << bits) - 1)


def programmer_calculate(
    *,
    value_a: str,
    base: str = "DEC",
    op: str = "CONVERT",
    value_b: str | None = None,
    word_size: int = 32,
) -> dict[str, Any]:
    """Perform integer base conversion and bitwise operations."""
    base_u = str(base).upper()
    if base_u not in VALID_BASES:
        raise CalculationError("Base must be DEC, HEX, OCT, or BIN.", "INVALID_BASE")
    bits = int(word_size)
    if bits not in VALID_WORD_SIZES:
        raise CalculationError("Word size must be 8, 16, 32, or 64.", "INVALID_WORD_SIZE")

    radix = VALID_BASES[base_u]
    clean_a = str(value_a).strip().replace("_", "").replace(" ", "")
    if not clean_a:
        raise CalculationError("Input value cannot be empty.", "EMPTY_VALUE")

    try:
        a_raw = int(clean_a, radix)
    except ValueError as exc:
        raise CalculationError(f"Invalid {base_u} integer '{value_a}'.", "INVALID_INTEGER") from exc

    op_u = str(op).upper()
    result_raw = a_raw

    if op_u != "CONVERT":
        if op_u == "NOT":
            result_raw = ~a_raw
        elif op_u == "NEG":
            result_raw = -a_raw
        else:
            if value_b is None or str(value_b).strip() == "":
                raise CalculationError(f"Operation '{op_u}' requires a second operand.", "INVALID_ARGS")
            clean_b = str(value_b).strip().replace("_", "").replace(" ", "")
            try:
                b_raw = int(clean_b, radix)
            except ValueError as exc:
                raise CalculationError(f"Invalid {base_u} integer '{value_b}'.", "INVALID_INTEGER") from exc

            if op_u == "AND":
                result_raw = a_raw & b_raw
            elif op_u == "OR":
                result_raw = a_raw | b_raw
            elif op_u == "XOR":
                result_raw = a_raw ^ b_raw
            elif op_u == "NAND":
                result_raw = ~(a_raw & b_raw)
            elif op_u == "NOR":
                result_raw = ~(a_raw | b_raw)
            elif op_u == "SHL":
                if b_raw < 0 or b_raw > bits:
                    raise CalculationError(f"Shift count must be 0..{bits}.", "INVALID_ARGS")
                result_raw = a_raw << b_raw
            elif op_u == "SHR":
                if b_raw < 0 or b_raw > bits:
                    raise CalculationError(f"Shift count must be 0..{bits}.", "INVALID_ARGS")
                result_raw = _to_unsigned(a_raw, bits) >> b_raw
            elif op_u == "ADD":
                result_raw = a_raw + b_raw
            elif op_u == "SUB":
                result_raw = a_raw - b_raw
            elif op_u == "MUL":
                result_raw = a_raw * b_raw
            elif op_u == "DIV":
                if b_raw == 0:
                    raise CalculationError("Cannot divide by zero.", "DIVISION_BY_ZERO")
                result_raw = int(_to_signed(a_raw, bits) / _to_signed(b_raw, bits))
            elif op_u == "MOD":
                if b_raw == 0:
                    raise CalculationError("Modulo by zero is undefined.", "DIVISION_BY_ZERO")
                result_raw = _to_signed(a_raw, bits) % _to_signed(b_raw, bits)
            else:
                raise CalculationError(f"Unknown programmer operation '{op_u}'.", "INVALID_OP")

    signed_val = _to_signed(result_raw, bits)
    unsigned_val = _to_unsigned(result_raw, bits)
    bin_str = format(unsigned_val, f"0{bits}b")
    grouped_bin = " ".join(bin_str[i : i + 4] for i in range(0, len(bin_str), 4))

    return {
        "word_size": bits,
        "op": op_u,
        "dec": str(signed_val),
        "unsigned_dec": str(unsigned_val),
        "hex": format(unsigned_val, "X"),
        "oct": format(unsigned_val, "o"),
        "bin": format(unsigned_val, "b"),
        "bin_padded": bin_str,
        "bin_grouped": grouped_bin,
    }


# ---------------------------------------------------------------------------
# Unit Converter
# ---------------------------------------------------------------------------

UNIT_FACTORS: dict[str, dict[str, Decimal]] = {
    "length": {
        "mm": Decimal("0.001"),
        "cm": Decimal("0.01"),
        "m": Decimal("1"),
        "km": Decimal("1000"),
        "in": Decimal("0.0254"),
        "ft": Decimal("0.3048"),
        "yd": Decimal("0.9144"),
        "mi": Decimal("1609.344"),
        "nmi": Decimal("1852"),
    },
    "mass": {
        "mg": Decimal("0.000001"),
        "g": Decimal("0.001"),
        "kg": Decimal("1"),
        "t": Decimal("1000"),
        "oz": Decimal("0.028349523125"),
        "lb": Decimal("0.45359237"),
        "st": Decimal("6.35029318"),
    },
    "area": {
        "mm2": Decimal("0.000001"),
        "cm2": Decimal("0.0001"),
        "m2": Decimal("1"),
        "ha": Decimal("10000"),
        "km2": Decimal("1000000"),
        "in2": Decimal("0.00064516"),
        "ft2": Decimal("0.09290304"),
        "acre": Decimal("4046.8564224"),
        "mi2": Decimal("2589988.110336"),
    },
    "volume": {
        "ml": Decimal("0.001"),
        "l": Decimal("1"),
        "m3": Decimal("1000"),
        "tsp": Decimal("0.00492892159375"),
        "tbsp": Decimal("0.01478676478125"),
        "cup": Decimal("0.2365882365"),
        "pt": Decimal("0.473176473"),
        "qt": Decimal("0.946352946"),
        "gal": Decimal("3.785411784"),
    },
    "speed": {
        "m/s": Decimal("1"),
        "km/h": Decimal("1") / Decimal("3.6"),
        "mph": Decimal("0.44704"),
        "kn": Decimal("1852") / Decimal("3600"),
        "ft/s": Decimal("0.3048"),
    },
    "time": {
        "ms": Decimal("0.001"),
        "s": Decimal("1"),
        "min": Decimal("60"),
        "h": Decimal("3600"),
        "d": Decimal("86400"),
        "wk": Decimal("604800"),
        "yr": Decimal("31557600"),
    },
    "data": {
        "b": Decimal("0.125"),
        "B": Decimal("1"),
        "KB": Decimal("1000"),
        "MB": Decimal("1000000"),
        "GB": Decimal("1000000000"),
        "TB": Decimal("1000000000000"),
        "KiB": Decimal("1024"),
        "MiB": Decimal("1048576"),
        "GiB": Decimal("1073741824"),
        "TiB": Decimal("1099511627776"),
    },
    "pressure": {
        "Pa": Decimal("1"),
        "kPa": Decimal("1000"),
        "MPa": Decimal("1000000"),
        "bar": Decimal("100000"),
        "atm": Decimal("101325"),
        "psi": Decimal("6894.757293168"),
        "mmHg": Decimal("133.322387415"),
    },
    "energy": {
        "J": Decimal("1"),
        "kJ": Decimal("1000"),
        "cal": Decimal("4.184"),
        "kcal": Decimal("4184"),
        "Wh": Decimal("3600"),
        "kWh": Decimal("3600000"),
        "eV": Decimal("1.602176634e-19"),
        "BTU": Decimal("1055.05585262"),
    },
    "power": {
        "W": Decimal("1"),
        "kW": Decimal("1000"),
        "MW": Decimal("1000000"),
        "hp": Decimal("745.69987158227"),
        "BTU/h": Decimal("0.29307107"),
    },
    "angle": {
        "deg": Decimal("1"),
        "rad": Decimal("180") / PI,
        "grad": Decimal("0.9"),
        "turn": Decimal("360"),
        "arcmin": Decimal("1") / Decimal("60"),
        "arcsec": Decimal("1") / Decimal("3600"),
    },
}


def convert_unit(
    *,
    category: str,
    value: str | int | float,
    from_unit: str,
    to_unit: str,
) -> dict[str, Any]:
    """Convert values accurately across physical and digital unit categories."""
    cat = str(category).lower().strip()
    try:
        dec_val = Decimal(str(value).strip())
    except InvalidOperation as exc:
        raise CalculationError("Invalid numeric value for conversion.", "INVALID_NUMBER") from exc

    with localcontext() as ctx:
        ctx.prec = WORKING_PRECISION
        if cat == "temperature":
            result = _convert_temperature(dec_val, from_unit, to_unit)
        else:
            if cat not in UNIT_FACTORS:
                raise CalculationError(f"Unknown unit category '{category}'.", "INVALID_CATEGORY")
            table = UNIT_FACTORS[cat]
            if from_unit not in table or to_unit not in table:
                raise CalculationError(
                    f"Invalid unit(s) '{from_unit}' -> '{to_unit}' for {cat}.",
                    "INVALID_UNIT",
                )
            base_val = dec_val * table[from_unit]
            result = base_val / table[to_unit]

    plain = format_decimal(result, precision=12)
    return {
        "category": cat,
        "input": format_decimal(dec_val, precision=15),
        "from_unit": from_unit,
        "to_unit": to_unit,
        "result": plain,
        "display": format_display_with_commas(plain),
    }


def _convert_temperature(val: Decimal, src: str, dst: str) -> Decimal:
    allowed = {"C", "F", "K"}
    s = src.upper()
    d = dst.upper()
    if s not in allowed or d not in allowed:
        raise CalculationError("Temperature units must be C, F, or K.", "INVALID_UNIT")

    # Convert to Kelvin first
    if s == "C":
        k = val + Decimal("273.15")
    elif s == "F":
        k = (val - Decimal(32)) * Decimal(5) / Decimal(9) + Decimal("273.15")
    else:
        k = val

    if k < 0:
        raise CalculationError("Temperature cannot be below absolute zero (0 K).", "DOMAIN_ERROR")

    if d == "C":
        return k - Decimal("273.15")
    if d == "F":
        return (k - Decimal("273.15")) * Decimal(9) / Decimal(5) + Decimal(32)
    return k


# ---------------------------------------------------------------------------
# Financial Calculators (Loan/EMI, Compound Interest, Tip Split)
# ---------------------------------------------------------------------------

def calculate_finance(mode: str, params: dict[str, Any]) -> dict[str, Any]:
    """Compute exact financial summaries for loan EMI, compound interest, or tip split."""
    mode_l = str(mode).lower().strip()

    def _num(key: str, default: str | None = None) -> Decimal:
        raw = params.get(key, default)
        if raw is None or str(raw).strip() == "":
            raise CalculationError(f"Missing parameter '{key}'.", "INVALID_ARGS")
        try:
            return Decimal(str(raw).strip())
        except InvalidOperation as exc:
            raise CalculationError(f"Invalid number for '{key}'.", "INVALID_NUMBER") from exc

    with localcontext() as ctx:
        ctx.prec = WORKING_PRECISION

        if mode_l == "loan":
            principal = _num("principal")
            annual_rate = _num("annual_rate")
            years = _num("years")
            if principal <= 0 or annual_rate < 0 or years <= 0:
                raise CalculationError("Principal and term must be > 0; rate must be ≥ 0.", "DOMAIN_ERROR")
            months = int((years * Decimal(12)).to_integral_value(rounding=ROUND_HALF_UP))
            if months <= 0 or months > 1200:
                raise CalculationError("Loan term must be between 1 and 1200 months.", "DOMAIN_ERROR")
            r = annual_rate / Decimal(1200)
            if r.is_zero():
                monthly = principal / Decimal(months)
            else:
                factor = (Decimal(1) + r) ** months
                monthly = principal * r * factor / (factor - Decimal(1))
            total_paid = monthly * Decimal(months)
            total_interest = total_paid - principal
            return {
                "mode": "loan",
                "months": months,
                "monthly_payment": f"{monthly:.2f}",
                "total_interest": f"{total_interest:.2f}",
                "total_payment": f"{total_paid:.2f}",
            }

        if mode_l == "compound":
            principal = _num("principal")
            annual_rate = _num("annual_rate")
            years = _num("years")
            contrib = _num("monthly_contribution", "0")
            compounds = _num("compounds_per_year", "12")
            if principal < 0 or annual_rate < 0 or years <= 0 or contrib < 0 or compounds <= 0:
                raise CalculationError("Check compound interest inputs (must be non-negative; years/frequency > 0).", "DOMAIN_ERROR")
            n = compounds
            r = annual_rate / Decimal(100)
            # Base principal growth
            base_fv = principal * _pow_decimal(Decimal(1) + r / n, n * years)
            # Monthly contribution future value (approx aligned to monthly compounding rate)
            months = years * Decimal(12)
            eff_monthly_r = _pow_decimal(Decimal(1) + r / n, n / Decimal(12)) - Decimal(1)
            if eff_monthly_r.is_zero():
                contrib_fv = contrib * months
            else:
                contrib_fv = contrib * (_pow_decimal(Decimal(1) + eff_monthly_r, months) - Decimal(1)) / eff_monthly_r
            total = base_fv + contrib_fv
            total_contrib = principal + contrib * months
            earnings = total - total_contrib
            return {
                "mode": "compound",
                "final_balance": f"{total:.2f}",
                "total_contributions": f"{total_contrib:.2f}",
                "total_interest": f"{earnings:.2f}",
            }

        if mode_l == "tip":
            bill = _num("bill")
            tip_pct = _num("tip_percent", "15")
            people = int(_num("people", "1").to_integral_value(rounding=ROUND_HALF_UP))
            if bill < 0 or tip_pct < 0 or people < 1:
                raise CalculationError("Bill and tip must be ≥ 0; people must be ≥ 1.", "DOMAIN_ERROR")
            tip_total = bill * tip_pct / Decimal(100)
            grand_total = bill + tip_total
            return {
                "mode": "tip",
                "tip_amount": f"{tip_total:.2f}",
                "total_bill": f"{grand_total:.2f}",
                "tip_per_person": f"{tip_total / Decimal(people):.2f}",
                "total_per_person": f"{grand_total / Decimal(people):.2f}",
            }

    raise CalculationError(f"Unknown finance mode '{mode}'.", "INVALID_MODE")
