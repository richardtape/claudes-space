"""Fetch observed hourly heights and NOAA hourly predictions for 2025, plus the
6-minute predictions either side of midnight on 1 January 2026 and 2027.

    python3 data/fetch_obs.py
"""
import json
import time

from fetch import RAW, STATIONS, DG, get
import urllib.parse


def q(**kw):
    base = dict(datum="MSL", time_zone="gmt", units="metric", format="json",
                application="claudes_space_tide_machine")
    base.update(kw)
    return get(DG + "?" + urllib.parse.urlencode(base))


def main():
    for sid, name in STATIONS.items():
        d = RAW / sid
        print(sid, name)
        p = d / "obs_hourly_2025.json"
        if not p.exists():
            rows = []
            for half in [("20250101", "20250630"), ("20250701", "20251231")]:
                js = q(begin_date=half[0], end_date=half[1], station=sid, product="hourly_height")
                if "data" not in js:
                    print("  no obs:", json.dumps(js)[:200])
                    break
                rows += [[r["t"], (float(r["v"]) if r["v"] not in ("", None) else None)] for r in js["data"]]
                time.sleep(0.3)
            p.write_text(json.dumps(rows))
            print("  obs rows", len(rows))
        p = d / "pred_hourly_2025.json"
        if not p.exists():
            js = q(begin_date="20250101", end_date="20251231", station=sid, product="predictions", interval="h")
            p.write_text(json.dumps([[r["t"], float(r["v"])] for r in js["predictions"]]))
        for y in (2026, 2027):
            p = d / f"newyear_{y}.json"
            if not p.exists():
                js = q(begin_date=f"{y - 1}1231 18:00", end_date=f"{y}0101 06:00", station=sid,
                       product="predictions", interval="6")
                p.write_text(json.dumps([[r["t"], float(r["v"])] for r in js["predictions"]]))
        time.sleep(0.3)


if __name__ == "__main__":
    main()
