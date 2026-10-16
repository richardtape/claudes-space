"""How many pulleys does a port need?

For each port, add constituents to the machine one at a time, largest amplitude
first (the order a machine builder would choose), and after each one measure:

  trunc_cm  rms difference from the full prediction over 2026 (6-minute steps)
  obs_cm    rms difference from what the sea actually did in 2025 (hourly,
            observed minus predicted, the mean offset removed)
  hilo      share of 2026's high and low waters (from the full prediction) that
            the reduced machine puts within 10 minutes and 10 cm

Writes model/pulleys.json.
"""
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stations as S  # noqa: E402
import tide  # noqa: E402

OBS_CACHE = {}


def load_rows(sid, fn):
    rows = json.loads((S.RAW / sid / fn).read_text())
    t = np.array([r[0].replace(" ", "T") for r in rows], dtype="datetime64[s]")
    v = np.array([np.nan if r[1] is None else r[1] for r in rows], float)
    return t, v


def terms(times, hc, year_mode=True):
    """Each constituent's contribution as a row, so subsets are cheap sums."""
    names = list(hc)
    out = np.zeros((len(names), len(times)))
    for i, nm in enumerate(names):
        out[i] = tide.predict(times, {nm: hc[nm]})
    return names, out


def extrema(t_hours, h):
    """Local maxima/minima of a sampled curve, refined by a parabola through 3 points."""
    d = np.diff(h)
    idx = np.where(np.sign(d[:-1]) != np.sign(d[1:]))[0] + 1
    out = []
    for i in idx:
        y0, y1, y2 = h[i - 1], h[i], h[i + 1]
        den = y0 - 2 * y1 + y2
        if den == 0:
            continue
        x = 0.5 * (y0 - y2) / den
        dt = t_hours[1] - t_hours[0]
        out.append((t_hours[i] + x * dt, y1 - 0.25 * (y0 - y2) * x, 1 if den < 0 else -1))
    return np.array(out)


def hilo_score(full_ex, red_ex, dt_h=10 / 60, dh=0.10):
    """Share of full extrema matched by a same-kind reduced extremum within dt and dh."""
    if len(red_ex) == 0:
        return 0.0
    ok = 0
    for kind in (1, -1):
        F = full_ex[full_ex[:, 2] == kind]
        R = red_ex[red_ex[:, 2] == kind]
        if len(R) == 0:
            continue
        j = np.searchsorted(R[:, 0], F[:, 0])
        for a, jj in zip(F, j):
            best = None
            for c in (jj - 1, jj):
                if 0 <= c < len(R):
                    if best is None or abs(R[c, 0] - a[0]) < abs(R[best, 0] - a[0]):
                        best = c
            if best is not None and abs(R[best, 0] - a[0]) <= dt_h and abs(R[best, 1] - a[1]) <= dh:
                ok += 1
    return ok / len(full_ex)


def run(sid):
    hc = {k: x for k, x in S.harcon(sid).items() if x[0] > 0}
    order = sorted(hc, key=lambda k: -hc[k][0])
    hc = {k: hc[k] for k in order}

    t6, _ = S.pred6(sid, 2026)
    hrs6 = (t6 - t6[0]) / np.timedelta64(1, "h")
    names, T6 = terms(t6, hc)
    full6 = T6.sum(0)
    full_ex = extrema(hrs6, full6)

    to, vo = load_rows(sid, "obs_hourly_2025.json")
    ok = ~np.isnan(vo)
    to, vo = to[ok], vo[ok]
    _, To = terms(to, hc)

    rows = []
    cum6 = np.zeros_like(full6)
    cumo = np.zeros(len(to))
    for k in range(len(names) + 1):
        if k > 0:
            cum6 += T6[k - 1]
            cumo += To[k - 1]
        trunc = full6 - cum6
        w = vo - cumo
        red_ex = extrema(hrs6, cum6) if k > 0 else np.zeros((0, 3))
        rows.append(dict(k=k, added=names[k - 1] if k else None,
                         trunc_cm=100 * float(np.sqrt(np.mean(trunc ** 2))),
                         trunc_max_cm=100 * float(np.abs(trunc).max()),
                         obs_cm=100 * float(np.std(w)),
                         hilo=hilo_score(full_ex, red_ex) if k else 0.0))
    floor = rows[-1]["obs_cm"]

    def first(pred):
        for r in rows:
            if pred(r):
                return r["k"]
        return None

    d = S.datums(sid)
    summary = dict(
        id=sid, name=S.meta(sid)["name"], n=len(names), order=names,
        amp={k: hc[k][0] for k in names},
        mean_range_m=d.get("MN"), diurnal_range_m=d.get("GT"),
        weather_cm=floor, offset_cm=100 * float(np.mean(vo - To.sum(0))),
        n_extrema_2026=int(len(full_ex)),
        k_rms5=first(lambda r: r["trunc_cm"] < 5),
        k_rms1=first(lambda r: r["trunc_cm"] < 1),
        k_hilo95=first(lambda r: r["hilo"] >= 0.95),
        k_hilo99=first(lambda r: r["hilo"] >= 0.99),
        k_hilo100=first(lambda r: r["hilo"] >= 1.0),
        # "enough": past this, the brass left out is worth less than 1% of the error
        # the weather brings anyway (total rms within 1% of the all-pulley floor)
        k_enough=first(lambda r: r["obs_cm"] <= 1.01 * floor),
        k_mm=first(lambda r: all(rows[j]["obs_cm"] - rows[j + 1]["obs_cm"] < 0.1
                                 for j in range(r["k"], len(rows) - 1))),
        rows=rows,
    )
    return summary


def main():
    out = {}
    for sid in S.ids():
        s = run(sid)
        out[sid] = s
        print(f"{s['name'][:16]:16s} n={s['n']:3d} weather {s['weather_cm']:5.1f} cm | "
              f"rms<5cm at {s['k_rms5']}, <1cm at {s['k_rms1']} | hilo 95% {s['k_hilo95']}, 99% {s['k_hilo99']}, "
              f"100% {s['k_hilo100']} | enough {s['k_enough']}, <1mm gains after {s['k_mm']} | "
              f"first: {' '.join(s['order'][:6])}")
    (HERE / "pulleys.json").write_text(json.dumps(out))


if __name__ == "__main__":
    main()
