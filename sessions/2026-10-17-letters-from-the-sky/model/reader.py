"""A reader that learns to read snow.

Given photos of crystals (the folded ice mask and ice mass) and the messages
that grew them, fit one ridge regression per symbol position, then read held-out
crystals. The reader never sees attachment times.

Information read per crystal is bounded below by the sum over positions of
I(symbol; reading), estimated from the held-out confusion matrix (for
independent symbols this sum is itself a lower bound on I(message; photo)).
Each term gets a small-sample correction (Miller–Madow) so that a reader
guessing at random scores about zero rather than a few spurious bits.

    reader.py data/T300_s0.001.npz [more.npz ...]
"""
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent


def standardise(Xtr, Xte):
    mu = Xtr.mean(0)
    sd = Xtr.std(0)
    keep = sd > 1e-6
    return (Xtr[:, keep] - mu[keep]) / sd[keep], (Xte[:, keep] - mu[keep]) / sd[keep]


def onehot(B, k):
    return (B[..., None] == np.arange(k)).astype(float)


def ridge_dual(Ktr, Y, lam):
    n = len(Ktr)
    return np.linalg.solve(Ktr + lam * np.eye(n), Y)


def mutual_info(conf):
    """I(X; Y) in bits from a confusion matrix of counts, Miller–Madow corrected."""
    n = conf.sum()
    if n == 0:
        return 0.0
    p = conf / n
    px, py = p.sum(1), p.sum(0)

    def H(q):
        q = q[q > 0]
        return -(q * np.log2(q)).sum()

    I = H(px) + H(py) - H(p.ravel())
    # Miller–Madow bias of each entropy is (m - 1) / (2 n ln 2), m = occupied cells
    m = lambda q: (q > 0).sum()  # noqa: E731
    bias = ((m(px) - 1) + (m(py) - 1) - (m(p.ravel()) - 1)) / (2 * n * np.log(2))
    return max(0.0, I - bias)


def read(X, B, k, ntest, lams=(1e1, 1e2, 1e3, 1e4, 1e5), seed=0):
    """Train on the first len-ntest crystals, choose lambda by 5-fold CV, test on the rest.
    Returns per-position confusion matrices on the test set and the chosen lambda."""
    N, n = B.shape
    Xtr, Xte = standardise(X[:-ntest].astype(np.float64), X[-ntest:].astype(np.float64))
    Btr, Bte = B[:-ntest], B[-ntest:]
    Ytr = onehot(Btr, k).reshape(len(Btr), -1)
    K = Xtr @ Xtr.T
    folds = np.arange(len(Xtr)) % 5
    best = None
    for lam in lams:
        acc = 0
        for f in range(5):
            tr, va = folds != f, folds == f
            al = ridge_dual(K[np.ix_(tr, tr)], Ytr[tr], lam)
            P = (K[np.ix_(va, tr)] @ al).reshape(va.sum(), n, k)
            acc += (P.argmax(-1) == Btr[va]).mean()
        if best is None or acc > best[0]:
            best = (acc, lam)
    lam = best[1]
    al = ridge_dual(K, Ytr, lam)
    P = ((Xte @ Xtr.T) @ al).reshape(ntest, n, k)
    R = P.argmax(-1)
    conf = np.zeros((n, k, k))
    for j in range(n):
        np.add.at(conf[j], (Bte[:, j], R[:, j]), 1)
    return conf, lam


def summarise(path, ntest=None, feat="X"):
    z = np.load(path)
    X, B = z[feat], z["bits"]
    k = len(z["levels"])
    N, n = B.shape
    ntest = ntest or max(50, N // 4)
    conf, lam = read(X, B, k, ntest)
    acc = np.array([np.trace(c) / c.sum() for c in conf])
    info = np.array([mutual_info(c) for c in conf])
    starts = np.nanmean(z["starts"], 0)
    res = dict(file=pathlib.Path(path).name, feat=feat, T=int(z["T"]), sigma=float(z["sigma"]), levels=z["levels"].tolist(),
               n=int(n), N=int(N), ntest=int(ntest), lam=lam, bits=float(info.sum()),
               acc=acc.round(3).tolist(), info=info.round(3).tolist(), starts=np.round(starts, 1).tolist(),
               radius=float(z["radius"].mean()))
    return res


if __name__ == "__main__":
    (HERE / "results").mkdir(exist_ok=True)
    feats = ("X",) if "--x-only" in sys.argv else ("X", "XP")
    for p in [a for a in sys.argv[1:] if not a.startswith("--")]:
        for feat in feats:
            r = summarise(p, feat=feat)
            (HERE / "results" / f"linear{'' if feat == 'X' else '_polar'}_{pathlib.Path(p).stem}.json").write_text(
                json.dumps(r, indent=1))
            print(f"{r['file']} [{feat}]: {r['n']} symbols, {r['N'] - r['ntest']} train / {r['ntest']} test, "
                  f"lambda {r['lam']:g}, read {r['bits']:.1f} bits;"
                  f" accuracy by position {' '.join(f'{a:.2f}' for a in r['acc'])}", flush=True)
