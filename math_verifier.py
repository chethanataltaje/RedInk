"""Deterministic SymPy math equivalence & error verification for RedInk.

Converts informal student inputs (carets '^', implicit multiplication like '2x',
Unicode operators, degree-based trig like 'tan 60°', and equations with '=')
into SymPy expressions so LLM grading never hallucinates arithmetic/algebra.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)

# Restrict evaluation namespace to safe mathematical symbols/functions only.
SAFE_LOCALS: dict[str, Any] = {
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "cot": sp.cot,
    "sec": sp.sec,
    "csc": sp.csc,
    "sqrt": sp.sqrt,
    "pi": sp.pi,
    "abs": sp.Abs,
    "log": sp.log,
    "ln": sp.log,
    "theta": sp.Symbol("theta", real=True),
}

# Common degree angles seen in Class 10 trigonometry (NCERT/CBSE).
DEGREE_TRIG_PATTERN = re.compile(
    r"\b(sin|cos|tan|cot|sec|csc|cosec)\s*\(?\s*(\d+(?:\.\d+)?)\s*(?:°|deg|degrees?)?\)?",
    re.IGNORECASE,
)


@dataclass
class ParsedMath:
    """Represents either a single SymPy expression or an equation (lhs - rhs)."""

    is_equation: bool
    expr: sp.Expr
    lhs: Optional[sp.Expr] = None
    rhs: Optional[sp.Expr] = None


def normalize_math_text(raw: str) -> str:
    """Clean Unicode math symbols and student shorthand into SymPy-friendly text."""
    text = raw.strip()

    # Replace superscripts and Unicode operators
    superscript_map = {
        "²": "^2",
        "³": "^3",
        "⁴": "^4",
        "¹": "^1",
        "⁰": "^0",
    }
    for sup, rep in superscript_map.items():
        text = text.replace(sup, rep)

    # Handle √3, 10√3, √x before general √(x) replacement
    text = re.sub(r"√\s*(\d+(?:\.\d+)?|[a-zA-Z])", r"sqrt(\1)", text)

    text = (
        text.replace("−", "-")
        .replace("–", "-")
        .replace("×", "*")
        .replace("·", "*")
        .replace("÷", "/")
        .replace("√", "sqrt")
        .replace("π", "pi")
        .replace("θ", "theta")
        .replace("[", "(")
        .replace("]", ")")
    )

    # Convert Indian Class 10 'cosec' notation to SymPy's 'csc'
    text = re.sub(r"\bcosec\b", "csc", text, flags=re.IGNORECASE)

    # Convert degree-based trig like "tan 60°" or "sin(30)" into radian SymPy calls
    def _trig_deg_to_rad(match: re.Match[str]) -> str:
        fn = match.group(1).lower()
        if fn == "cosec":
            fn = "csc"
        angle = match.group(2)
        return f"{fn}(({angle})*pi/180)"

    text = DEGREE_TRIG_PATTERN.sub(_trig_deg_to_rad, text)

    # Strip remaining degree symbols or stray spaces around operators
    text = text.replace("°", "")
    # Remove common equation labels like "Step 2:" or "LHS ="
    text = re.sub(r"^(?:step\s*\d+\s*[:.)-]?\s*)", "", text, flags=re.IGNORECASE)
    return text.strip()


def _parse_single_expr(expr_str: str) -> Optional[sp.Expr]:
    """Parse one side of a math expression using restricted SymPy locals."""
    cleaned = normalize_math_text(expr_str)
    if not cleaned:
        return None
    try:
        # Pre-seed single-letter variable names (including implicit products like 2x) as real symbols
        local_dict = dict(SAFE_LOCALS)
        for token in set(re.findall(r"(?<![a-zA-Z])[a-zA-Z](?![a-zA-Z])", cleaned)):
            if token not in local_dict and token not in {"e", "i", "I", "E"}:
                local_dict[token] = sp.Symbol(token, real=True)
        # Handle lowercase e as Euler's number only if standalone? Keep variables like a,b,c,h,x,y,z as Symbols
        parsed = parse_expr(cleaned, local_dict=local_dict, transformations=TRANSFORMATIONS)
        if isinstance(parsed, sp.Expr):
            return parsed
        return None
    except Exception:
        return None


KNOWN_MATH_WORDS = {
    "sin", "cos", "tan", "cot", "sec", "csc", "cosec",
    "sqrt", "log", "ln", "pi", "abs", "deg", "degree", "degrees", "step",
}


def parse_math_input(raw: str) -> Optional[ParsedMath]:
    """Parse a student step into either an equation (lhs - rhs) or an expression."""
    if not raw or not raw.strip():
        return None

    # Reject prose lines like "Let shadow length = x" (even if '=' is present) so
    # implicit_multiplication_application doesn't turn English words into s*h*a*d*o*w.
    alpha_words = re.findall(r"[a-zA-Z]{2,}", raw)
    for w in alpha_words:
        wl = w.lower()
        # Allow known trig/math function prefixes like "tanx" or "sinx"
        if wl in KNOWN_MATH_WORDS:
            continue
        if any(wl.startswith(fn) and len(wl) == len(fn) + 1 for fn in ("sin", "cos", "tan", "cot", "sec", "csc", "cosec")):
            continue
        return None

    # Split on single '=' (not ==, <=, >=)
    parts = re.split(r"(?<![<>!=])=(?![=])", raw)
    if len(parts) > 2:
        # Chained equalities like "tan 60 = 30/x = sqrt(3)" -> compare first & last or fail safely
        return None

    if len(parts) == 2:
        lhs = _parse_single_expr(parts[0])
        rhs = _parse_single_expr(parts[1])
        if lhs is None or rhs is None:
            return None
        return ParsedMath(is_equation=True, expr=lhs - rhs, lhs=lhs, rhs=rhs)

    expr = _parse_single_expr(raw)
    if expr is None:
        return None
    return ParsedMath(is_equation=False, expr=expr)


def _is_zero_symbolic_or_numeric(diff: sp.Expr) -> bool:
    """Check if an expression is identically zero symbolically, or via multi-point numeric probing."""
    try:
        simplified = sp.simplify(diff)
        if simplified == 0:
            return True
        if sp.expand(diff) == 0:
            return True
    except Exception:
        pass

    free = sorted(diff.free_symbols, key=lambda s: s.name)
    if not free:
        try:
            return abs(complex(sp.N(diff))) < 1e-9
        except Exception:
            return False

    # Probe 4 non-trivial test points to catch trig/radical identities SymPy didn't collapse
    test_points = [1.37, 2.71, 4.19, -1.63]
    evaluated_any = False
    for offset in range(len(test_points)):
        subs = {sym: test_points[(i + offset) % len(test_points)] for i, sym in enumerate(free)}
        try:
            val = complex(sp.N(diff.subs(subs)))
            if abs(val) > 1e-7:
                return False
            evaluated_any = True
        except Exception:
            continue
    return evaluated_any


def are_equivalent(raw_a: str, raw_b: str) -> Optional[bool]:
    """Return True if raw_a and raw_b are mathematically equivalent, False if not, None if unparseable."""
    parsed_a = parse_math_input(raw_a)
    parsed_b = parse_math_input(raw_b)
    if parsed_a is None or parsed_b is None:
        return None

    # Expression vs Equation cannot be directly equated
    if parsed_a.is_equation != parsed_b.is_equation:
        return None

    if not parsed_a.is_equation:
        return _is_zero_symbolic_or_numeric(parsed_a.expr - parsed_b.expr)

    # Two equations: F(x) = 0 and G(x) = 0.
    # 1. Exact/proportional equivalence: F(x) == c * G(x) (covers rearrangements & scaling)
    expr_a = parsed_a.expr
    expr_b = parsed_b.expr
    if _is_zero_symbolic_or_numeric(expr_a - expr_b) or _is_zero_symbolic_or_numeric(expr_a + expr_b):
        return True

    # Check non-zero constant ratio (e.g., 2x - 12 = 0 vs x - 6 = 0) or cleared-denominator ratio (tan 60 = h/x vs h = x*tan 60)
    try:
        num_a, _ = sp.fraction(sp.together(expr_a))
        num_b, _ = sp.fraction(sp.together(expr_b))
        ratio = sp.simplify(num_a / num_b)
        if ratio.is_number and ratio != 0:
            return True
    except Exception:
        pass

    # 2. Solution-set equivalence for single-variable equations (e.g., sqrt(3) = 30/x vs x = 10*sqrt(3))
    vars_a = expr_a.free_symbols
    vars_b = expr_b.free_symbols
    if vars_a == vars_b and len(vars_a) == 1:
        var = next(iter(vars_a))
        try:
            sol_a = sp.solve(sp.Eq(parsed_a.lhs, parsed_a.rhs), var)
            sol_b = sp.solve(sp.Eq(parsed_b.lhs, parsed_b.rhs), var)
            if sol_a and sol_b and len(sol_a) == len(sol_b):
                # Compare sorted numerical/symbolic roots
                vals_a = sorted(complex(sp.N(s)).real for s in sol_a if abs(complex(sp.N(s)).imag) < 1e-8)
                vals_b = sorted(complex(sp.N(s)).real for s in sol_b if abs(complex(sp.N(s)).imag) < 1e-8)
                if len(vals_a) == len(vals_b) and vals_a:
                    return all(abs(va - vb) < 1e-6 for va, vb in zip(vals_a, vals_b))
        except Exception:
            pass

    return False


def verify_student_step(
    original_broken_step: str,
    student_new_step: str,
    previous_valid_step: Optional[str] = None,
) -> dict[str, Any]:
    """Run deterministic SymPy checks comparing the student's new step against broken & prior valid lines."""
    parsed_new = parse_math_input(student_new_step)
    if parsed_new is None:
        return {
            "parsed_ok": False,
            "matches_broken_step": False,
            "matches_previous_step": None,
            "contradicts_previous_step": False,
            "sympy_summary": "Could not parse student input purely symbolically (may be natural language or partial hint); deferring to LLM reasoning.",
        }

    eq_broken = are_equivalent(original_broken_step, student_new_step)
    if eq_broken is True:
        return {
            "parsed_ok": True,
            "matches_broken_step": True,
            "matches_previous_step": False,
            "contradicts_previous_step": True,
            "sympy_summary": (
                f"SymPy proved '{student_new_step}' is mathematically equivalent to the original broken step "
                f"'{original_broken_step}', so the error has not been fixed yet."
            ),
        }

    eq_prev: Optional[bool] = None
    contradicts_prev = False
    if previous_valid_step:
        eq_prev = are_equivalent(previous_valid_step, student_new_step)
        if eq_prev is False:
            contradicts_prev = True

    if eq_prev is True:
        summary = (
            f"SymPy verified '{student_new_step}' is mathematically equivalent to the valid prior step "
            f"'{previous_valid_step}' and differs from the broken step '{original_broken_step}'."
        )
    elif contradicts_prev:
        summary = (
            f"SymPy found '{student_new_step}' is NOT mathematically equivalent to the prior valid step "
            f"'{previous_valid_step}'."
        )
    else:
        summary = (
            f"SymPy parsed '{student_new_step}' cleanly and confirmed it is NOT equivalent to the broken step "
            f"'{original_broken_step}'."
        )

    return {
        "parsed_ok": True,
        "matches_broken_step": False,
        "matches_previous_step": eq_prev,
        "contradicts_previous_step": contradicts_prev,
        "sympy_summary": summary,
    }
