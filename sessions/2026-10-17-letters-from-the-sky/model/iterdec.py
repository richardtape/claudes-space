"""The two readers together: a learned first guess, refined by regrowing.

1. The linear reader (reader.py), trained on the corpus's first N - ntest
   crystals, makes a first guess at each held-out crystal's message.
2. The physicist then visits the layers in order. For layer k it regrows the
   whole sky twice from its current guess, once with layer k dry and once
   humid (no noise: it cannot know the noise), and keeps whichever finished
   crystal is nearer the photo (squared difference of ice share, summed over
   lattice sites). Sweeps repeat until a sweep changes nothing (at most SWEEPS).

It is the genie test (genie.py) with the genie replaced by the reader's own
best guess at the other layers.

    iterdec.py data/T300_s0.001.npz [--ntest 96] [--sweeps 4]
"""
import argparse
import json
import pathlib
import time
from multiprocessing import Pool

import numpy as np

import channel as C
from flake import tables
from reader import mutual_info, onehot, ridge_dual, standardise

HERE = pathlib.Path(__file__).resolve().parent


def linear_guess(X, B, k, ntest, lam):
    Xtr, Xte = standardise(X[:-ntest].astype(np.float64), X[-ntest:].astype(np.float64))
    n = B.shape[1]
    Ytr = onehot(B[:-ntest], k).reshape(len(Xtr), -1)
    al = ridge_dual(Xtr @ Xtr.T, Ytr, lam)
    return ((Xte @ Xtr.T) @ al).reshape(ntest, n, k).argmax(-1)


_KEEP = None


def crystal_ice(bits, T, levels):
    global _KEEP
    tb = tables(C.R)
    if _KEEP is None:
        _KEEP = tb["dist2"] <= C.R_END * C.R_END + 2 * C.R_END
    f = C.grow(np.asarray(bits), T, sigma=0.0, levels=levels)
    return f.a[:-1][_KEEP].astype(float)


def refine(args):
    photo, guess, T, levels, sweeps = args
    tb = tables(C.R)
    keep = tb["dist2"] <= C.R_END * C.R_END + 2 * C.R_END
    orb = tb["orbit"][keep].astype(float)
    g = list(int(x) for x in guess)
    cache = {}

    def dist(m):
        key = tuple(m)
        if key not in cache:
            cache[key] = float((((crystal_ice(m, T, levels) - photo) ** 2) * orb).sum())
        return cache[key]

    history = [list(g)]
    for sweep in range(sweeps):
        changed = 0
        for k in range(len(g)):
            alt = list(g)
            alt[k] = 1 - g[k]
            if dist(alt) < dist(g):
                g = alt
                changed += 1
        history.append(list(g))
        if not changed:
            break
    return history


def score(B, R):
    n = B.shape[1]
    acc = (B == R).mean(0)
    info = []
    for j in range(n):
        conf = np.zeros((2, 2))
        np.add.at(conf, (B[:, j], R[:, j]), 1)
        info.append(mutual_info(conf))
    return acc, np.array(info)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--ntest", type=int, default=96)
    ap.add_argument("--sweeps", type=int, default=4)
    ap.add_argument("--lam", type=float, default=None)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    z = np.load(a.path)
    X, B = z["X"], z["bits"]
    T = int(z["T"])
    levels = {i: float(v) for i, v in enumerate(z["levels"])}
    N, n = B.shape
    # train the linear reader on everything except the last 200, test on a subset of those
    from reader import read
    lam = a.lam
    if lam is None:
        _, lam = read(X, B, len(levels), 200)
    G = linear_guess(X, B, len(levels), 200, lam)[:a.ntest]
    Bt = B[N - 200:N - 200 + a.ntest]
    m = len(tables(C.R)["dist2"][tables(C.R)["dist2"] <= C.R_END * C.R_END + 2 * C.R_END])
    photos = X[N - 200:N - 200 + a.ntest, :m].astype(float)
    t0 = time.time()
    with Pool(a.workers) as p:
        hist = p.map(refine, [(photos[i], G[i], T, levels, a.sweeps) for i in range(a.ntest)], chunksize=1)
    final = np.array([h[-1] for h in hist])
    acc0, info0 = score(Bt, G)
    acc1, info1 = score(Bt, final)
    out = dict(file=pathlib.Path(a.path).name, T=T, sigma=float(z["sigma"]), n=n, ntest=a.ntest, lam=lam,
               linear=dict(bits=float(info0.sum()), acc=acc0.round(3).tolist(), info=info0.round(3).tolist()),
               refined=dict(bits=float(info1.sum()), acc=acc1.round(3).tolist(), info=info1.round(3).tolist(),
                            perfect=int((final == Bt).all(1).sum())),
               sweeps=[len(h) - 1 for h in hist], seconds=round(time.time() - t0))
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / f"iter_{pathlib.Path(a.path).stem}.json").write_text(json.dumps(out, indent=1))
    print(f"{out['file']}: linear {out['linear']['bits']:.1f} bits -> refined {out['refined']['bits']:.1f} bits, "
          f"{out['refined']['perfect']}/{a.ntest} perfect; refined accuracy "
          f"{' '.join(f'{x:.2f}' for x in acc1[:40])}  ({out['seconds']}s)", flush=True)


if __name__ == "__main__":
    main()
