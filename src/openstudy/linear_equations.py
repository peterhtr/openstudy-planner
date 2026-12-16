"""Solve linear equations of the form ``a*x + b = 0`` with exact arithmetic."""

import argparse
import sys
from fractions import Fraction
from typing import List, Optional


class LinearEquationError(ValueError):
    """Raised when ``a*x + b = 0`` has no unique solution (``a == 0``)."""


def _require_int(name: str, value: object) -> int:
    # bool is a subclass of int in Python, but True/False are not valid coefficients.
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
    return value


def solve_linear(a: int, b: int) -> Fraction:
    """Return the exact solution ``x`` of ``a*x + b = 0``.

    Raises:
        TypeError: if ``a`` or ``b`` is not an integer.
        LinearEquationError: if ``a == 0`` (no solution, or infinitely many).
    """
    a = _require_int("a", a)
    b = _require_int("b", b)
    if a == 0:
        if b == 0:
            raise LinearEquationError(
                "a = 0 and b = 0: every real number is a solution (infinitely many solutions)"
            )
        raise LinearEquationError(f"a = 0 and b = {b}: the equation has no solution")
    return Fraction(-b, a)


def format_solution(x: Fraction) -> str:
    """Format a solution as ``x = 3`` or ``x = -3/2``."""
    return f"x = {x}"


def format_equation(a: int, b: int) -> str:
    """Format ``a*x + b = 0`` readably, e.g. ``2x - 6 = 0``."""
    sign = "-" if b < 0 else "+"
    return f"{a}x {sign} {abs(b)} = 0"


def _parse_int(text: str) -> int:
    try:
        return int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not an integer") from None


def main(argv: Optional[List[str]] = None) -> int:
    """Command-line entry point. Returns the process exit code."""
    parser = argparse.ArgumentParser(
        prog="python -m openstudy.linear_equations",
        description="Solve a*x + b = 0 for integer coefficients a and b.",
    )
    parser.add_argument("a", type=_parse_int, help="integer coefficient a")
    parser.add_argument("b", type=_parse_int, help="integer coefficient b")
    args = parser.parse_args(argv)  # exits with status 2 on invalid input

    try:
        x = solve_linear(args.a, args.b)
    except LinearEquationError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(f"{format_equation(args.a, args.b)}  ->  {format_solution(x)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
