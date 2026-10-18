"""The quantised model keeps the lattice's twelve symmetries exactly and conserves mass."""
import pathlib
import sys
import unittest

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "model"))
from flake import Flake, schedule  # noqa: E402
from explore import SETS  # noqa: E402


def images(f):
    """The twelve images of the crystal mask under the hex lattice's symmetry group."""
    L, h = f.L, f.h
    a = f.grid("a")
    r, q = np.nonzero(a)
    x, z = q - h, r - h
    y = -x - z
    out = []
    for (u, v) in [(x, z), (z, y), (y, x), (z, x), (y, z), (x, y)]:  # rotations by 120° and reflections
        for s in (1, -1):
            m = np.zeros_like(a)
            m[s * v + h, s * u + h] = 1
            out.append(m)
    return a, out


class Symmetry(unittest.TestCase):
    def test_twelvefold(self):
        for name in ("A", "D", "F"):
            w = SETS[name]
            f = Flake(R=90, rho=w["rho"])
            f.grow(schedule(w, 20000), stop_r=75)
            a, ims = images(f)
            for m in ims:
                self.assertTrue((m == a).all(), name)

    def test_mass(self):
        """Total mass changes only by what crosses in from the sky."""
        w = SETS["A"]
        f = Flake(R=90, rho=w["rho"])
        f.grow(schedule(w, 400), stop_r=200)
        inside = f.kind != 2
        q = lambda x: int(np.round(x * 2.0 ** 40).astype(np.int64).sum())  # noqa: E731
        m0 = q((f.b + f.c + f.d)[inside])
        g = f.copy()
        g.grow(schedule(w, 1), stop_r=200)
        m1 = q((g.b + g.c + g.d)[inside])
        # inflow: each open site next to the sky receives d_sky/7 per sky neighbour, and gives back its own share
        L = f.L
        nb = [1, -1, L, -L, 1 - L, -1 + L]
        flow = 0.0
        for i in np.nonzero(f.kind == 1)[0]:
            for k in nb:
                if f.kind[i + k] == 2:
                    flow += (f.d[i + k] - f.d[i]) / 7
        self.assertLess(abs((m1 - m0) / 2.0 ** 40 - flow), 1e-6)


if __name__ == "__main__":
    unittest.main()
