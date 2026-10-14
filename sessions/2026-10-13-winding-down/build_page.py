"""Assemble index.html from page/ and the computed data.

Every number quoted in the page text is filled in here from the JSON the
scripts wrote, so prose and data can't drift apart.

  python build_page.py
"""
import base64
import html
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "physics"))
from tooth import uniform_f1  # noqa: E402

WORDS = {9: "nine", 26: "twenty-six"}

THUMB = """<!doctype html><html><head><meta charset="utf-8"><title>Winding Down: thumbnail</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link href="https://fonts.googleapis.com/css2?family=Old+Standard+TT&display=swap" rel="stylesheet">
<style>%%STYLE%%
body { background: #2c1716; margin: 0; } .hidden { display: none; } #box { cursor: default; }</style></head>
<body><canvas id="box"></canvas>
<div class="hidden"><div id="crank"><svg><g id="crank-arm"></g></svg></div><button id="wind"></button>
<button id="again"></button><span id="where"></span><canvas id="pins"></canvas></div>
<script>window.__DATA__ = %%DATA%%;</script><script>%%SYNTH%%</script><script>%%BOX%%</script></body></html>
"""


def load(*p):
    with open(os.path.join(HERE, *p)) as fh:
        return json.load(fh)


def main():
    tune = load("tune", "tune.json")
    comb = load("physics", "comb.json")
    res = load("physics", "results.json")
    rough = load("physics", "roughness.json")
    clashes = load("tune", "clashes.json")

    teeth = comb["teeth"]
    plain40 = uniform_f1(comb["Lmax_mm"] / 1e3, comb["h_mm"] / 1e3)
    for t in teeth:
        t["f1_rel"] = round(t["f"] / plain40, 5) if t["lead_ratio"] > 0 else 1.0
    leaded = [t for t in teeth if t["lead_ratio"] > 0]

    events = sorted(tune["events"], key=lambda e: (e["t"], e["tooth"]))
    data = dict(
        tune=dict(duration=round(tune["duration"], 4), tempo=tune["tempo"],
                  bars=[dict(bar=b["bar"], chord=b["chord"], t=round(b["t"], 4)) for b in tune["bars"]],
                  events=[[e["t"], e["tooth"], 0 if e["voice"] == "accomp" else 1] for e in events]),
        comb=dict(teeth=[{k: t[k] for k in ("name", "midi", "f", "L_mm", "lead_mg", "lead_ratio", "ratios",
                                             "freqs", "amps", "t60", "gain", "f1_rel")} for t in teeth]),
        phys=dict(ratios=res["plain"]["ratios"], shapes=res["shapes"],
                  grind=dict(s=res["grind"]["s"], sens=[res["grind"]["sens"][0]], crossover=res["grind"]["crossover"]),
                  lead=[{k: round(v, 5) for k, v in p.items()} for p in res["lead"]]),
        rough=dict(cents=rough["cents"], stretch=rough["stretch"],
                   curves={k: [round(x, 4) for x in v] for k, v in rough["curves"].items()},
                   octave={k: {f: [round(x, 5) for x in v] for f, v in d.items()} for k, d in rough["octave"].items()}),
    )

    # numbers for the prose
    last = events[-1]["t"]
    play = round(last + 3)
    by_tooth = {}
    shortest = 9e9
    for e in events:
        if e["tooth"] in by_tooth:
            shortest = min(shortest, e["t"] - by_tooth[e["tooth"]])
        by_tooth[e["tooth"]] = e["t"]
    c5 = next(t for t in teeth if t["name"] == "C5")
    g2 = next(t for t in teeth if t["name"] == "G2")
    bb3 = next(t for t in teeth if t["name"] == "Bb3")
    shear = res["pluck_plain"]["shear"]
    ri = {c: i for i, c in enumerate(rough["stretch"])}
    oct_s = rough["octave"]["string"]["523.25"]
    oct_t = rough["octave"]["steel"]["523.25"]
    cross2 = res["grind"]["crossover"][1]
    nums = {
        "N_TEETH": str(len(teeth)), "N_TEETH_WORD": WORDS.get(len(teeth), str(len(teeth))),
        "N_LEADED_WORD": WORDS.get(len(leaded), str(len(leaded))),
        "PLAY_TIME": "%d′%02d″" % (play // 60, play % 60),
        "RIT_BAR": str(tune["rit_from_bar"]),
        "N_PINS": str(len(events)), "N_BARS": str(len(tune["bars"])),
        "CYCLE_S": str(round(tune["duration"])),
        "R2": "%.2f" % res["plain"]["ratios"][1], "R3": "%.1f" % res["plain"]["ratios"][2],
        "R4": "%.1f" % res["plain"]["ratios"][3],
        "R2_CENTS": "%d" % round(res["plain"]["cents_above_2oct"]),
        "SHEAR2_PCT": "%d" % round(100 * abs(shear[1] / shear[0])),
        "C5_T1": "%.1f" % c5["t60"][0], "C5_T2": "%.1f" % c5["t60"][1],
        "STRING_25": "%.2f" % oct_s[ri[25]],
        "STRING_M3": "%.2f" % rough["curves"]["string"][rough["cents"].index(300)],
        "STEEL_25": "%.3f" % abs(oct_t[ri[25]]),
        "CROSS_PCT": "%d" % round(100 * res["grind"]["crossover"][0][0]),
        "CROSS2": "%d%%, %d%% and %d%%" % tuple(round(100 * x) for x in cross2),
        "LMAX": "%d" % comb["Lmax_mm"],
        "LEAD_MIN": "%d" % round(bb3["lead_mg"]), "LEAD_MAX": "%d" % round(g2["lead_mg"]),
        "LEAD_MAX_RATIO": "%.1f" % g2["lead_ratio"],
        "G2_R2": "%.2f×" % g2["ratios"][1],
        "G2_CENTS": "%d" % round(-1200 * math.log2(g2["ratios"][1] / 8)),
        "MIN_GAP": "%.2f" % tune["min_gap"], "SHORTEST": "%.2f" % shortest,
        "N_CLASHES": str(len(clashes)),
        "BARS4_S": "%.1f" % tune["bars"][4]["t"],
    }
    assert oct_t[ri[25]] <= 0, "the steel octave got rougher when stretched; rewrite the sentence"

    checks = "\n".join(
        '    <li>%s</li>' % html.escape(c["rule"][0].upper() + c["rule"][1:]) for c in tune["checks"] if c["ok"])
    assert all(c["ok"] for c in tune["checks"]), "a music check fails"

    with open(os.path.join(HERE, "img", "spectrogram-bars1-4.png"), "rb") as fh:
        spectro = "data:image/png;base64," + base64.b64encode(fh.read()).decode()

    src = open(os.path.join(HERE, "page", "page.src.html")).read()
    for k, v in nums.items():
        src = src.replace("{{%s}}" % k, v)
    assert "{{" not in src, src[src.index("{{"):src.index("{{") + 40]
    parts = {
        "%%STYLE%%": open(os.path.join(HERE, "page", "style.css")).read(),
        "%%SYNTH%%": open(os.path.join(HERE, "page", "synth.js")).read(),
        "%%BOX%%": open(os.path.join(HERE, "page", "box.js")).read(),
        "%%FIGS%%": open(os.path.join(HERE, "page", "figures.js")).read(),
        "%%DATA%%": json.dumps(data, separators=(",", ":")),
        "%%CHECKS%%": checks,
        "%%SPECTRO%%": spectro,
    }
    for k, v in parts.items():
        src = src.replace(k, v)
    with open(os.path.join(HERE, "index.html"), "w") as fh:
        fh.write(src)
    # thumb.html: the mechanism alone, for thumb.png and hero.png (screenshot it with ?aspect=1&still=<s>)
    thumb = THUMB
    for k, v in parts.items():
        thumb = thumb.replace(k, v)
    with open(os.path.join(HERE, "thumb.html"), "w") as fh:
        fh.write(thumb)
    print("index.html: %.0f KB" % (len(src) / 1024))
    for k, v in nums.items():
        print("  %-15s %s" % (k, v))


if __name__ == "__main__":
    main()
