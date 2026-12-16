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
    def test_integer_solution(self):
        self.assertEqual(solve_linear(2, -6), Fraction(3))

    def test_fractional_solution(self):
        self.assertEqual(solve_linear(2, 3), Fraction(-3, 2))
        self.assertEqual(solve_linear(6, 4), Fraction(-2, 3))

    def test_negative_coefficients(self):
        self.assertEqual(solve_linear(-4, 8), Fraction(2))
        self.assertEqual(solve_linear(-3, -6), Fraction(-2))
        self.assertEqual(solve_linear(-2, 3), Fraction(3, 2))

    def test_zero_b_gives_zero(self):
        self.assertEqual(solve_linear(5, 0), Fraction(0))

    def test_solution_satisfies_equation(self):
        for a in range(-5, 6):
            for b in range(-5, 6):
                if a != 0:
                    self.assertEqual(a * solve_linear(a, b) + b, 0)

    def test_a_zero_no_solution(self):
        with self.assertRaisesRegex(LinearEquationError, "no solution"):
            solve_linear(0, 5)

    def test_a_zero_infinitely_many_solutions(self):
        with self.assertRaisesRegex(LinearEquationError, "infinitely many"):
            solve_linear(0, 0)

    def test_invalid_input(self):
        for a, b in [(1.5, 2), (2, "3"), (None, 1), (1, None), (True, 2), (2, False)]:
            with self.subTest(a=a, b=b):
                with self.assertRaises(TypeError):
                    solve_linear(a, b)

    def test_format_solution(self):
        self.assertEqual(format_solution(Fraction(3)), "x = 3")
        self.assertEqual(format_solution(Fraction(-3, 2)), "x = -3/2")


class FormatEquationTests(unittest.TestCase):
    def test_signs(self):
        self.assertEqual(format_equation(2, -6), "2x - 6 = 0")
        self.assertEqual(format_equation(-4, 8), "-4x + 8 = 0")
        self.assertEqual(format_equation(3, 0), "3x + 0 = 0")


class CommandLineTests(unittest.TestCase):
    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = main(argv)
            except SystemExit as exit_:
                code = exit_.code
        return code, out.getvalue(), err.getvalue()

    def test_success(self):
        code, out, _ = self.run_main(["2", "-6"])
        self.assertEqual(code, 0)
        self.assertIn("x = 3", out)

    def test_fraction_output(self):
        code, out, _ = self.run_main(["2", "3"])
        self.assertEqual(code, 0)
        self.assertIn("x = -3/2", out)

    def test_negative_argument(self):
        code, out, _ = self.run_main(["-4", "8"])
        self.assertEqual(code, 0)
        self.assertIn("x = 2", out)

    def test_a_zero(self):
        code, _, err = self.run_main(["0", "5"])
        self.assertEqual(code, 1)
        self.assertIn("no solution", err)

    def test_invalid_argument(self):
        code, _, err = self.run_main(["1.5", "2"])
        self.assertEqual(code, 2)
        self.assertIn("not an integer", err)

    def test_missing_argument(self):
        code, _, _ = self.run_main(["2"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
