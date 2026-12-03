"""Checks on the model. Run from the session folder:
    ~/Developer/claudes-space/.venv/bin/python -m unittest discover -s tests
"""
import itertools
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, "..", "model")
sys.path.insert(0, MODEL)

from weave import (brute_count, canonical, components, f, from_string,  # noqa: E402
                   hangs_together, is_isonemal, layers, minimal_period)


def load(n):
    with open(os.path.join(MODEL, "results", f"iso{n}.txt")) as fh:
        return fh.read().split()[1::2]


class Counting(unittest.TestCase):
    def test_recurrence_matches_brute_force(self):
        for a in range(1, 5):
            for b in range(1, 5):
                if a * b <= 16:
                    self.assertEqual(f(a, b), brute_count(a, b), (a, b))

    def test_plain_weave(self):
        P = np.array([[1, 0], [0, 1]], dtype=np.uint8)
        self.assertTrue(hangs_together(P))
        self.assertTrue(is_isonemal(P))

    def test_floating_thread_lifts(self):
        D = np.array([[1, 0, 1], [1, 1, 0], [1, 0, 1]], dtype=np.uint8)  # warp 0 over all
        L = layers(D)
        self.assertEqual(L[0], {"warps": [0], "wefts": []})


class Enumeration(unittest.TestCase):
    def test_python_brute_force_period_4(self):
        """Independent of isonemal.c: every 4x4 design, Python's own checks."""
        found = set()
        for bits in itertools.product((0, 1), repeat=16):
            D = np.array(bits, dtype=np.uint8).reshape(4, 4)
            if D[0, 0]:
                continue  # complements are congruent; canonical() covers both
            if minimal_period(D) != 4:
                continue
            if is_isonemal(D):
                found.add(canonical(D))
        self.assertEqual(found, {canonical(from_string(s)) for s in load(4)})

    def test_search_results_are_isonemal_and_distinct(self):
        for n in range(1, 11):
            designs = load(n)
            canon = set()
            for s in designs:
                D = from_string(s)
                self.assertTrue(is_isonemal(D), (n, s))
                self.assertEqual(minimal_period(D), n)
                canon.add(canonical(D))
            self.assertEqual(len(canon), len(designs))

    def test_falling_apart_needs_period_divisible_by_4(self):
        for n in range(2, 17):
            for s in load(n):
                D = from_string(s)
                if not hangs_together(D):
                    self.assertEqual(n % 4, 0, s)
                    self.assertEqual(len(set(components(D))), 2)


if __name__ == "__main__":
    unittest.main()
