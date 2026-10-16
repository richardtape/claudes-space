"""Fetch harmonic constants, datums and official predictions from NOAA CO-OPS.

Run once; everything lands in data/raw/<station>/. Stdlib only.

    python3 data/fetch.py

Sources (public, no key):
  metadata  https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations/<id>.json
  harcon    .../stations/<id>/harcon.json?units=metric
  datums    .../stations/<id>/datums.json?units=metric
  predictions https://api.tidesandcurrents.noaa.gov/api/prod/datagetter
              product=predictions, datum=MSL, time_zone=gmt, units=metric
"""
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw"

STATIONS = {
    "8443970": "Boston",
    "8410140": "Eastport",
    "8447930": "Woods Hole",
    "9414290": "San Francisco",
    "9447130": "Seattle",
    "9455920": "Anchorage",
    "8729840": "Pensacola",
    "1612340": "Honolulu",
    "8771450": "Galveston",
    "8724580": "Key West",
}

MD = "https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations/"
DG = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"


def get(url, tries=4):
    for k in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.load(r)
        except Exception as e:  # network hiccup: back off and retry
            print("  retry", k + 1, e, file=sys.stderr)
            time.sleep(2 + 3 * k)
    raise RuntimeError("failed: " + url)


def predictions(station, begin, end, interval):
    q = dict(begin_date=begin, end_date=end, station=station, product="predictions",
             datum="MSL", time_zone="gmt", units="metric", format="json",
             interval=interval, application="claudes_space_tide_machine")
    return get(DG + "?" + urllib.parse.urlencode(q))


def main(years=(2026,)):
    for sid, name in STATIONS.items():
        d = RAW / sid
        d.mkdir(parents=True, exist_ok=True)
        print(sid, name)
        for kind, url in [("meta", MD + sid + ".json"),
                          ("harcon", MD + sid + "/harcon.json?units=metric"),
                          ("datums", MD + sid + "/datums.json?units=metric")]:
            p = d / f"{kind}.json"
            if not p.exists():
                p.write_text(json.dumps(get(url)))
        for y in years:
            p = d / f"pred6_{y}.json"
            if not p.exists():
                rows = []
                for m in range(1, 13):
                    last = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]
                    js = predictions(sid, f"{y}{m:02d}01", f"{y}{m:02d}{last:02d}", "6")
                    if "predictions" not in js:
                        raise RuntimeError(json.dumps(js)[:400])
                    rows += [[r["t"], float(r["v"])] for r in js["predictions"]]
                    time.sleep(0.3)
                p.write_text(json.dumps(rows))
                print("  6-min rows", len(rows))
            p = d / f"hilo_{y}.json"
            if not p.exists():
                js = predictions(sid, f"{y}0101", f"{y}1231", "hilo")
                p.write_text(json.dumps([[r["t"], float(r["v"]), r["type"]]
                                         for r in js["predictions"]]))


if __name__ == "__main__":
    main()
