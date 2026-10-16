"""Does NOAA's predicted sea jump at midnight on New Year's Day?

NOAA's predictions match our machine only when f and u are frozen for each calendar
year. If that is really what NOAA does, its predicted curve must step at 00:00 UT on
1 January, by the difference between last year's formula and this year's.

Test: fit NOAA's own 6-minute predictions either side of midnight with (a) the old
year's formula and (b) the new year's. Writes model/newyear.json.
"""
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stations as S  # noqa: E402
import tide  # noqa: E402


def formula(year, hc, times):
    t0, tab = tide.year_tables(year, list(hc))
    hrs = (times - t0) / np.timedelta64(1, "h")
    h = np.zeros(len(times))
    for nm, (H, k) in hc.items():
        V0, f, u, sp = tab[nm]
        h += f * H * np.cos(tide.D2R * (V0 + u + sp * hrs - k))
    return h


def main():
    out = {}
    for sid in S.ids():
        hc = {k: x for k, x in S.harcon(sid).items() if x[0] > 0}
        res = {}
        for y in (2026, 2027):
            rows = json.loads((S.RAW / sid / f"newyear_{y}.json").read_text())
            t = np.array([r[0].replace(" ", "T") for r in rows], dtype="datetime64[s]")
            v = np.array([r[1] for r in rows])
            before = t < np.datetime64(f"{y}-01-01T00:00:00")
            old, new = formula(y - 1, hc, t), formula(y, hc, t)
            rms = lambda a: 1000 * float(np.sqrt(np.mean(a ** 2)))  # noqa: E731
            res[y] = dict(
                jump_mm=float(1000 * (new - old)[~before][0]),
                before_vs_old=rms(v[before] - old[before]), before_vs_new=rms(v[before] - new[before]),
                after_vs_old=rms(v[~before] - old[~before]), after_vs_new=rms(v[~before] - new[~before]),
                t=[str(x) for x in t], noaa=v.tolist(), old=old.tolist(), new=new.tolist())
            r = res[y]
            print(f"{S.meta(sid)['name'][:14]:14s} {y}: step {r['jump_mm']:+7.1f} mm | NOAA before midnight: "
                  f"old {r['before_vs_old']:.2f} / new {r['before_vs_new']:.1f} mm rms | after: "
                  f"old {r['after_vs_old']:.1f} / new {r['after_vs_new']:.2f}")
        out[sid] = res
    (HERE / "newyear.json").write_text(json.dumps(out))


if __name__ == "__main__":
    main()
