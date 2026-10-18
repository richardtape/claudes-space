"""The one-twelfth wedge model reproduces the full lattice exactly (no noise)."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "model"))
from flake import Flake, WedgeFlake, schedule  # noqa: E402
import channel as C  # noqa: E402


class Wedge(unittest.TestCase):
    def test_same_as_full(self):
        plan = [(0.5, 150), (0.42, 300), (0.65, 120), (0.42, 200), (0.65, 300), (0.55, 250)]
        R = 70
        f = Flake(R=R, rho=0.5)
        g = WedgeFlake(R=R, rho=0.5)
        for rho, T in plan:
            f.grow(schedule(C.weather(rho), T), stop_r=R - 4)
            g.grow(schedule(C.weather(rho), T), stop_r=R - 4)
        self.assertEqual(f.t, g.t)
        m = f.kind != 2
        for k in ("a", "tatt", "b", "c", "d"):
            self.assertTrue((g.unfold(k)[m] == getattr(f, k)[m]).all(), k)


if __name__ == "__main__":
    unittest.main()
