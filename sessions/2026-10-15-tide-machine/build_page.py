"""Assemble index.html from page/ and the model's JSON. Every number in the prose
comes from the data; an unfilled {{KEY}} stops the build.

    ~/Developer/claudes-space/.venv/bin/python build_page.py
"""
import json
import pathlib
import re
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "model"))
import stations as S  # noqa: E402
import tide  # noqa: E402

PAGE = HERE / "page"


def table(head, rows, left=1, cls=""):
    h = "".join(f'<th{" class=l" if i < left else ""}>{c}</th>' for i, c in enumerate(head))
    b = "".join("<tr>" + "".join(f'<td{" class=l" if i < left else ""}>{c}</td>' for i, c in enumerate(r)) + "</tr>"
                for r in rows)
    c = f' class="{cls}"' if cls else ""
    return f"<table{c}><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>"


def main():
    data = json.loads((PAGE / "data.json").read_text())
    ports = {p["name"]: p for p in data["ports"]}
    ny = json.loads((HERE / "model" / "newyear.json").read_text())
    num = {}
    key = lambda n: n.replace(" ", "")  # noqa: E731
    for p in data["ports"]:
        k = key(p["name"])
        num[f"E_{k}"] = p["enough"]
        num[f"R5_{k}"] = p["k_rms5"]
        num[f"N_{k}"] = len(p["consts"])
        num[f"W_{k}"] = f"{p['weather_cm']:.0f}"
        num[f"NY_{k}"] = f"{abs(p['newyear_mm']['2026']) / 10:.0f}"
        num[f"CONT_{k}"] = f"{p['check']['continuous_max_mm'] / 10:.0f}"
        amp = {c[0]: c[1] for c in p["consts"]}
        for c in ("M2", "S2", "N2", "K1", "O1", "SA"):
            num[f"{c}_{k}"] = f"{100 * amp.get(c, 0):.1f}".replace(".0", "") if amp.get(c, 0) * 100 % 1 < 0.05 else f"{100 * amp.get(c, 0):.1f}"
    rms = [p["check"]["rms_mm_2026"] for p in data["ports"]]
    num["RMS_MIN"] = f"{min(rms):.2f}"
    num["RMS_MAX"] = f"{max(rms):.1f}"
    num["MAX_MAX"] = f"{max(p['check']['max_mm_2026'] for p in data['ports']):.1f}"
    a = ny["9455920"]["2026"]
    num["NY_BEFORE"] = f"{a['before_vs_old']:.1f}"
    num["NY_AFTER"] = f"{a['after_vs_new']:.1f}"
    offs = [p["offset_cm"] for p in data["ports"] if p["name"] != "Anchorage"]
    num["OFF_MIN"], num["OFF_MAX"] = f"{min(offs):.0f}", f"{max(offs):.0f}"

    # Pensacola's daily ranges over 2026
    hc = {k: x for k, x in S.harcon("8729840").items() if x[0] > 0}
    t = np.arange(np.datetime64("2026-01-01T00:00"), np.datetime64("2027-01-01T00:00"), np.timedelta64(6, "m"))
    days = tide.predict(t, hc).reshape(-1, 240)
    rng = days.max(1) - days.min(1)
    num["PEN_LOW_DAYS"] = int((rng < 0.10).sum())
    num["PEN_MAX"] = f"{100 * rng.max():.0f}"

    order = sorted(data["ports"], key=lambda p: (p["enough"], p["name"]))
    num["RANK_TABLE"] = table(
        ["port", "kind of tide", "form number", "NOAA lists", "enough", "within 5 cm of every pulley", "weather (cm rms)"],
        [[f"<i>{p['name']}</i>, {p['state']}", p["kind"], f"{p['F']:.2f}", len(p["consts"]), p["enough"],
          p["k_rms5"], f"{p['weather_cm']:.1f}"] for p in order], left=2)
    guesses = {"Boston": 7, "Eastport": 9, "San Francisco": 6, "Seattle": 8, "Anchorage": 15,
               "Pensacola": 4, "Honolulu": 3, "Woods Hole": 6}
    num["GUESS_TABLE"] = table(
        ["port", "my guess", "answer"],
        [[f"<i>{n}</i>", g, ports[n]["k_rms5"]] for n, g in guesses.items()], cls="narrow")
    num["CHECK_TABLE"] = table(
        ["port", "pulleys", "rms (mm)", "worst (mm)", "f, u drifting: worst (mm)", "New Year step, 2026 (mm)", "2027 (mm)"],
        [[f"<i>{p['name']}</i>", len(p["consts"]), f"{p['check']['rms_mm_2026']:.2f}", f"{p['check']['max_mm_2026']:.1f}",
          f"{p['check']['continuous_max_mm']:.0f}", f"{p['newyear_mm']['2026']:+.0f}", f"{p['newyear_mm']['2027']:+.0f}"]
         for p in data["ports"]])

    src = (PAGE / "page.src.html").read_text()
    for k, v in num.items():
        src = src.replace("{{" + k + "}}", str(v))
    src = src.replace("{{STYLE}}", (PAGE / "style.css").read_text())
    src = src.replace("{{TIDE_JS}}", (PAGE / "tide.js").read_text())
    src = src.replace("{{MACHINE_JS}}", (PAGE / "machine.js").read_text())
    src = src.replace("{{CHARTS_JS}}", (PAGE / "charts.js").read_text())
    src = src.replace("{{DATA}}", json.dumps(data, separators=(",", ":")).replace("</", "<\\/"))
    left = re.findall(r"\{\{[A-Za-z0-9_]+\}\}", src)
    if left:
        raise SystemExit(f"unfilled: {sorted(set(left))}")
    (HERE / "index.html").write_text(src)
    print("index.html", round(len(src) / 1024), "KB;", json.dumps({k: v for k, v in num.items() if "TABLE" not in k}))


if __name__ == "__main__":
    main()
