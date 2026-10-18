"""The decision-feedback reader: reads a crystal from the centre out, using its
own earlier decisions and the physics to know where each layer begins.

For layer k the reader has already decided layers 0..k-1. It grows that past
exactly (no noise), which tells it how far the tip had got when layer k began
(r_k) and what one more layer of dry or of humid air would have added (E0, E1).
A single linear classifier, shared by all layers, then compares a window of the
photo around r_k with E0 and E1 and calls the layer. It is trained on corpus
crystals with their true pasts, and tested by reading held-out crystals from
scratch, so a wrong call early on can mislead the calls after it.

Pictures are polar (radius in whole cells x angle across the folded wedge),
from cnn_reader.to_images.

    dfe.py data/T300_s0.001.npz [--train 600] [--ntest 200]
"""
import argparse
import json
import pathlib
import time
from multiprocessing import Pool

import numpy as np

import channel as C
from cnn_reader import to_images
from flake import schedule, tables
from reader import mutual_info

HERE = pathlib.Path(__file__).resolve().parent
LO, HI = 24, 40  # window: r_k - LO .. r_k + HI (cells)
_KEEP = None


def photo_vec(f):
    global _KEEP
    if _KEEP is None:
        tb = tables(C.R)
        _KEEP = tb["dist2"] <= C.R_END * C.R_END + 2 * C.R_END
    return np.concatenate([f.a[:-1][_KEEP].astype(np.float32), (f.c * f.a)[:-1][_KEEP].astype(np.float32)])


def window(img, r):
    """rows r-LO .. r+HI of a polar image (2, H, W), zero-padded, angle bins pooled in pairs."""
    _, H, W = img.shape
    out = np.zeros((2, LO + HI, W), np.float32)
    lo, hi = r - LO, r + HI
    a, b = max(lo, 0), min(hi, H)
    if b > a:
        out[:, a - lo:b - lo] = img[:, a:b]
    return 0.5 * (out[:, :, 0::2] + out[:, :, 1::2])


def features(photo_img, f_past, T, levels):
    """Features for calling the next layer, given the crystal grown so far."""
    r = int(round(f_past.radius()))
    ext = []
    for s in sorted(levels):
        g = f_past.copy()
        g.grow(schedule(C.weather(levels[s]), T), stop_r=C.R - 4)
        ext.append(g)
    imgs = to_images(np.stack([photo_vec(g) for g in ext]))
    P = window(photo_img, r)
    parts = [P]
    for im in imgs:
        E = window(im, r)
        parts.append(P - E)
    return np.concatenate([p.ravel() for p in parts]), ext


def train_rows(args):
    """Features for every layer of one training crystal, along its true past."""
    photo, bits, T, levels = args
    img = to_images(photo[None])[0]
    f = C.nucleus()
    rows = []
    for k, s in enumerate(bits):
        x, ext = features(img, f, T, levels)
        rows.append(x)
        f = ext[s]
    return np.stack(rows)


def read_one(args):
    photo, n, T, levels, w, mu, sd = args
    img = to_images(photo[None])[0]
    f = C.nucleus()
    out = []
    for k in range(n):
        x, ext = features(img, f, T, levels)
        z = ((x - mu) / sd) @ w
        s = int(np.argmax(z))
        out.append(s)
        f = ext[s]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--train", type=int, default=600)
    ap.add_argument("--ntest", type=int, default=200)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--lams", default="1e1,1e2,1e3,1e4")
    a = ap.parse_args()
    z = np.load(a.path)
    X, B = z["X"], z["bits"]
    T = int(z["T"])
    levels = {i: float(v) for i, v in enumerate(z["levels"])}
    k = len(levels)
    N, n = B.shape
    tr = np.arange(min(a.train, N - a.ntest))
    te = np.arange(N - a.ntest, N)
    t0 = time.time()
    with Pool(a.workers) as p:
        rows = p.map(train_rows, [(X[i], B[i], T, levels) for i in tr], chunksize=2)
    F = np.concatenate(rows).astype(np.float64)
    Y = np.eye(k)[B[tr].ravel()]
    grp = np.repeat(np.arange(len(tr)), n)
    mu = F.mean(0)
    sd = F.std(0) + 1e-6
    Fs = (F - mu) / sd
    t1 = time.time()
    # choose lambda by 5-fold CV over crystals (not rows), primal ridge
    G = Fs.T @ Fs
    best = None
    for lam in [float(x) for x in a.lams.split(",")]:
        acc = 0.0
        for fold in range(5):
            va = (grp % 5) == fold
            Gt = G - Fs[va].T @ Fs[va]
            w = np.linalg.solve(Gt + lam * np.eye(len(G)), Fs[~va].T @ Y[~va])
            acc += float(((Fs[va] @ w).argmax(1) == Y[va].argmax(1)).mean())
        if best is None or acc > best[0]:
            best = (acc / 5, lam)
    lam = best[1]
    w = np.linalg.solve(G + lam * np.eye(len(G)), Fs.T @ Y)
    t2 = time.time()
    with Pool(a.workers) as p:
        R = np.array(p.map(read_one, [(X[i], n, T, levels, w, mu, sd) for i in te], chunksize=2))
    Bt = B[te]
    acc = (R == Bt).mean(0)
    info = []
    for j in range(n):
        conf = np.zeros((k, k))
        np.add.at(conf, (Bt[:, j], R[:, j]), 1)
        info.append(mutual_info(conf))
    info = np.array(info)
    out = dict(file=pathlib.Path(a.path).name, reader="dfe", T=T, sigma=float(z["sigma"]), n=n,
               train=len(tr), ntest=len(te), lam=lam, cv_acc=round(best[0], 3), bits=float(info.sum()),
               acc=acc.round(3).tolist(), info=info.round(3).tolist(), perfect=int((R == Bt).all(1).sum()),
               seconds=dict(features=round(t1 - t0), fit=round(t2 - t1), read=round(time.time() - t2)))
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / f"dfe_{pathlib.Path(a.path).stem}.json").write_text(json.dumps(out, indent=1))
    print(f"{out['file']} [dfe]: {n} symbols, {len(tr)} train / {len(te)} test, lambda {lam:g} (cv acc {best[0]:.3f}), "
          f"read {out['bits']:.1f} bits, {out['perfect']}/{len(te)} perfect; accuracy "
          f"{' '.join(f'{x:.2f}' for x in acc[:40])}  {out['seconds']}", flush=True)


if __name__ == "__main__":
    main()
