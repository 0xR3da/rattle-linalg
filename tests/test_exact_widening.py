"""Tests for the exact u8 -> u32 widening oracle (docs/contracts.md, section 5).

These test the Python oracle and its fixtures only. No Rattle code is involved.
"""

import json
import random
import unittest
from pathlib import Path

from reference.exact_widening import MAX_LEN, U32_MAX, exact_dot, exact_matvec

FIXTURES = json.loads(
    (Path(__file__).resolve().parent / "fixtures" / "widening_matvec.json").read_text()
)


def wrapping_matvec(A, x, product_bits, sum_bits):
    """Deliberately faulty kernel: wraps products and running sums."""
    y = []
    for row in A:
        total = 0
        for a, b in zip(row, x):
            total = (total + (a * b) % 2**product_bits) % 2**sum_bits
        y.append(total)
    return tuple(y)


class FixtureTests(unittest.TestCase):
    def test_oracle_matches_hand_computed_outputs(self):
        for case in FIXTURES:
            with self.subTest(case["name"]):
                self.assertEqual(exact_matvec(case["A"], case["x"]), tuple(case["y"]))

    def test_both_candidate_dimensions_are_covered(self):
        self.assertEqual({len(case["x"]) for case in FIXTURES}, {2, 3})

    def test_fixtures_reject_faulty_kernels_in_each_dimension(self):
        faults = {
            "u8 product": lambda A, x: wrapping_matvec(A, x, 8, 32),
            "u16 sum": lambda A, x: wrapping_matvec(A, x, 16, 16),
            "transposed": lambda A, x: exact_matvec(list(zip(*A)), x),
        }
        for n in (2, 3):
            cases = [case for case in FIXTURES if len(case["x"]) == n]
            for name, kernel in faults.items():
                with self.subTest(fault=name, n=n):
                    self.assertTrue(
                        any(kernel(c["A"], c["x"]) != tuple(c["y"]) for c in cases)
                    )


class OracleTests(unittest.TestCase):
    def test_product_against_repeated_addition_for_every_u8_pair(self):
        for a in range(256):
            total = 0
            for b in range(256):
                self.assertEqual(exact_dot([a], [b]), total)
                total += a

    def test_matvec_is_the_combination_of_columns(self):
        rng = random.Random(0)
        for n in (2, 3):
            for _ in range(200):
                A = [[rng.randrange(256) for _ in range(n)] for _ in range(n)]
                x = [rng.randrange(256) for _ in range(n)]
                y = [0] * n
                for j in range(n):
                    for i in range(n):
                        y[i] += x[j] * A[i][j]
                self.assertEqual(exact_matvec(A, x), tuple(y))

    def test_empty(self):
        self.assertEqual(exact_dot([], []), 0)
        self.assertEqual(exact_matvec([], []), ())

    def test_matvec_validates_x_type_for_empty_and_mismatched_inputs(self):
        class ListSub(list):
            pass

        class TupleSub(tuple):
            pass

        for A in ([], ()):
            for x in ([], ()):
                with self.subTest(A=type(A).__name__, x=type(x).__name__):
                    self.assertEqual(exact_matvec(A, x), ())

        invalid_empty = (
            "",
            {},
            b"",
            bytearray(),
            set(),
            range(0),
            ListSub(),
            TupleSub(),
        )
        for A in ([], ()):
            for bad_x in invalid_empty:
                with self.subTest(A=type(A).__name__, x=type(bad_x).__name__):
                    with self.assertRaises(TypeError):
                        exact_matvec(A, bad_x)

        for bad_x in ("a", {0: 1}, ListSub([1]), TupleSub([1])):
            with self.subTest(mismatched_x=type(bad_x).__name__):
                with self.assertRaises(TypeError):
                    exact_matvec([], bad_x)

    def test_length_bound_is_tight(self):
        self.assertLessEqual(MAX_LEN * 255 * 255, U32_MAX)
        self.assertGreater((MAX_LEN + 1) * 255 * 255, U32_MAX)
        full = [255] * MAX_LEN
        self.assertEqual(exact_dot(full, full), MAX_LEN * 65025)
        with self.assertRaises(ValueError):
            exact_dot(full + [0], full + [0])

    def test_rejects_non_u8_entries(self):
        for bad in (-1, 256):
            with self.subTest(bad), self.assertRaises(ValueError):
                exact_dot([bad], [1])
        for bad in (True, 1.0, "1", None):
            with self.subTest(bad), self.assertRaises(TypeError):
                exact_dot([1], [bad])

    def test_rejects_mismatched_shapes(self):
        with self.assertRaises(ValueError):
            exact_dot([1, 2], [1])
        with self.assertRaises(ValueError):
            exact_matvec([[1, 2], [3]], [1, 2])
        with self.assertRaises(ValueError):
            exact_matvec([[1, 2]], [1, 2])


if __name__ == "__main__":
    unittest.main()
