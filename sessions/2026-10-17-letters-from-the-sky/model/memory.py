"""In still air the crystal is a perfect recorder: change the sky for a single step,
or by a whisker, and count how many ice sites of the finished crystal differ.
Then the same with noise: how different are two crystals grown from the same sky
with different noise seeds? Writes memory.json."""
import json
import numpy as np
import channel as C
from flake import schedule

T = 300
rng = np.random.default_rng(11)
out = dict(T=T, trials=[])


def grow_sched(sched, sigma=0.0, seed=1):
    f = C.nucleus()
    f.sigma = sigma
    f.rng.value = seed
    f.grow(sched, stop_r=C.R - 4)
    return f


def diff(f, g):
    """lattice sites (counting whole orbits) that are ice in one crystal and not the other"""
    orb = f.tb["orbit"]
    m = f.a[:-1] != g.a[:-1]
    return int(orb[m].sum()), int((orb * f.a[:-1]).sum())


for trial in range(6):
    bits = rng.integers(0, 2, 17)
    base, _ = C.sky(bits, T)
    f0 = grow_sched(base)
    rows = {}
    for label, k, factor in [("one step of the other weather", None, None),
                             ("vapour 1 part in 10^6 higher for one step", None, 1 + 1e-6),
                             ("vapour 1 part in 10^9 higher for one step", None, 1 + 1e-9)]:
        s = base.copy()
        k = int(rng.integers(500, len(base) - 500))
        if factor is None:
            s[k, 0] = C.RHO1 if s[k, 0] == C.RHO0 else C.RHO0
        else:
            s[k, 0] *= factor
        g = grow_sched(s)
        rows[label] = dict(step=k, differ=diff(f0, g)[0])
    # noise: two seeds, same sky
    for sigma in (1e-5, 1e-3):
        a = grow_sched(base, sigma, 3)
        b = grow_sched(base, sigma, 4)
        rows[f"same sky, two noise seeds, sigma {sigma:g}"] = dict(differ=diff(a, b)[0])
    total = diff(f0, f0)[1]
    out["trials"].append(dict(bits="".join(map(str, bits)), ice_sites=total, rows=rows))
    print(trial, total, {k: v["differ"] for k, v in rows.items()}, flush=True)
json.dump(out, open("memory.json", "w"), indent=1)
