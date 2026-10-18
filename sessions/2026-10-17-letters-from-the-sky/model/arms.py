"""Twelve identical arms or twelve independent ones? The linear reader, trained and
tested on the same numbers of crystals (900 and 300), on a wedge corpus (noise
shared by all twelve half-arms) and a full-lattice corpus (independent noise in
every cell, the twelve half-arms folded together before reading).

    arms.py T450_s1e-05     -> results/arms_T450_s1e-05.json
"""
import json
import pathlib
import sys

import numpy as np

from reader import mutual_info, read

HERE = pathlib.Path(__file__).resolve().parent


def main():
    stem = sys.argv[1]
    out = {}
    for name, files in (("wedge", [f"{stem}.npz", f"{stem}_more.npz"]), ("full", [f"{stem}_full.npz"])):
        zs = [np.load(HERE / "data" / f) for f in files if (HERE / "data" / f).exists()]
        X = np.concatenate([z["X"] for z in zs])[:1200]
        B = np.concatenate([z["bits"] for z in zs])[:1200]
        conf, lam = read(X, B, 2, 300, lams=(100, 300, 1000, 3000, 10000))
        info = [mutual_info(c) for c in conf]
        acc = [np.trace(c) / c.sum() for c in conf]
        out[name] = dict(train=900, test=300, lam=lam, bits=float(sum(info)), acc=np.round(acc, 3).tolist())
        print(name, f"{sum(info):.2f} bits", "lambda", lam, " ".join(f"{a:.2f}" for a in acc), flush=True)
    (HERE / "results" / f"arms_{stem}.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
