"""Check the machine against NOAA's official 6-minute predictions for 2026.

For each station: residual statistics, then a least-squares fit of the residual
onto every constituent's frequency, which names any constituent whose
argument, node factor or phase convention disagrees with NOAA's.

    .venv/bin/python model/check.py [--fit]
"""
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import stations as S  # noqa: E402
import tide  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parent / "check.json"


def residual_fit(t, r, names):
    hrs = (t - t[0]) / np.timedelta64(1, "h")
    cols = [np.ones_like(hrs)]
    for nm in names:
        w = tide.speed(nm) * tide.D2R
        cols += [np.cos(w * hrs), np.sin(w * hrs)]
    A = np.stack(cols, 1)
    x, *_ = np.linalg.lstsq(A, r, rcond=None)
    amp = {nm: float(np.hypot(x[1 + 2 * i], x[2 + 2 * i])) for i, nm in enumerate(names)}
    return amp, r - A @ x


def main(fit=False):
    out = {}
    for sid in S.ids():
        t, v = S.pred6(sid)
        hc = S.harcon(sid)
        hc = {k: x for k, x in hc.items() if x[0] > 0}
        row = {"name": S.meta(sid)["name"], "n_constituents": len(hc)}
        for mode in ("yearly", "continuous"):
            r = tide.predict(t, hc, mode) - v
            row[mode] = dict(rms_mm=1000 * float(np.sqrt(np.mean(r ** 2))),
                             max_mm=1000 * float(np.abs(r).max()))
        print(f"{sid} {row['name'][:18]:18s} n={len(hc):3d}  yearly rms {row['yearly']['rms_mm']:.2f} "
              f"max {row['yearly']['max_mm']:.1f} mm   continuous rms {row['continuous']['rms_mm']:.1f} "
              f"max {row['continuous']['max_mm']:.1f} mm")
        if fit:
            r = tide.predict(t, hc, "yearly") - v
            amp, rest = residual_fit(t, r, list(hc))
            top = sorted(amp.items(), key=lambda kv: -kv[1])[:6]
            print("     residual by constituent (mm):",
                  ", ".join(f"{k} {1000 * a:.2f}" for k, a in top),
                  f"| unexplained rms {1000 * rest.std():.2f}")
        out[sid] = row
    OUT.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(fit="--fit" in sys.argv)
