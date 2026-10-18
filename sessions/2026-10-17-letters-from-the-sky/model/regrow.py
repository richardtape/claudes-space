"""The physicist's reader: read a crystal by regrowing it.

It knows the model, the base weather, the two humidities and the layer length,
but not the message, and sees only the photograph (which sites are ice). It
reads layer by layer, keeping a beam of the best partial skies. Each candidate
is extended by both symbols and grown one layer, without noise; a candidate is
penalised for every lattice site where its ice lies outside the photographed ice
(in this model ice never melts away, so the true sky's crystal is always
contained in the final one, apart from noise), and for how far its crystal,
completed under an average sky, differs from the photo near the radius it
has reached.

    regrow.py T SIGMA N [--beam 6] [--full]
"""
import argparse
import json
import pathlib
import time
from multiprocessing import Pool

import numpy as np

import channel as C
from flake import schedule, tables

HERE = pathlib.Path(__file__).resolve().parent


def photo_ice(f):
    """Per wedge site, the share of its orbit that is ice in the photographed crystal."""
    if hasattr(f, "tb"):
        return f.a[:-1].astype(float)
    # full lattice: fold over the 12 images
    tb = tables(C.R)
    L, h = f.L, f.h
    z, x = np.mgrid[0:L, 0:L]
    x, z = (x - h).ravel(), (z - h).ravel()
    inside = x * x + x * z + z * z <= C.R * C.R
    from flake import canon
    cv = canon(x[inside], z[inside])
    idx = np.searchsorted(tb["key"], cv[:, 0] * 100003 + cv[:, 1])
    s = np.bincount(idx, weights=f.a[inside].astype(float), minlength=tb["n"])
    return s / tb["orbit"]


def read(photo, n, T, levels=None, beam=6, margin=12):
    """Return the best message (list of symbols) for a photo (per-site ice share).

    Each candidate prefix is scored on two things: ice it grew outside the photo
    (impossible for the true sky), and how far its crystal, completed under an
    average sky for the remaining layers, differs from the photo inside the radius
    its last layer reached plus a margin. The completion is what catches a guess
    that grew too little: missing ice only shows once the crystal has finished."""
    levels = levels or {0: C.RHO0, 1: C.RHO1}
    tb = tables(C.R)
    orb = tb["orbit"].astype(float)
    r_site = np.sqrt(tb["dist2"])
    outside = (1 - photo) * orb  # weight of putting ice at each site
    mean_rho = float(np.mean(list(levels.values())))
    neutral = C.weather(mean_rho)
    cands = [(0.0, [], C.nucleus())]
    for k in range(n):
        nxt = []
        for score, msg, f in cands:
            for s in levels:
                g = f.copy()
                g.grow(schedule(C.weather(levels[s]), T), stop_r=C.R - 4)
                ice = g.a[:-1] > 0
                viol = float(outside[ice].sum())
                h = g.copy()
                h.grow(schedule(neutral, T * (n - k - 1)), stop_r=C.R - 4)
                near = r_site <= g.radius() + margin
                hice = (h.a[:-1] > 0).astype(float)
                mism = float((np.abs(hice - photo) * orb)[near].sum())
                nxt.append((viol + mism, msg + [s], g))
        nxt.sort(key=lambda x: x[0])
        cands = nxt[:beam]
    return cands[0][1]


def one(args):
    T, sigma, seed, beam, full = args
    rng = np.random.default_rng(10 ** 6 + seed)  # different messages from the training corpora
    n = max(1, int(round((C.R_END - C.R_NUC) / (0.027 * T))))
    bits = rng.integers(0, 2, n)
    f = C.grow(bits, T, sigma=sigma, seed=seed * 7919 + 1, full=full)
    guess = read(photo_ice(f), n, T, beam=beam)
    return bits.tolist(), guess


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("T", type=int)
    ap.add_argument("sigma", type=float)
    ap.add_argument("N", type=int)
    ap.add_argument("--beam", type=int, default=6)
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    t0 = time.time()
    with Pool(a.workers) as p:
        res = p.map(one, [(a.T, a.sigma, s, a.beam, a.full) for s in range(a.N)], chunksize=1)
    B = np.array([r[0] for r in res])
    G = np.array([r[1] for r in res])
    acc = (B == G).mean(0)
    from reader import mutual_info
    info = []
    for j in range(B.shape[1]):
        conf = np.zeros((2, 2))
        np.add.at(conf, (B[:, j], G[:, j]), 1)
        info.append(mutual_info(conf))
    perfect = int((B == G).all(1).sum())
    out = dict(T=a.T, sigma=a.sigma, N=a.N, beam=a.beam, full=a.full, n=int(B.shape[1]),
               acc=acc.round(3).tolist(), info=np.round(info, 3).tolist(), bits=float(np.sum(info)),
               perfect=perfect, seconds=round(time.time() - t0))
    (HERE / "results").mkdir(exist_ok=True)
    fn = HERE / "results" / f"regrow_T{a.T}_s{a.sigma:g}_b{a.beam}{'_full' if a.full else ''}.json"
    fn.write_text(json.dumps(out, indent=1))
    print(f"T={a.T} sigma={a.sigma:g} beam={a.beam}{' full' if a.full else ''}: {out['n']} symbols, "
          f"{perfect}/{a.N} read perfectly, {out['bits']:.1f} bits; accuracy "
          f"{' '.join(f'{x:.2f}' for x in acc)}  ({out['seconds']}s)", flush=True)


if __name__ == "__main__":
    main()
