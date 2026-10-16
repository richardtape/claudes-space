"""Load the NOAA files fetched by data/fetch.py."""
import json
import pathlib

import numpy as np

RAW = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw"

ORDER = ["8443970", "8410140", "8447930", "9414290", "9447130", "9455920",
         "8729840", "1612340", "8771450", "8724580"]


def ids():
    return [s for s in ORDER if (RAW / s / "harcon.json").exists()]


def meta(sid):
    m = json.loads((RAW / sid / "meta.json").read_text())["stations"][0]
    return dict(id=sid, name=m["name"], state=m.get("state", ""),
                lat=float(m["lat"]), lng=float(m["lng"]))


def harcon(sid):
    js = json.loads((RAW / sid / "harcon.json").read_text())
    return {c["name"]: (float(c["amplitude"]), float(c["phase_GMT"]))
            for c in js["HarmonicConstituents"]}


def harcon_speeds(sid):
    js = json.loads((RAW / sid / "harcon.json").read_text())
    return {c["name"]: float(c["speed"]) for c in js["HarmonicConstituents"]}


def datums(sid):
    js = json.loads((RAW / sid / "datums.json").read_text())
    return {d["name"]: float(d["value"]) for d in js["datums"] if d.get("value") is not None}


def pred6(sid, year=2026):
    rows = json.loads((RAW / sid / f"pred6_{year}.json").read_text())
    t = np.array([r[0].replace(" ", "T") for r in rows], dtype="datetime64[s]")
    v = np.array([r[1] for r in rows])
    return t, v


def hilo(sid, year=2026):
    rows = json.loads((RAW / sid / f"hilo_{year}.json").read_text())
    t = np.array([r[0].replace(" ", "T") for r in rows], dtype="datetime64[s]")
    v = np.array([r[1] for r in rows])
    kind = [r[2] for r in rows]
    return t, v, kind
