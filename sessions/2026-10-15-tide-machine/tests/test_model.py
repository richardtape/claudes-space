"""Tests for the machine. Run from the session folder:

    ~/Developer/claudes-space/.venv/bin/python -m unittest discover -s tests
"""
import json
import pathlib
import sys
import unittest

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "model"))
import stations as S  # noqa: E402
import tide  # noqa: E402


class Astronomy(unittest.TestCase):
    def test_speeds_match_noaa_listing(self):
        for sid in S.ids():
            for name, sp in S.harcon_speeds(sid).items():
                self.assertAlmostEqual(tide.speed(name), sp, delta=2e-5, msg=f"{sid} {name}")

    def test_m2_node_factor_range(self):
        # Over the 18.61-year node cycle f(M2) swings between about 0.963 and 1.038.
        N = np.linspace(0, 360, 721)
        f = tide.f_terms(tide.node_terms(N, np.zeros_like(N)))["M2"]
        self.assertAlmostEqual(f.min(), 0.963, delta=0.001)
        self.assertAlmostEqual(f.max(), 1.038, delta=0.001)
        self.assertAlmostEqual(float(N[np.argmin(f)]) % 360, 0.0, delta=0.5)

    def test_xi_nu_small_and_continuous(self):
        N = np.linspace(0, 360, 3601)
        n = tide.node_terms(N, np.zeros_like(N))
        for k in ("xi", "nu"):
            v = np.degrees(n[k])
            self.assertLess(np.abs(v).max(), 14)
            self.assertLess(np.abs(np.diff(v)).max(), 0.05)


class AgainstNOAA(unittest.TestCase):
    def test_2026_six_minute_predictions(self):
        for sid in S.ids():
            t, v = S.pred6(sid)
            hc = {k: x for k, x in S.harcon(sid).items() if x[0] > 0}
            r = tide.predict(t, hc) - v
            self.assertLess(np.sqrt(np.mean(r ** 2)), 0.0006, sid)   # rounding alone gives 0.00029
            self.assertLess(np.abs(r).max(), 0.002, sid)

    def test_new_year_step_is_in_noaas_series(self):
        ny = json.loads((ROOT / "model" / "newyear.json").read_text())
        a = ny["9455920"]["2026"]
        self.assertLess(a["before_vs_old"], 1.0)
        self.assertLess(a["after_vs_new"], 1.0)
        self.assertGreater(a["after_vs_old"], 50)
        self.assertLess(a["jump_mm"], -100)


if __name__ == "__main__":
    unittest.main()
