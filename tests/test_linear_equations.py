"""Tests for the exact linear-equation solver (``openstudy.linear_equations``).

They cover normal solutions, fractions, negative values, the special cases with
a = 0, invalid argument types and the command-line behaviour (exit codes).
"""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction

from openstudy.linear_equations import (
    LinearEquationError,
    format_equation,
    format_solution,
    main,
    solve_linear,
)


class SolveLinearTests(unittest.TestCase):
    """The mathematical core: solve a*x + b = 0 exactly."""

    def test_integer_solution(self):
        """2x - 6 = 0 gives exactly 3."""
        self.assertEqual(solve_linear(2, -6), Fraction(3))

    def test_fractional_solution(self):
        """Non-integer answers stay exact fractions (-3/2, -2/3) instead of rounded decimals."""
        self.assertEqual(solve_linear(2, 3), Fraction(-3, 2))
        self.assertEqual(solve_linear(6, 4), Fraction(-2, 3))

    def test_negative_coefficients(self):
        """Signs are handled correctly for negative a and b."""
        self.assertEqual(solve_linear(-4, 8), Fraction(2))
        self.assertEqual(solve_linear(-3, -6), Fraction(-2))
        self.assertEqual(solve_linear(-2, 3), Fraction(3, 2))

    def test_zero_b_gives_zero(self):
        """When b = 0 the solution is 0."""
        self.assertEqual(solve_linear(5, 0), Fraction(0))

    def test_solution_satisfies_equation(self):
        """Self-check: substituting x back must give 0, for every a (not 0) and b from -5 to 5."""
        for a in range(-5, 6):
            for b in range(-5, 6):
                if a != 0:
                    self.assertEqual(a * solve_linear(a, b) + b, 0)

    def test_a_zero_no_solution(self):
        """0x + 5 = 0 is impossible, so the error says there is no solution."""
        with self.assertRaisesRegex(LinearEquationError, "no solution"):
            solve_linear(0, 5)

    def test_a_zero_infinitely_many_solutions(self):
        """0x + 0 = 0 is always true, so the error says every number is a solution."""
        with self.assertRaisesRegex(LinearEquationError, "infinitely many"):
            solve_linear(0, 0)

    def test_invalid_input(self):
        """Floats, text, None and booleans are rejected with TypeError."""
        for a, b in [(1.5, 2), (2, "3"), (None, 1), (1, None), (True, 2), (2, False)]:
            with self.subTest(a=a, b=b):
                with self.assertRaises(TypeError):
                    solve_linear(a, b)

    def test_format_solution(self):
        """Whole numbers print as 'x = 3' and fractions as 'x = -3/2'."""
        self.assertEqual(format_solution(Fraction(3)), "x = 3")
        self.assertEqual(format_solution(Fraction(-3, 2)), "x = -3/2")


class FormatEquationTests(unittest.TestCase):
    """How the equation is written back to the student."""

    def test_signs(self):
        """The sign of b is shown as '+' or '-' (no 'x + -6')."""
        self.assertEqual(format_equation(2, -6), "2x - 6 = 0")
        self.assertEqual(format_equation(-4, 8), "-4x + 8 = 0")
        self.assertEqual(format_equation(3, 0), "3x + 0 = 0")


class CommandLineTests(unittest.TestCase):
    """The terminal behaviour: printed text and exit codes (0 solved, 1 no unique solution, 2 bad usage)."""

    def run_main(self, argv):
        """Run the solver's main() in-process; return (exit code, stdout, stderr)."""
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = main(argv)
            except SystemExit as exit_:
                code = exit_.code
        return code, out.getvalue(), err.getvalue()

    def test_success(self):
        """A valid equation prints the solution and exits with code 0."""
        code, out, _ = self.run_main(["2", "-6"])
        self.assertEqual(code, 0)
        self.assertIn("x = 3", out)

    def test_fraction_output(self):
        """Fractions are printed in fraction form."""
        code, out, _ = self.run_main(["2", "3"])
        self.assertEqual(code, 0)
        self.assertIn("x = -3/2", out)

    def test_negative_argument(self):
        """Negative numbers are accepted as plain arguments."""
        code, out, _ = self.run_main(["-4", "8"])
        self.assertEqual(code, 0)
        self.assertIn("x = 2", out)

    def test_a_zero(self):
        """a = 0 prints the explanation on stderr and exits with code 1."""
        code, _, err = self.run_main(["0", "5"])
        self.assertEqual(code, 1)
        self.assertIn("no solution", err)

    def test_invalid_argument(self):
        """Non-integer arguments produce a usage error (exit code 2)."""
        code, _, err = self.run_main(["1.5", "2"])
        self.assertEqual(code, 2)
        self.assertIn("not an integer", err)

    def test_missing_argument(self):
        """A missing argument produces a usage error (exit code 2)."""
        code, _, _ = self.run_main(["2"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
