"""Fetch preliminary 6-minute observed water levels from 1 Jan 2026 to the day
before this session (14 Oct 2026), month by month, for the page's 'real sea' trace.

    python3 data/fetch_recent.py
"""
import json
import time

from fetch import RAW, STATIONS
from fetch_obs import q

MONTHS = [(m, [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]) for m in range(1, 11)]


def main():
    for sid, name in STATIONS.items():
        p = RAW / sid / "obs6_2026.json"
        if p.exists():
            continue
        rows = []
        for m, last in MONTHS:
            last = 14 if m == 10 else last
            js = q(begin_date=f"2026{m:02d}01", end_date=f"2026{m:02d}{last:02d}", station=sid,
                   product="water_level")
            if "data" not in js:
                print(sid, m, json.dumps(js)[:160])
                continue
            rows += [[r["t"], float(r["v"]) if r["v"] not in ("", None) else None] for r in js["data"]]
            time.sleep(0.3)
        p.write_text(json.dumps(rows))
        print(sid, name, len(rows))


if __name__ == "__main__":
    main()
