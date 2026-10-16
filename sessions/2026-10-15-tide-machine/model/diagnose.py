"""Recover NOAA's effective node factor f and argument (V0+u) for one constituent.

Fit NOAA's 2026 prediction minus our sum-without-that-constituent onto cos/sin at
its speed (with every other constituent's frequency also in the fit, to soak up
any small cross-talk). Compare with our f and V0+u.
"""
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import stations as S  # noqa: E402
import tide  # noqa: E402


def recover(sid, name, year=2026):
    t, v = S.pred6(sid, year)
    hc = {k: x for k, x in S.harcon(sid).items() if x[0] > 0}
    H, kappa = hc[name]
    rest = {k: x for k, x in hc.items() if k != name}
    r = v - tide.predict(t, rest, "yearly")
    t0, tab = tide.year_tables(year, [name])
    hrs = (t - t0) / np.timedelta64(1, "h")
    w = tide.speed(name) * tide.D2R
    A = np.stack([np.cos(w * hrs), np.sin(w * hrs), np.ones_like(hrs)], 1)
    (a, b, _), *_ = np.linalg.lstsq(A, r, rcond=None)
    # f H cos(wt + phi) = f H cos(phi) cos(wt) - f H sin(phi) sin(wt), phi = V0 + u - kappa
    fH = np.hypot(a, b)
    phi = np.degrees(np.arctan2(-b, a))
    noaa_arg = (phi + kappa) % 360
    V0, f, u, _ = tab[name]
    return dict(f_noaa=fH / H, arg_noaa=noaa_arg, f_ours=f, arg_ours=(V0 + u) % 360,
                dphase=((noaa_arg - V0 - u + 180) % 360) - 180, H=H)


if __name__ == "__main__":
    for spec in sys.argv[1:]:
        sid, name = spec.split(":")
        d = recover(sid, name)
        print(f"{sid} {name:7s} H={d['H']:.3f}  f noaa {d['f_noaa']:.4f} ours {d['f_ours']:.4f}   "
              f"V0+u noaa {d['arg_noaa']:7.2f} ours {d['arg_ours']:7.2f}  diff {d['dphase']:+7.2f}")
