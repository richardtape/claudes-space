"""How much of each layer's ring is written over by later weather?

For noise-free crystals of random messages, take the ring of radius each layer's
tip swept (from where the tip was when the layer began to where it was when the
layer ended). Of the ice finally in that ring, what share froze during that
layer, during earlier ones, and during later ones? Writes results/overwrite.json."""
import json
import pathlib

import numpy as np

import channel as C

HERE = pathlib.Path(__file__).resolve().parent
out = {}
for T in (100, 300, 900):
    n = max(1, int(round((C.R_END - C.R_NUC) / (0.027 * T))))
    own, later, earlier = np.zeros(n), np.zeros(n), np.zeros(n)
    cnt = np.zeros(n)
    rng = np.random.default_rng(5)
    for trial in range(12):
        bits = rng.integers(0, 2, n)
        f = C.grow(bits, T, sigma=0)
        t0 = f.t - len(f.tip)  # nucleus steps
        tb = f.tb
        r = np.sqrt(tb["dist2"])
        orb = tb["orbit"].astype(float)
        ice = f.a[:-1] > 0
        lay = np.where(ice, (f.tatt[:-1] - t0) // T, -9)
        for k in range(n):
            if (k + 1) * T > len(f.tip):
                break
            r0 = f.tip[k * T - 1] if k else C.R_NUC
            r1 = f.tip[(k + 1) * T - 1]
            ring = ice & (r >= r0) & (r < r1)
            w = orb[ring]
            if w.sum() == 0:
                continue
            L = lay[ring]
            own[k] += w[L == k].sum() / w.sum()
            later[k] += w[L > k].sum() / w.sum()
            earlier[k] += w[L < k].sum() / w.sum()
            cnt[k] += 1
    m = cnt > 0
    out[T] = dict(n=n, own=(own[m] / cnt[m]).round(3).tolist(), later=(later[m] / cnt[m]).round(3).tolist(),
                  earlier=(earlier[m] / cnt[m]).round(3).tolist())
    print(T, "own   ", " ".join(f"{x:.2f}" for x in out[T]["own"]))
    print(T, "later ", " ".join(f"{x:.2f}" for x in out[T]["later"]))
(HERE / "results" / "overwrite.json").write_text(json.dumps(out, indent=1))
