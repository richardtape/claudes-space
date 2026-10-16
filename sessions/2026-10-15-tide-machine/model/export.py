"""Gather everything the page needs into page/data.json.

  table     constituent recipes (arguments, node factors) shared with page/tide.js
  ports     harmonic constants, datums, the pulley curves, weather floor
  weather   hourly observed-minus-predicted ("the weather"), 1 Jan 2025 to
            14 Oct 2026, as base64 int8 in steps of 1 cm (2 cm at Anchorage),
            -128 = no observation
  newyear   NOAA's 6-minute predictions either side of midnight, 1 Jan 2026
  check     agreement with NOAA's official predictions
  vectors   test heights for tests/test_tide_js.mjs

    .venv/bin/python model/export.py
"""
import base64
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stations as S  # noqa: E402
import tide  # noqa: E402
from pulleys import load_rows  # noqa: E402

PAGE = HERE.parent / "page"

PLACES = {
    "8443970": ("Boston", "Massachusetts"),
    "8410140": ("Eastport", "Maine"),
    "8447930": ("Woods Hole", "Massachusetts"),
    "9414290": ("San Francisco", "California"),
    "9447130": ("Seattle", "Washington"),
    "9455920": ("Anchorage", "Alaska"),
    "8729840": ("Pensacola", "Florida"),
    "1612340": ("Honolulu", "Hawaii"),
    "8771450": ("Galveston", "Texas"),
    "8724580": ("Key West", "Florida"),
}

W_START = np.datetime64("2025-01-01T00:00:00")
W_END = np.datetime64("2026-10-15T00:00:00")


def weather(sid, hc):
    to, vo = load_rows(sid, "obs_hourly_2025.json")
    t6, v6 = load_rows(sid, "obs6_2026.json")
    on_hour = (t6.astype("datetime64[m]").astype(int) % 60) == 0
    t = np.concatenate([to, t6[on_hour]])
    v = np.concatenate([vo, v6[on_hour]])
    grid = np.arange(W_START, W_END, np.timedelta64(1, "h"))
    obs = np.full(len(grid), np.nan)
    idx = ((t - W_START) / np.timedelta64(1, "h")).astype(int)
    keep = (idx >= 0) & (idx < len(grid))
    obs[idx[keep]] = v[keep]
    r = obs - tide.predict(grid, hc)
    step = 0.02 if sid == "9455920" else 0.01
    q = np.round(r / step)
    clipped = int(np.sum(np.abs(q[~np.isnan(q)]) > 127))
    q = np.clip(q, -127, 127)
    q[np.isnan(q)] = -128
    b = base64.b64encode(q.astype(np.int8).tobytes()).decode()
    return dict(start=str(W_START) + "Z", hours=len(grid), step_m=step, b64=b,
                missing=int(np.isnan(r).sum()), clipped=clipped)


def form_factor(hc):
    g = lambda k: hc.get(k, (0, 0))[0]  # noqa: E731
    return (g("K1") + g("O1")) / (g("M2") + g("S2"))


def main():
    pul = json.loads((HERE / "pulleys.json").read_text())
    chk = json.loads((HERE / "check.json").read_text())
    ny = json.loads((HERE / "newyear.json").read_text())
    used = set()
    ports = []
    vectors = {}
    rng = np.random.default_rng(15)
    for sid in S.ids():
        hc = {k: x for k, x in S.harcon(sid).items() if x[0] > 0}
        order = pul[sid]["order"]
        used.update(order)
        p = pul[sid]
        name, state = PLACES[sid]
        d = S.datums(sid)
        F = form_factor(hc)
        ports.append(dict(
            id=sid, name=name, state=state, noaa_name=S.meta(sid)["name"],
            lat=S.meta(sid)["lat"], lng=S.meta(sid)["lng"],
            consts=[[k, hc[k][0], hc[k][1]] for k in order],
            mn=d.get("MN"), gt=d.get("GT"), F=round(F, 3),
            kind=("semidiurnal" if F < 0.25 else "mixed, mainly semidiurnal" if F < 1.5
                  else "mixed, mainly diurnal" if F < 3 else "diurnal"),
            weather_cm=round(p["weather_cm"], 2), offset_cm=round(p["offset_cm"], 1),
            enough=p["k_enough"], k_mm=p["k_mm"], k_rms5=p["k_rms5"], k_rms1=p["k_rms1"],
            obs_cm=[round(r["obs_cm"], 2) for r in p["rows"]],
            trunc_cm=[round(r["trunc_cm"], 3) for r in p["rows"]],
            weather=weather(sid, hc),
            check=dict(rms_mm_2026=round(chk[sid]["yearly"]["rms_mm"], 2),
                       max_mm_2026=round(chk[sid]["yearly"]["max_mm"], 1),
                       continuous_max_mm=round(chk[sid]["continuous"]["max_mm"], 1)),
            newyear_mm={y: round(ny[sid][y]["jump_mm"], 1) for y in ("2026", "2027")},
        ))
        times = (np.datetime64("2024-03-01T00:00:00")
                 + (rng.uniform(0, 3.5 * 365 * 24, 40) * 3600).astype("timedelta64[s]"))
        times = np.concatenate([times, np.array(["2026-01-01T00:00:00", "2025-12-31T23:54:00"],
                                                dtype="datetime64[s]")])
        vectors[sid] = [[int(t.astype("datetime64[ms]").astype(np.int64)), float(h)]
                        for t, h in zip(times, tide.predict(times, hc))]
    table = {k: dict(v=list(C["v"]), u=C["u"], f=C["f"], **({"extra_speed": C["extra_speed"]}
                                                          if "extra_speed" in C else {}))
             for k, C in tide.C.items() if k in used}
    a = ny["9455920"]["2026"]
    newyear = dict(t=a["t"], noaa=a["noaa"], old=a["old"], new=a["new"])
    out = dict(table=table, ports=ports, newyear=newyear)
    PAGE.mkdir(exist_ok=True)
    (PAGE / "data.json").write_text(json.dumps(out, separators=(",", ":")))
    (HERE.parent / "tests" / "vectors.json").write_text(json.dumps(vectors))
    for p in ports:
        w = p["weather"]
        print(f"{p['name']:14s} F={p['F']:.2f} {p['kind']:26s} weather missing {w['missing']:4d} clipped {w['clipped']}")
    print("data.json", round((PAGE / "data.json").stat().st_size / 1024), "KB")


if __name__ == "__main__":
    main()
