"""Learning curve: does the linear reader read more if it sees more examples?
Merges a corpus with its _more extension, holds out the last 400 crystals, and
trains on the first N for several N, choosing lambda on a slice of the training set.

    learning.py T300_s0.001     -> results/learning_T300_s0.001.json
"""
import json
import pathlib
import sys

import numpy as np

from reader import mutual_info, onehot, ridge_dual

HERE = pathlib.Path(__file__).resolve().parent


def fit_predict(Xtr, Ytr, Xte, lam):
    mu, sd = Xtr.mean(0), Xtr.std(0)
    k = sd > 1e-6
    A = (Xtr[:, k] - mu[k]) / sd[k]
    Bm = (Xte[:, k] - mu[k]) / sd[k]
    al = ridge_dual(A @ A.T, Ytr, lam)
    return Bm @ (A.T @ al)


def main():
    stem = sys.argv[1]
    zs = [np.load(HERE / "data" / f"{stem}.npz"), np.load(HERE / "data" / f"{stem}_more.npz")]
    X = np.concatenate([z["X"] for z in zs]).astype(np.float64)
    B = np.concatenate([z["bits"] for z in zs])
    N, n = B.shape
    te = np.arange(N - 400, N)
    out = dict(corpus=stem, n=n, ntest=400, points=[])
    for ntr in (150, 300, 600, 1200, 2400, N - 400):
        tr = np.arange(ntr)
        # lambda on a validation slice of the training set
        nv = max(50, ntr // 5)
        best = None
        for lam in (100, 300, 1000, 3000, 10000):
            P = fit_predict(X[tr[:-nv]], onehot(B[tr[:-nv]], 2).reshape(ntr - nv, -1), X[tr[-nv:]], lam)
            acc = (P.reshape(nv, n, 2).argmax(-1) == B[tr[-nv:]]).mean()
            if best is None or acc > best[0]:
                best = (acc, lam)
        P = fit_predict(X[tr], onehot(B[tr], 2).reshape(ntr, -1), X[te], best[1]).reshape(400, n, 2).argmax(-1)
        acc = (P == B[te]).mean(0)
        info = []
        for j in range(n):
            c = np.zeros((2, 2))
            np.add.at(c, (B[te, j], P[:, j]), 1)
            info.append(mutual_info(c))
        pt = dict(train=int(ntr), lam=best[1], bits=float(np.sum(info)), acc=acc.round(3).tolist())
        out["points"].append(pt)
        print(f"train {ntr:5d}  lambda {best[1]:6g}  {pt['bits']:.2f} bits  acc {' '.join('%.2f' % a for a in acc)}", flush=True)
    (HERE / "results" / f"learning_{stem}.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
