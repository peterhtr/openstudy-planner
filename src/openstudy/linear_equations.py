"""Solve linear equations of the form ``a*x + b = 0`` with exact arithmetic.

Floating point numbers cannot represent a result such as -3/2 or 2/3 exactly in
every case, so this module uses ``fractions.Fraction``. A ``Fraction`` always
holds the exact rational answer, already reduced to lowest terms.

Run it from the terminal (from the repository root)::

    PYTHONPATH=src python3 -m openstudy.linear_equations 2 -6
"""

import argparse
import sys
from fractions import Fraction
from typing import List, Optional


class LinearEquationError(ValueError):
    """Raised when ``a*x + b = 0`` has no unique solution (``a == 0``).

    It subclasses ``ValueError`` so callers can catch either this specific error
    or the more general built-in one.
    """


def _require_int(name: str, value: object) -> int:
    """Return ``value`` if it is a real integer, otherwise raise ``TypeError``."""
    # In Python, ``bool`` is a subclass of ``int`` (True == 1). Neither True nor
    # False is a meaningful coefficient, so booleans are rejected explicitly.
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
    return value


def solve_linear(a: int, b: int) -> Fraction:
    """Return the exact solution ``x`` of ``a*x + b = 0``.

    Algebra: a*x + b = 0  ->  a*x = -b  ->  x = -b / a  (only valid when a != 0).

    Raises:
        TypeError: if ``a`` or ``b`` is not an integer.
        LinearEquationError: if ``a == 0`` (no solution, or infinitely many).
    """
    a = _require_int("a", a)
    b = _require_int("b", b)

    if a == 0:
        # With a == 0 the equation becomes 0*x + b = 0, which does not depend on x:
        #   * b == 0 -> "0 = 0" is always true, so every number is a solution.
        #   * b != 0 -> "b = 0" is never true, so there is no solution at all.
        # The two cases are different mathematically, so they get different messages.
        if b == 0:
            raise LinearEquationError(
                "a = 0 and b = 0: every real number is a solution (infinitely many solutions)"
            )
        raise LinearEquationError(f"a = 0 and b = {b}: the equation has no solution")

    # Fraction(-b, a) keeps the exact value and normalises the sign, so
    # Fraction(-6, -2) and Fraction(6, 2) are both stored as 3.
    return Fraction(-b, a)


def format_solution(x: Fraction) -> str:
    """Format a solution as ``x = 3`` or ``x = -3/2`` (``str(Fraction)`` does the work)."""
    return f"x = {x}"


def format_equation(a: int, b: int) -> str:
    """Format ``a*x + b = 0`` readably, e.g. ``2x - 6 = 0``.

    Writing "2x + -6" would be correct but awkward to read, so the sign of ``b``
    is moved in front of its absolute value.
    """
    sign = "-" if b < 0 else "+"
    return f"{a}x {sign} {abs(b)} = 0"


def _parse_int(text: str) -> int:
    """Convert a command-line word to ``int`` or report a friendly error."""
    try:
        return int(text)
    except ValueError:
        # argparse turns ArgumentTypeError into a usage message and exit status 2.
        # ``from None`` hides the technical int() traceback from the student.
        raise argparse.ArgumentTypeError(f"{text!r} is not an integer") from None


def main(argv: Optional[List[str]] = None) -> int:
    """Command-line entry point. Returns the process exit code.

    Exit codes: 0 = solved, 1 = no unique solution, 2 = invalid arguments.
    ``argv`` can be passed in by tests; when it is ``None`` argparse reads the
    real command line.
    """
    parser = argparse.ArgumentParser(
        prog="python -m openstudy.linear_equations",
        description="Solve a*x + b = 0 for integer coefficients a and b.",
    )
    # Negative numbers such as "-6" are accepted as positional values because
    # this parser defines no options that look like negative numbers.
    parser.add_argument("a", type=_parse_int, help="integer coefficient a")
    parser.add_argument("b", type=_parse_int, help="integer coefficient b")
    args = parser.parse_args(argv)  # exits with status 2 on invalid input

    try:
        x = solve_linear(args.a, args.b)
    except LinearEquationError as error:
        # An expected, explainable situation: report it on stderr, no traceback.
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(f"{format_equation(args.a, args.b)}  ->  {format_solution(x)}")
    return 0


# Only run when executed as a script / with ``-m``, never when imported by tests.
if __name__ == "__main__":
    sys.exit(main())
