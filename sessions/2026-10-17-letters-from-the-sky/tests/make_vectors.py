"""Grow a crystal with the C model through a few weather changes and save, for every
ice site in one wedge, its attachment time and ice mass (as exact 2^-40 multiples),
for tests/test_flake_js.mjs to compare against the JavaScript port."""
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "model"))
from flake import Flake, schedule  # noqa: E402
import channel as C  # noqa: E402

R = 70
plan = [(0.5, 150), (0.42, 300), (0.65, 120), (0.42, 200), (0.65, 300), (0.55, 250)]
f = Flake(R=R, rho=plan[0][0])
for rho, T in plan:
    f.grow(schedule(C.weather(rho), T), stop_r=R - 4)
L, h = f.L, f.h
a, tatt, c = f.grid("a"), f.grid("tatt"), f.grid("c")
sites = []
for r in range(L):
    for q in range(L):
        if a[r, q]:
            x, z = q - h, r - h
            sites.append([x, z, int(tatt[r, q]), int(round(c[r, q] * 2 ** 40))])
out = dict(R=R, plan=plan, base=C.BASE, steps=int(f.t), radius=f.radius(), sites=sites,
           d_sum=int(np.round(f.d[f.kind == 1] * 2 ** 40).astype(np.int64).sum()))
(HERE / "vectors.json").write_text(json.dumps(out))
print("steps", f.t, "ice sites", len(sites), "radius", f.radius())

# a second case: the wedge with symmetric noise, as the page grows its letters
from flake import WedgeFlake  # noqa: E402

g = WedgeFlake(R=R, rho=0.5)
g.grow(schedule(C.weather(0.5), 10 ** 5), stop_r=10)
nuc = g.t
g.sigma = 1e-3
g.rng.value = 12345
sched = np.concatenate([schedule(C.weather(rho), T) for rho, T in plan[1:]])
g.grow(sched, stop_r=R - 4)
ice = np.nonzero(g.a[:-1])[0]
rep = g.tb["rep"]
noisy = dict(sigma=1e-3, seed=12345, nucleus_steps=int(nuc), steps=int(g.t),
             sites=[[int(rep[i, 0]), int(rep[i, 1]), int(g.tatt[i]), int(round(g.c[i] * 2 ** 40))] for i in ice])
out["noisy"] = noisy
(HERE / "vectors.json").write_text(json.dumps(out))
print("noisy wedge: steps", g.t, "ice sites", len(ice))
