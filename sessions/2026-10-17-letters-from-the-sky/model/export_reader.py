"""Train the reader that ships in the page, and pack it.

Linear ridge readout of the folded photograph (ice share and ice mass, sites
within radius 120 cells), trained on every crystal of the corpus (and its _more
extension) except the last 400, which are held out to score it. Weights are
quantised to int8 per output; the held-out score is computed with the quantised
weights, as the page uses them.

    export_reader.py T450_s1e-05   -> page/reader.json, results/page_reader.json
"""
import base64
import json
import pathlib
import sys

import numpy as np

import channel as C
from flake import tables
from reader import mutual_info, onehot, ridge_dual

HERE = pathlib.Path(__file__).resolve().parent
RMAX = 120


def main():
    stem = sys.argv[1]
    files = [HERE / "data" / f"{stem}.npz", HERE / "data" / f"{stem}_more.npz"]
    zs = [np.load(f) for f in files if f.exists()]
    X = np.concatenate([z["X"] for z in zs]).astype(np.float64)
    B = np.concatenate([z["bits"] for z in zs])
    z0 = zs[0]
    N, n = B.shape
    tb = tables(C.R)
    keep = tb["dist2"] <= C.R_END * C.R_END + 2 * C.R_END
    sites = np.nonzero(keep)[0]
    m = len(sites)
    r = np.sqrt(tb["dist2"][sites])
    cols = np.concatenate([np.nonzero(r <= RMAX)[0], m + np.nonzero(r <= RMAX)[0]])
    Xs = X[:, cols]
    ntest = 400
    tr, te = slice(0, N - ntest), slice(N - ntest, N)
    mu, sd = Xs[tr].mean(0), Xs[tr].std(0)
    ok = sd > 1e-6
    cols, mu, sd = cols[ok], mu[ok], sd[ok]
    A = (Xs[tr][:, ok] - mu) / sd
    Bt = (Xs[te][:, ok] - mu) / sd
    Y = onehot(B[tr], 2).reshape(N - ntest, -1)
    # lambda on a validation slice
    nv = (N - ntest) // 5
    best = None
    for lam in (100, 300, 1000, 3000):
        al = ridge_dual(A[:-nv] @ A[:-nv].T, Y[:-nv], lam)
        P = (A[-nv:] @ (A[:-nv].T @ al)).reshape(nv, n, 2).argmax(-1)
        acc = (P == B[tr][-nv:]).mean()
        if best is None or acc > best[0]:
            best = (acc, lam)
    lam = best[1]
    al = ridge_dual(A @ A.T, Y, lam)
    W = A.T @ al  # (features, 2n)
    scale = np.abs(W).max(0) / 127
    Wq = np.round(W / scale).astype(np.int8)
    P = (Bt @ (Wq.astype(np.float64) * scale)).reshape(ntest, n, 2).argmax(-1)
    acc = (P == B[te]).mean(0)
    info = []
    for j in range(n):
        c = np.zeros((2, 2))
        np.add.at(c, (B[te][:, j], P[:, j]), 1)
        info.append(mutual_info(c))
    letter_ok = float((P[:, :5] == B[te][:, :5]).all(1).mean())
    res = dict(corpus=stem, train=N - ntest, ntest=ntest, lam=lam, features=int(len(cols)), bits=float(np.sum(info)),
               acc=acc.round(3).tolist(), letter_accuracy=round(letter_ok, 3))
    print(json.dumps(res))
    idx = np.where(cols < m, sites[cols % m], sites[cols % m]).astype(np.uint16)
    ch = (cols >= m).astype(np.uint8)
    b64 = lambda a: base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()  # noqa: E731
    pack = dict(T=int(z0["T"]), sigma=float(z0["sigma"]), n=int(n), levels=z0["levels"].tolist(), base=C.BASE,
                R=C.R, R_NUC=C.R_NUC, R_END=C.R_END,
                reader=dict(idx=b64(idx), ch=b64(ch), mu=b64(mu.astype(np.float32)), sd=b64(sd.astype(np.float32)),
                            W=b64(Wq), scale=scale.astype(float).round(10).tolist()),
                score=res)
    (HERE.parent / "page" / "reader.json").write_text(json.dumps(pack))
    (HERE / "results" / "page_reader.json").write_text(json.dumps(res, indent=1))
    # a few test crystals for the JS test: their seeds and messages, and the Python reading
    z = zs[-1]
    print("packed", (HERE.parent / "page" / "reader.json").stat().st_size, "bytes")


if __name__ == "__main__":
    main()
