import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "physics"))
from tooth import BETA_L, Tooth, length_for, uniform_f1  # noqa: E402


class UniformCantilever(unittest.TestCase):
    def setUp(self):
        self.t = Tooth(L=0.030, b=1.2e-3, h=0.5e-3, n=80)

    def test_fundamental_matches_closed_form(self):
        f, _ = self.t.modes(4)
        self.assertAlmostEqual(f[0] / uniform_f1(0.030, 0.5e-3), 1.0, places=5)

    def test_overtone_ratios_match_analytic(self):
        f, _ = self.t.modes(4)
        for k in range(1, 4):
            want = (BETA_L[k] / BETA_L[0]) ** 2
            self.assertAlmostEqual(f[k] / f[0], want, places=4)

    def test_length_for_inverts(self):
        L = length_for(440.0, 0.5e-3)
        self.assertAlmostEqual(uniform_f1(L, 0.5e-3), 440.0, places=6)

    def test_sensitivity_matches_finite_difference(self):
        # thicken one element (root, middle, tip) by 0.1% and re-solve
        from scipy.linalg import eigh
        t = self.t
        lam0 = eigh(t.K, t.M, eigvals_only=True)[0]
        sens = t.sensitivity(0)
        d = 1e-3
        for e in (5, 40, 70):
            K, M = t.K_full.copy(), t.M_full.copy()
            sl = slice(2 * e, 2 * e + 4)
            K[sl, sl] += t.Ke[e] * ((1 + d) ** 3 - 1)
            M[sl, sl] += t.Me_steel[e] * d
            lam1 = eigh(K[2:, 2:], M[2:, 2:], eigvals_only=True)[0]
            fd = 0.5 * np.log(lam1 / lam0) / np.log(1 + d)
            self.assertAlmostEqual(fd / sens[e], 1.0, delta=0.02)

    def test_sensitivities_sum_to_one(self):
        # thickening every element by a factor c scales f by c (f ~ h for uniform width)
        self.assertAlmostEqual(self.t.sensitivity(0).sum(), 1.0, places=4)

    def test_pluck_shares_sum_to_static(self):
        p = Tooth(L=0.030, b=1.2e-3, h=0.5e-3, n=200).pluck(k=40, F=1.0)
        self.assertAlmostEqual(p["moment"].sum(), -1.0, delta=1e-3)
        self.assertAlmostEqual(abs(p["shear"].sum()), 1.0, delta=0.08)

    def test_lead_lowers_pitch(self):
        lead = Tooth(L=0.030, b=1.2e-3, h=0.5e-3, n=80, lead=(0.6, 1.0, 0.05e-3))
        self.assertLess(lead.modes(1)[0][0], self.t.modes(1)[0][0])


if __name__ == "__main__":
    unittest.main()
