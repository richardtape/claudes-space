"""Make a corpus of snow letters: random messages, grown with noise, photographed.

    gen.py T SIGMA N [--levels 0.42,0.65] [--seed0 S] [--full] [--workers 8]

By default crystals grow on the one-twelfth wedge, so noise is symmetric (one
draw per orbit) and the six arms stay identical. --full grows the whole lattice
with independent noise at every site, so the arms differ (about 12x slower).

Each message has n = round(140 / (V * T)) symbols, V being the mean tip speed in
a switching sky (calibrate.py), so the message ends near radius 150. A crystal
that reaches the edge of the domain before its sky ends is photographed as it
is, and the bits it never grew count against the reader. Writes
data/T{T}_s{SIGMA}[_L{levels}].npz with the photos (X: folded wedge; XP: the
same on a radius-normalised polar grid), the bits and the radius at which each
layer began.
"""
import argparse
import pathlib
import time
from multiprocessing import Pool

import numpy as np

import channel as C

V = 0.027
HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE / "data"


def nsym(T, levels):
    return max(1, int(round((C.R_END - C.R_NUC) / (V * T))))


def one(args):
    T, sigma, seed, levels, full = args
    rng = np.random.default_rng(seed)
    n = nsym(T, levels)
    bits = rng.integers(0, len(levels), n)
    f = C.grow(bits, T, sigma=sigma, seed=seed * 7919 + 1, levels=levels, full=full)
    starts = np.array([f.tip[min(k * T, len(f.tip)) - 1] if k else C.R_NUC for k in range(n)])
    starts[np.arange(n) * T >= len(f.tip)] = np.nan
    return C.photo(f), C.photo_polar(f), bits, starts, f.radius(), f.t


def name(T, sigma, levels, full=False):
    lv = "" if levels == {0: C.RHO0, 1: C.RHO1} else "_L" + "-".join(f"{levels[k]:g}" for k in sorted(levels))
    return f"T{T}_s{sigma:g}{lv}" + ("_full" if full else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("T", type=int)
    ap.add_argument("sigma", type=float)
    ap.add_argument("N", type=int)
    ap.add_argument("--levels", default=None)
    ap.add_argument("--seed0", type=int, default=0)
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--tag", default="", help="appended to the file name (for extra corpora)")
    a = ap.parse_args()
    levels = {0: C.RHO0, 1: C.RHO1}
    if a.levels:
        levels = {k: float(v) for k, v in enumerate(a.levels.split(","))}
    DATA.mkdir(exist_ok=True)
    t0 = time.time()
    with Pool(a.workers) as p:
        res = p.map(one, [(a.T, a.sigma, a.seed0 + s, levels, a.full) for s in range(a.N)], chunksize=4)
    X = np.stack([r[0] for r in res])
    XP = np.stack([r[1] for r in res])
    B = np.stack([r[2] for r in res])
    S = np.stack([r[3] for r in res])
    rad = np.array([r[4] for r in res])
    steps = np.array([r[5] for r in res])
    out = DATA / (name(a.T, a.sigma, levels, a.full) + a.tag + ".npz")
    np.savez_compressed(out, X=X, XP=XP, bits=B, starts=S, radius=rad, steps=steps, T=a.T, sigma=a.sigma, full=a.full,
                        levels=np.array([levels[k] for k in sorted(levels)]))
    print(f"{out.name}: {a.N} crystals, {B.shape[1]} symbols, final radius {rad.mean():.0f}±{rad.std():.0f}, "
          f"{time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
