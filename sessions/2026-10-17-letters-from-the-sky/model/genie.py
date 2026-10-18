"""How much of each layer survives the noise? A reader with a genie.

The genie tells the reader every layer of the sky but one. The reader must decide
the remaining one: was layer k dry or humid? For a random message and position k
we grow S noisy crystals under each answer; half of them make a mean template
for that answer (the average photo), and the other half are classified by
whichever template is nearer (squared difference of folded ice share, weighted
by orbit size). The accuracy p_k gives I(m_k; photo | rest of message), and
for independent layers the sum over k of these is an upper bound on what any
reader can learn about the whole message from one photo (up to estimation).

    genie.py T SIGMA PAIRS S [--full]
"""
import argparse
import json
import pathlib
import time
from multiprocessing import Pool

import numpy as np

import channel as C
from flake import tables
from reader import mutual_info
from regrow import photo_ice

HERE = pathlib.Path(__file__).resolve().parent


def one(args):
    T, sigma, j, k, n, S, full = args
    rng = np.random.default_rng(2 * 10 ** 6 + j)
    bits = rng.integers(0, 2, n)
    orb = tables(C.R)["orbit"].astype(float)
    photos = {}
    for s in (0, 1):
        m = bits.copy()
        m[k] = s
        photos[s] = [photo_ice(C.grow(m, T, sigma=sigma, seed=(j * 1000 + k) * 97 + 2 * i + s + 1, full=full))
                     for i in range(S)]
    half = S // 2
    tmpl = {s: np.mean(photos[s][:half], 0) for s in (0, 1)}
    clean = {s: photos[s][0] for s in (0, 1)}
    right = 0
    tests = 0
    for s in (0, 1):
        for p in photos[s][half:]:
            d = {t: float((((p - tmpl[t]) ** 2) * orb).sum()) for t in (0, 1)}
            right += (d[s] < d[1 - s]) + 0.5 * (d[s] == d[1 - s])
            tests += 1
    # how many lattice sites differ between the two answers, and between two seeds of one answer
    sig = float((np.abs(photos[0][0] - photos[1][0]) * orb).sum())
    noise = float((np.abs(photos[0][0] - photos[0][1]) * orb).sum()) if S > 1 else 0.0
    return k, right, tests, sig, noise


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("T", type=int)
    ap.add_argument("sigma", type=float)
    ap.add_argument("pairs", type=int)
    ap.add_argument("S", type=int)
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    n = max(1, int(round((C.R_END - C.R_NUC) / (0.027 * a.T))))
    t0 = time.time()
    jobs = [(a.T, a.sigma, i, int(i * n // a.pairs) % n, n, a.S, a.full) for i in range(a.pairs)]
    with Pool(a.workers) as p:
        res = p.map(one, jobs, chunksize=1)
    right = np.zeros(n)
    tests = np.zeros(n)
    sig = [[] for _ in range(n)]
    noi = [[] for _ in range(n)]
    for k, r, t, s, nz in res:
        right[k] += r
        tests[k] += t
        sig[k].append(s)
        noi[k].append(nz)
    acc = np.where(tests > 0, right / np.maximum(tests, 1), np.nan)
    info = []
    for k in range(n):
        if tests[k] == 0:
            info.append(np.nan)
            continue
        r = right[k]
        w = tests[k] - r
        conf = np.array([[r / 2, w / 2], [w / 2, r / 2]])  # symmetric by construction
        info.append(mutual_info(np.round(conf)))
    info = np.array(info)
    # positions with no pairs (when pairs < n) are filled by interpolation for the total
    ks = np.arange(n)
    good = ~np.isnan(info)
    info_full = np.interp(ks, ks[good], info[good])
    out = dict(T=a.T, sigma=a.sigma, pairs=a.pairs, S=a.S, full=a.full, n=n,
               acc=[None if np.isnan(x) else round(float(x), 3) for x in acc],
               info=[None if np.isnan(x) else round(float(x), 3) for x in info],
               bits=float(info_full.sum()),
               signal=[float(np.mean(s)) if s else None for s in sig],
               noise=[float(np.mean(s)) if s else None for s in noi],
               seconds=round(time.time() - t0))
    (HERE / "results").mkdir(exist_ok=True)
    fn = HERE / "results" / f"genie_T{a.T}_s{a.sigma:g}{'_full' if a.full else ''}.json"
    fn.write_text(json.dumps(out, indent=1))
    print(f"genie T={a.T} sigma={a.sigma:g}{' full' if a.full else ''}: {n} symbols, upper estimate {out['bits']:.1f} bits; "
          f"accuracy {' '.join('--' if x is None else f'{x:.2f}' for x in out['acc'])}  ({out['seconds']}s)", flush=True)


if __name__ == "__main__":
    main()
