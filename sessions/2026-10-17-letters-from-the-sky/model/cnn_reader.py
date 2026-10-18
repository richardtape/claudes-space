"""A convolutional reader: learns to read snow from examples, like reader.py, but
with a small convolutional network that can follow features which shift from
crystal to crystal.

The folded photo (one twelfth of the crystal) is unrolled into polar pixels:
radius in whole cells along one axis (not stretched, so a ring that drifts
outward from crystal to crystal is a plain shift, which convolutions handle),
angle across the 30-degree wedge along the other. (LAYOUT = "skew" lays it out
on the lattice's own skewed grid instead: wedge site (c0, c1, c2) goes to pixel
(c0, -c2).) Two channels: ice share and ice mass. Output: one logit per
(position, symbol).

Training uses the first N - ntest crystals (a tenth of them held out to stop
early); scores are on the last ntest, which it never sees.

    cnn_reader.py data/T300_s0.001.npz [...]   -> results/cnn_<name>.json
"""
import json
import pathlib
import sys
import time

import numpy as np
import torch
import torch.nn as nn

import channel as C
from flake import tables
from reader import mutual_info

HERE = pathlib.Path(__file__).resolve().parent
DEV = torch.device("mps" if torch.backends.mps.is_available() else "cpu")


def layout():
    """Pixel (row, col) of every wedge site inside the photo radius, in photo order."""
    tb = tables(C.R)
    keep = tb["dist2"] <= C.R_END * C.R_END + 2 * C.R_END
    rep = tb["rep"][keep]  # axial (x, z) of canonical cube coords (c0, c1, c2): x = c0, z = c2
    rows, cols = rep[:, 0], -rep[:, 1]
    H = int(rows.max()) + 1
    W = int(cols.max()) + 1
    return rows, cols, H, W


def polar_layout(nr=152, nth=24):
    """Pixel (radius bin, angle bin) of every wedge site: radius in whole cells (not
    stretched), angle across the 30-degree wedge."""
    tb = tables(C.R)
    keep = tb["dist2"] <= C.R_END * C.R_END + 2 * C.R_END
    x, z = tb["rep"][keep, 0], tb["rep"][keep, 1]
    X = x + 0.5 * z
    Y = np.sqrt(3) / 2 * z
    r = np.hypot(X, Y)
    ang = np.arctan2(np.abs(Y), np.abs(X))
    ang = np.minimum(ang, np.pi / 3 - ang)
    rows = np.clip(np.round(r).astype(int), 0, nr - 1)
    cols = np.clip((ang / (np.pi / 6) * nth).astype(int), 0, nth - 1)
    return rows, cols, nr, nth


LAYOUT = "polar"


def to_images(X):
    rows, cols, H, W = polar_layout() if LAYOUT == "polar" else layout()
    if LAYOUT == "polar":
        m = len(rows)
        a, c = X[:, :m], X[:, m:2 * m]
        cnt = np.zeros((H, W))
        np.add.at(cnt, (rows, cols), 1)
        img = np.zeros((len(X), 2, H, W), np.float32)
        for ch, v in ((0, a), (1, (c - 1.0) * a)):
            acc = np.zeros((len(X), H * W), np.float32)
            np.add.at(acc.T, rows * W + cols, v.T.astype(np.float32))
            img[:, ch] = (acc / np.maximum(cnt.ravel(), 1)).reshape(-1, H, W)
        return img
    rows, cols, H, W = layout()
    m = len(rows)
    a, c = X[:, :m], X[:, m:2 * m]
    img = np.zeros((len(X), 2, H, W), np.float32)
    img[:, 0, rows, cols] = a
    img[:, 1, rows, cols] = (c - 1.0) * a
    return img


class Net(nn.Module):
    def __init__(self, n, k, H, W):
        super().__init__()

        def block(i, o, pool):
            return nn.Sequential(nn.Conv2d(i, o, 3, padding=1), nn.BatchNorm2d(o), nn.ReLU(),
                                 nn.Conv2d(o, o, 3, padding=1), nn.BatchNorm2d(o), nn.ReLU(), nn.MaxPool2d(pool))
        if LAYOUT == "polar":  # H = radius (long), W = angle (short): pool radius gently
            self.f = nn.Sequential(block(2, 24, (2, 2)), block(24, 48, (2, 2)), block(48, 64, (2, 2)),
                                   block(64, 96, (2, 1)))
        else:
            self.f = nn.Sequential(block(2, 24, 2), block(24, 48, 2), block(48, 64, 2), block(64, 96, 2))
        with torch.no_grad():
            s = self.f(torch.zeros(1, 2, H, W)).numel()
        self.head = nn.Sequential(nn.Flatten(), nn.Dropout(0.3), nn.Linear(s, 256), nn.ReLU(), nn.Dropout(0.3),
                                  nn.Linear(256, n * k))
        self.n, self.k = n, k

    def forward(self, x):
        return self.head(self.f(x)).view(-1, self.n, self.k)


def train_and_read(X, B, k, ntest, epochs=60, seed=0, log=False):
    torch.manual_seed(seed)
    np.random.seed(seed)
    img = to_images(X)
    N, n = B.shape
    ntr = N - ntest
    nval = max(20, ntr // 10)
    idx = np.arange(ntr)
    tr, va = idx[:-nval], idx[-nval:]
    _, _, H, W = img.shape
    net = Net(n, k, H, W).to(DEV)
    opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=1e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs)
    Xt = torch.tensor(img).to(DEV)
    Bt = torch.tensor(B, dtype=torch.long).to(DEV)
    lossf = nn.CrossEntropyLoss()
    best = (1e9, None)
    for ep in range(epochs):
        net.train()
        perm = np.random.permutation(tr)
        for s in range(0, len(perm), 32):
            j = torch.tensor(perm[s:s + 32]).to(DEV)
            out = net(Xt[j])
            loss = lossf(out.reshape(-1, k), Bt[j].reshape(-1))
            opt.zero_grad()
            loss.backward()
            opt.step()
        sched.step()
        net.eval()
        with torch.no_grad():
            jv = torch.tensor(va).to(DEV)
            out = net(Xt[jv])
            vl = float(lossf(out.reshape(-1, k), Bt[jv].reshape(-1)))
            vacc = float((out.argmax(-1) == Bt[jv]).float().mean())
        if vl < best[0]:
            best = (vl, {kk: v.detach().clone() for kk, v in net.state_dict().items()}, ep, vacc)
        if log and ep % 10 == 0:
            print(f"  epoch {ep}: val loss {vl:.3f} acc {vacc:.3f}", flush=True)
    net.load_state_dict(best[1])
    net.eval()
    with torch.no_grad():
        jt = torch.arange(ntr, N).to(DEV)
        R = net(Xt[jt]).argmax(-1).cpu().numpy()
    Bte = B[ntr:]
    conf = np.zeros((n, k, k))
    for j in range(n):
        np.add.at(conf[j], (Bte[:, j], R[:, j]), 1)
    return conf, best[2], net


def summarise(path, ntest=200, epochs=60):
    z = np.load(path)
    X, B = z["X"], z["bits"]
    k = len(z["levels"])
    t0 = time.time()
    conf, ep, net = train_and_read(X, B, k, ntest, epochs)
    acc = np.array([np.trace(c) / c.sum() for c in conf])
    info = np.array([mutual_info(c) for c in conf])
    res = dict(file=pathlib.Path(path).name, reader="cnn", T=int(z["T"]), sigma=float(z["sigma"]),
               full=bool(z["full"]) if "full" in z.files else pathlib.Path(path).stem.endswith("_full"),
               levels=z["levels"].tolist(), n=int(B.shape[1]), N=int(len(B)), ntest=ntest, best_epoch=ep,
               bits=float(info.sum()), acc=acc.round(3).tolist(), info=info.round(3).tolist(),
               seconds=round(time.time() - t0))
    return res, net


if __name__ == "__main__":
    (HERE / "results").mkdir(exist_ok=True)
    for p in sys.argv[1:]:
        r, _ = summarise(p)
        (HERE / "results" / f"cnn_{pathlib.Path(p).stem}.json").write_text(json.dumps(r, indent=1))
        print(f"{r['file']} [cnn]: {r['n']} symbols, {r['N'] - r['ntest']} train / {r['ntest']} test, best epoch "
              f"{r['best_epoch']}, read {r['bits']:.1f} bits; accuracy {' '.join(f'{a:.2f}' for a in r['acc'][:40])}"
              f"  ({r['seconds']}s)", flush=True)
