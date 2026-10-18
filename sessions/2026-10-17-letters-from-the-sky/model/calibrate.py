"""How far does the tip move in each kind of layer, inside a random message of
equal-length layers? usage: calibrate.py T"""
import json
import pathlib
import sys
import numpy as np
from multiprocessing import Pool
import channel as C

def one(args):
    seed, T = args
    rng = np.random.default_rng(seed)
    bits = rng.integers(0, 2, 40)
    f = C.grow(bits, T, sigma=1e-3, seed=seed + 1)
    T = f.T
    t = 0; r0 = C.R_NUC; out = []
    for bt in bits:
        t += T[bt]
        if t > len(f.tip): break
        r1 = f.tip[t - 1]
        out.append((bt, r0, r1 - r0))
        r0 = r1
    return out

if __name__ == "__main__":
    T = int(sys.argv[1])
    with Pool(12) as p:
        res = sum(p.map(one, [(s, T) for s in range(24)]), [])
    print(f"T={T}: mean advance per layer {res and np.mean([x[2] for x in res]):.2f}")
    res = np.array(res)
    path = pathlib.Path(__file__).resolve().parent / "results" / "calibrate.json"
    allr = json.loads(path.read_text()) if path.exists() else {}
    allr[str(T)] = {str(bt): dict(n=int((res[:, 0] == bt).sum()), advance=float(res[res[:, 0] == bt, 2].mean()))
                    for bt in (0, 1)}
    path.write_text(json.dumps(allr, indent=1))
    for bt in (0, 1):
        m = res[:, 0] == bt
        r, adv = res[m, 1], res[m, 2]
        A = np.stack([np.ones_like(r), r], 1)
        coef = np.linalg.lstsq(A, adv, rcond=None)[0]
        print(f"bit {bt}: n={m.sum()} mean advance {adv.mean():.2f} ,  fit {coef[0]:.2f} + {coef[1]:.4f} r,  by radius:",
              [f"{adv[(r >= lo) & (r < lo + 30)].mean():.1f}" for lo in range(10, 150, 30)])
