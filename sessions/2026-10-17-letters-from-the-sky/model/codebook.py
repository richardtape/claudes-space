"""The codebook reader: grow every possible sky, then read a photo by finding the
crystal it looks most like.

With n layers there are 2^n skies. They are grown as a tree (skies that share
their first k layers share those k layers of growth), without noise, and each
finished crystal's ice is stored. A photo is read as the sky whose crystal is
nearest: squared difference of ice share, summed over lattice sites (each
wedge site weighted by its orbit). Templates are averages of S noisy growths of
each sky at the corpus's own noise level (noise-free templates read noisy
photos badly: still air is a special case). It needs no training, only the
physics and the noise level.

    codebook.py T [--sigma S --S 8] [--read data/T450_s1e-05.npz ...]

builds data/codebook_T{T}_s{sigma}_x{S}.npz if missing (templates averaged over
S noisy growths), then reads the last 400 crystals of each corpus given.
"""
import argparse
import json
import pathlib
import time
from multiprocessing import Pool

import numpy as np

import channel as C
from flake import schedule, tables
from reader import mutual_info

HERE = pathlib.Path(__file__).resolve().parent


def nlayers(T):
    return max(1, int(round((C.R_END - C.R_NUC) / (0.027 * T))))


def keep_mask():
    tb = tables(C.R)
    return tb["dist2"] <= C.R_END * C.R_END + 2 * C.R_END


def subtree(args):
    """All skies starting with the given prefix: their final ice share, averaged over
    S noisy growths (seeds differ per pass; within a pass, skies that share a prefix
    share its noise, which is still a fair sample of each sky)."""
    prefix, T, n, sigma, S, seed0 = args
    acc = {}
    for rep in range(S):
        part = _subtree(prefix, T, n, sigma, seed0 + 7919 * rep + 1)
        for k, v in part.items():
            acc[k] = acc.get(k, 0) + v.astype(np.float32) / S
    return {k: v.astype(np.float16) for k, v in acc.items()}


def _subtree(prefix, T, n, sigma, seed):
    """One pass: final ice of every sky with this prefix."""
    keep = keep_mask()
    W = [C.weather(C.RHO0), C.weather(C.RHO1)]
    stop = C.R - 4

    def layer(g, s):
        # once a crystal reaches the edge it stops for good, as in one long grow() call
        if not len(g.tip) or g.tip[-1] < stop:
            g.grow(schedule(W[s], T), stop_r=stop)

    f = C.nucleus()
    f.sigma = sigma
    f.rng.value = (seed * 2654435761 + int("".join(map(str, prefix)) or "0", 2)) & 0xFFFFFFFF or 1
    for s in prefix:
        layer(f, s)
    out = {}

    def rec(g, msg):
        if len(msg) == n:
            out[int("".join(map(str, msg)), 2)] = g.a[:-1][keep]
            return
        for s in (0, 1):
            h = g.copy() if s == 0 else g
            layer(h, s)
            rec(h, msg + [s])

    rec(f, list(prefix))
    return out


def book_name(T, sigma, S):
    return HERE / "data" / f"codebook_T{T}_s{sigma:g}_x{S}.npz"


def build(T, sigma, S, workers):
    n = nlayers(T)
    d = min(5, n)
    prefixes = [[int(b) for b in format(i, f"0{d}b")] for i in range(2 ** d)]
    t0 = time.time()
    with Pool(workers) as p:
        parts = p.map(subtree, [(pr, T, n, sigma, S, 31) for pr in prefixes], chunksize=1)
    book = {}
    for part in parts:
        book.update(part)
    ice = np.stack([book[k] for k in range(2 ** n)])
    np.savez_compressed(book_name(T, sigma, S), ice=ice, n=n, T=T, sigma=sigma, S=S, m=int(keep_mask().sum()))
    print(f"codebook T={T} sigma={sigma:g} x{S}: {2 ** n} skies of {n} layers grown in {time.time() - t0:.0f}s", flush=True)


def read(T, sigma, S, corpus, ntest=400):
    cb = np.load(book_name(T, sigma, S))
    n, m = int(cb["n"]), int(cb["m"])
    ice = cb["ice"].astype(np.float32)
    orb = tables(C.R)["orbit"][keep_mask()].astype(np.float32)
    z = np.load(corpus)
    X, B = z["X"], z["bits"]
    X, B = X[-ntest:], B[-ntest:]
    photo = X[:, :m].astype(np.float32)
    # weighted squared distance via |p|^2 + |t|^2 - 2 p.t
    pt = (photo * orb) @ ice.T
    tt = (ice * ice * orb).sum(1)
    pp = (photo * photo * orb).sum(1)
    D = pp[:, None] + tt[None, :] - 2 * pt
    best = D.argmin(1)
    R = ((best[:, None] >> np.arange(n - 1, -1, -1)) & 1)
    acc = (R == B).mean(0)
    info = []
    for j in range(n):
        c = np.zeros((2, 2))
        np.add.at(c, (B[:, j], R[:, j]), 1)
        info.append(mutual_info(c))
    # how much nearer the true sky's crystal is than the runner-up, for the record
    true_idx = (B * (1 << np.arange(n - 1, -1, -1))).sum(1)
    exact = float((best == true_idx).mean())
    res = dict(corpus=pathlib.Path(corpus).name, reader="codebook", T=T, sigma=float(z["sigma"]), n=n, ntest=ntest,
               book_sigma=sigma, book_S=S,
               bits=float(np.sum(info)), acc=acc.round(3).tolist(), info=np.round(info, 3).tolist(),
               whole_sky_right=round(exact, 3))
    (HERE / "results" / f"codebook_{pathlib.Path(corpus).stem}_book{sigma:g}x{S}.json").write_text(json.dumps(res, indent=1))
    print(f"{res['corpus']} [codebook sigma {sigma:g} x{S}]: {n} layers, read {res['bits']:.1f} bits, whole sky right {exact:.1%}; "
          f"accuracy {' '.join(f'{a:.2f}' for a in acc)}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("T", type=int)
    ap.add_argument("--sigma", type=float, default=0.0, help="noise of the templates")
    ap.add_argument("--S", type=int, default=1, help="noisy growths averaged per template")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--read", nargs="*")
    a = ap.parse_args()
    if not book_name(a.T, a.sigma, a.S).exists():
        build(a.T, a.sigma, a.S, a.workers)
    for c in a.read or []:
        read(a.T, a.sigma, a.S, c)


if __name__ == "__main__":
    main()
