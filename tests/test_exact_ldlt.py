"""Tests for the exact LDL^T reference model (docs/contracts.md, section 3)."""

import copy
import random
import subprocess
import sys
import unittest
from fractions import Fraction as Q
from itertools import permutations
from math import prod
from pathlib import Path

from reference.certificate import CertificateError, check_certificate
from reference.exact_ldlt import LdltSolve, NonPositiveDefinite, solve_spd_exact

ROOT = Path(__file__).resolve().parent.parent
TINY = Q(1, 2**54)

README_A, README_B = [[4, 2], [2, 10]], [8, 22]
README_L, README_D, README_X = [[1, 0], [Q(1, 2), 1]], [4, 9], [1, 2]


class LyingList(list):
    """Iterates as ones, whatever indexing returns."""

    def __iter__(self):
        return iter([1] * len(self))


class TupleSubclass(tuple):
    pass


def determinant(M):
    """Leibniz formula: slow, but shares nothing with elimination."""
    n = len(M)
    total = Q(0)
    for p in permutations(range(n)):
        inversions = sum(p[i] > p[j] for i in range(n) for j in range(i + 1, n))
        total += (-1) ** inversions * prod((M[i][p[i]] for i in range(n)), start=Q(1))
    return total


def first_nonpositive_minor(A):
    """Sylvester's criterion: None exactly when symmetric A is SPD."""
    for k in range(len(A)):
        if determinant([row[: k + 1] for row in A[: k + 1]]) <= 0:
            return k
    return None


class SolveTests(unittest.TestCase):
    def assert_solved(self, A, b, L, D, x):
        result = solve_spd_exact(A, b)
        self.assertIsInstance(result, LdltSolve)
        self.assertEqual(result.L, tuple(map(tuple, L)))
        self.assertEqual(result.D, tuple(D))
        self.assertEqual(result.x, tuple(x))
        check_certificate(A, b, result.L, result.D, result.x)
        return result

    def test_readme_example(self):
        self.assert_solved(README_A, README_B, README_L, README_D, README_X)

    def test_exact_versus_rounded_input(self):
        self.assert_solved(
            [[1, 1], [1, 1 + TINY]], [2, 2 + TINY], [[1, 0], [1, 1]], [1, TINY], [1, 1]
        )
        # The same literals evaluated in binary64 lose 2^-54 before any solve.
        a11, b1 = Q(1.0 + 2.0**-54), Q(2.0 + 2.0**-54)
        self.assertEqual((a11, b1), (1, 2))
        self.assertEqual(solve_spd_exact([[1, 1], [1, a11]], [2, b1]), NonPositiveDefinite(1))

    def test_empty_system(self):
        self.assert_solved([], [], [], [], [])

    def test_non_spd_reports_first_bad_pivot(self):
        cases = [
            ("zero", [[0]], 0),
            ("negative", [[-1]], 0),
            ("zero pivot, nonzero below", [[0, 1], [1, 0]], 0),
            ("semidefinite (edge case 2a)", [[1, 2], [2, 4]], 1),
            ("indefinite (edge case 2b)", [[1, 2], [2, 3]], 1),
            ("fails at last pivot", [[2, 1, 1], [1, 2, 1], [1, 1, Q(2, 3)]], 2),
            ("first of several", [[1, 0, 0], [0, -1, 0], [0, 0, -1]], 1),
        ]
        for name, A, index in cases:
            with self.subTest(name):
                self.assertEqual(solve_spd_exact(A, [1] * len(A)), NonPositiveDefinite(index))

    def test_inputs_kept_and_outputs_are_fractions(self):
        A, b = copy.deepcopy(README_A), list(README_B)
        result = solve_spd_exact(A, b)
        self.assertEqual((A, b), (README_A, README_B))
        for value in (*result.L[0], *result.L[1], *result.D, *result.x):
            self.assertIs(type(value), Q)

    def test_rejects_bad_shapes_and_asymmetry(self):
        cases = [
            ("not square", [[1, 0]], [1]),
            ("ragged", [[1, 0], [0]], [1, 1]),
            ("b too short", README_A, [8]),
            ("b too long", README_A, [8, 22, 0]),
            ("empty A, nonempty b", [], [1]),
            ("asymmetric (edge case 7)", [[4, 2], [99, 10]], [8, 22]),
        ]
        for name, A, b in cases:
            with self.subTest(name), self.assertRaises(ValueError):
                solve_spd_exact(A, b)

    def test_rejects_inexact_or_wrong_types(self):
        cases = [
            ("float in A", [[4.0]], [1]),
            ("float in b", [[4]], [1.0]),
            ("nan", [[float("nan")]], [1]),
            ("bool", [[True]], [1]),
            ("string scalar", [["4"]], [1]),
            ("A is None", None, []),
            ("row is a string", ["4"], [1]),
            ("b is a generator", [[4]], (v for v in [1])),
        ]
        for name, A, b in cases:
            with self.subTest(name), self.assertRaises(TypeError):
                solve_spd_exact(A, b)

    def test_rejects_container_subclasses(self):
        for kind in (LyingList, TupleSubclass):
            cases = [
                ("A", kind([[1]]), [1]),
                ("A row", [kind([1])], [1]),
                ("b", [[1]], kind([1])),
            ]
            for name, A, b in cases:
                with self.subTest(name, kind=kind.__name__), self.assertRaises(TypeError):
                    solve_spd_exact(A, b)

    def test_accepts_plain_tuples(self):
        A = tuple(map(tuple, README_A))
        self.assert_solved(A, tuple(README_B), README_L, README_D, README_X)

    def test_generated_spd_systems_recover_known_factors(self):
        # LDL^T of an SPD matrix is unique, so the planted L, D, x are the answer.
        rng = random.Random(20261222)

        def rational():
            return Q(rng.randint(-9, 9), rng.randint(1, 9))

        for case in range(150):
            n = case % 6
            L = [[rational() if j < i else Q(i == j) for j in range(n)] for i in range(n)]
            D = [Q(rng.randint(1, 9), rng.randint(1, 9)) for _ in range(n)]
            x = [rational() for _ in range(n)]
            A = [
                [sum((L[i][k] * D[k] * L[j][k] for k in range(n)), Q(0)) for j in range(n)]
                for i in range(n)
            ]
            b = [sum((A[i][j] * x[j] for j in range(n)), Q(0)) for i in range(n)]
            with self.subTest(case=case, n=n):
                self.assert_solved(A, b, L, D, x)

    def test_generated_symmetric_matrices_agree_with_sylvester(self):
        rng = random.Random(54)
        outcomes = set()
        for case in range(200):
            n = 1 + case % 4
            A = [[Q(0)] * n for _ in range(n)]
            for i in range(n):
                for j in range(i + 1):
                    low = 0 if i == j else -3
                    A[i][j] = A[j][i] = Q(rng.randint(low, 6 if i == j else 3), rng.randint(1, 3))
            b = [Q(rng.randint(-5, 5)) for _ in range(n)]
            expected = first_nonpositive_minor(A)
            outcomes.add(expected)
            with self.subTest(case=case, A=A):
                result = solve_spd_exact(A, b)
                if expected is None:
                    self.assertIsInstance(result, LdltSolve)
                    check_certificate(A, b, result.L, result.D, result.x)
                else:
                    self.assertEqual(result, NonPositiveDefinite(expected))
        self.assertEqual(outcomes, {None, 0, 1, 2, 3})


class CertificateTests(unittest.TestCase):
    def assert_rejected(self, reason, A, b, L, D, x):
        with self.assertRaisesRegex(CertificateError, reason):
            check_certificate(A, b, L, D, x)

    def test_accepts_hand_written_certificate(self):
        check_certificate(README_A, README_B, README_L, README_D, README_X)

    def test_each_condition_is_checked_on_its_own(self):
        # Every witness below violates only the named condition.
        cases = [
            ("unit lower", README_A, README_B, [[2, 0], [1, 1]], [1, 9], README_X),
            ("unit lower", README_A, README_B, [[1, 1], [-4, 1]], [Q(2, 5), Q(18, 5)], README_X),
            ("positive", [[1, 2], [2, 3]], [3, 5], [[1, 0], [2, 1]], [1, -1], [1, 1]),
            ("positive", [[1, 2], [2, 4]], [3, 6], [[1, 0], [2, 1]], [1, 0], [1, 1]),
            ("reconstruct", README_A, README_B, README_L, [4, 10], README_X),
            ("reconstruct", README_A, README_B, [[1, 0], [1, 1]], README_D, README_X),
            ("reconstruct", [[4, 99], [2, 10]], [202, 22], README_L, README_D, README_X),
            ("residual", README_A, README_B, README_L, README_D, [1, 2 + TINY]),
        ]
        for reason, *witness in cases:
            with self.subTest(reason, witness=witness):
                self.assert_rejected(reason, *witness)

    def test_rejects_malformed_witnesses(self):
        good = dict(A=README_A, b=README_B, L=README_L, D=README_D, x=README_X)
        cases = [
            ("A", None),
            ("A", [[4, 2]]),
            ("b", [8]),
            ("L", [[1, 0]]),
            ("L", [[1], [Q(1, 2), 1]]),
            ("L", [[1, 0], [0.5, 1]]),
            ("L", [[True, 0], [Q(1, 2), 1]]),
            ("D", [4]),
            ("D", [4, 9, 1]),
            ("D", [4, 9.0]),
            ("x", []),
            ("x", [1, None]),
            ("x", "12"),
        ]
        for name, value in cases:
            with self.subTest(name, value=value):
                self.assert_rejected(f"^{name} must", **{**good, name: value})

    def test_rejects_float_hidden_by_list_subclass(self):
        # 3 * (1 / 3) == 1 in binary64, so only the container type gives this away.
        self.assert_rejected("^x must", [[3]], [1], [[1]], [3], LyingList([1 / 3]))

    def test_rejects_container_subclasses(self):
        good = dict(A=[[1]], b=[1], L=[[1]], D=[1], x=[1])
        for kind in (LyingList, TupleSubclass):
            cases = [(name, kind(value)) for name, value in good.items()]
            cases += [(name, [kind([1])]) for name in ("A", "L")]
            for name, value in cases:
                with self.subTest(name, value=value, kind=kind.__name__):
                    self.assert_rejected(f"^{name} must", **{**good, name: value})

    def test_empty_problem_needs_empty_witness(self):
        check_certificate([], [], [], [], [])
        self.assert_rejected("^D must", [], [], [], [1], [])


class ExampleTests(unittest.TestCase):
    def test_example_runs(self):
        run = subprocess.run(
            [sys.executable, "-m", "examples.exact_spd"],
            cwd=ROOT, capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("x = [1, 2]", run.stdout)
        self.assertIn("D = [1, 1/18014398509481984]", run.stdout)
        self.assertIn("NonPositiveDefinite(index=1)", run.stdout)


if __name__ == "__main__":
    unittest.main()
