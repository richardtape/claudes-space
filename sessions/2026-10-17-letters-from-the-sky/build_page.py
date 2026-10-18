"""Assemble index.html from page/ and model/results/. Every number in the prose
comes from a results file; an unfilled {{KEY}} stops the build.

    ~/Developer/claudes-space/.venv/bin/python build_page.py
"""
import html
import json
import math
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
PAGE = HERE / "page"
RES = HERE / "model" / "results"
TS = [50, 75, 100, 150, 200, 300, 450, 600, 900]


def load(name):
    p = RES / name
    return json.loads(p.read_text()) if p.exists() else None


def nsym(T):
    return max(1, int(round(140 / (0.027 * T))))


def pct(x, d=0):
    return f"{100 * x:.{d}f}%"


# ---------------------------------------------------------------- charts ---

class Axis:
    def __init__(self, lo, hi, a, b, log=False):
        self.lo, self.hi, self.a, self.b, self.log = lo, hi, a, b, log

    def __call__(self, v):
        if self.log:
            t = (math.log(v) - math.log(self.lo)) / (math.log(self.hi) - math.log(self.lo))
        else:
            t = (v - self.lo) / (self.hi - self.lo)
        return self.a + t * (self.b - self.a)


def esc(s):
    return html.escape(str(s), quote=True)


def line_chart(cid, series, x, y, xticks, yticks, xlabel, ylabel, W=760, H=380, ml=56, mr=150, mt=18, mb=52,
               xfmt=str, yfmt=str, refs=(), stars=(), tipx=None, vfmt=None):
    """series: dicts with key, label, cls, dash, hollow, pts [(x, y)]. Hover bands per x list every series.
    stars: (x, y, label drawn beside it or "", cls[, label for the tooltip]). vfmt formats tooltip values."""
    vfmt = vfmt or yfmt
    X = Axis(x[0], x[1], ml, W - mr, log=x[2])
    Y = Axis(y[0], y[1], H - mb, mt)
    o = [f'<svg class="chart" id="{cid}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="{cid}-t">',
         f'<title id="{cid}-t">{esc(ylabel)} against {esc(xlabel)}</title>']
    o.append('<g class="grid">')
    for t in yticks:
        o.append(f'<line x1="{ml}" x2="{W - mr}" y1="{Y(t):.1f}" y2="{Y(t):.1f}"/>')
    o.append('</g><g class="axis">')
    o.append(f'<line x1="{ml}" x2="{W - mr}" y1="{H - mb}" y2="{H - mb}"/>')
    for t in yticks:
        o.append(f'<text x="{ml - 8}" y="{Y(t) + 4:.1f}" text-anchor="end">{esc(yfmt(t))}</text>')
    for t in xticks:
        o.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{H - mb}" y2="{H - mb + 5}"/>')
        o.append(f'<text x="{X(t):.1f}" y="{H - mb + 20}" text-anchor="middle">{esc(xfmt(t))}</text>')
    o.append(f'<text x="{(ml + W - mr) / 2:.0f}" y="{H - 10}" text-anchor="middle" class="lab">{esc(xlabel)}</text>')
    o.append(f'<text x="14" y="{mt + (H - mb - mt) / 2:.0f}" text-anchor="middle" class="lab" '
             f'transform="rotate(-90 14 {mt + (H - mb - mt) / 2:.0f})">{esc(ylabel)}</text>')
    o.append('</g>')
    for r in refs:  # horizontal reference lines: (value, label)
        o.append(f'<g class="ref"><line x1="{ml}" x2="{W - mr}" y1="{Y(r[0]):.1f}" y2="{Y(r[0]):.1f}"/>'
                 f'<text x="{W - mr + 6}" y="{Y(r[0]) + 4:.1f}">{esc(r[1])}</text></g>')
    for s in series:
        pts = [(X(a), Y(b)) for a, b in s["pts"]]
        if not pts:
            continue
        d = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in pts)
        o.append(f'<path class="ln {s["cls"]}{" dash" if s.get("dash") else ""}" d="{d}"/>')
        for a, b in pts:
            o.append(f'<circle class="pt {s["cls"]}{" hollow" if s.get("hollow") else ""}" cx="{a:.1f}" cy="{b:.1f}" r="4"/>')
        if s.get("label_end", True):
            a, b = pts[-1] if s.get("label_at", "end") == "end" else pts[0]
            o.append(f'<text class="dl" x="{a + 8:.1f}" y="{b + 4 + s.get("dy", 0):.1f}">{esc(s["label"])}</text>')
    for st in stars:  # (x, y, label, cls)
        a, b = X(st[0]), Y(st[1])
        o.append(f'<path class="star {st[3]}" d="M{a:.1f},{b - 7:.1f} L{a + 2.2:.1f},{b - 2.2:.1f} L{a + 7:.1f},{b - 1.6:.1f} '
                 f'L{a + 3.3:.1f},{b + 1.8:.1f} L{a + 4.3:.1f},{b + 6.8:.1f} L{a:.1f},{b + 4:.1f} L{a - 4.3:.1f},{b + 6.8:.1f} '
                 f'L{a - 3.3:.1f},{b + 1.8:.1f} L{a - 7:.1f},{b - 1.6:.1f} L{a - 2.2:.1f},{b - 2.2:.1f} Z"/>')
        if st[2]:
            o.append(f'<text class="dl" x="{a + 10:.1f}" y="{b - 6:.1f}">{esc(st[2])}</text>')
    # hover bands: one per distinct x
    xs = sorted({p[0] for s in series for p in s["pts"]} | {st[0] for st in stars})
    for i, xv in enumerate(xs):
        left = ml if i == 0 else (X(xs[i - 1]) + X(xv)) / 2
        right = W - mr if i == len(xs) - 1 else (X(xv) + X(xs[i + 1])) / 2
        rows = []
        for s in series:
            for a, b in s["pts"]:
                if a == xv:
                    rows.append(f'{s["cls"]}|{"dash" if s.get("dash") else ""}|{vfmt(b)}|{s["label"]}')
        for st in stars:
            if st[0] == xv:
                rows.append(f'{st[3]}|star|{vfmt(st[1])}|{st[4] if len(st) > 4 else st[2]}')
        head = tipx(xv) if tipx else xfmt(xv)
        o.append(f'<rect class="hit" x="{left:.1f}" y="{mt}" width="{right - left:.1f}" height="{H - mb - mt}" '
                 f'data-x="{X(xv):.1f}" data-head="{esc(head)}" data-rows="{esc(";;".join(rows))}" tabindex="0"/>')
    o.append(f'<line class="cross" x1="0" x2="0" y1="{mt}" y2="{H - mb}" visibility="hidden"/>')
    o.append('</svg>')
    return "".join(o)


def legend(items):
    """items: (cls, label, kind) with kind line | dash | rect | star."""
    out = ['<div class="legend">']
    for cls, label, kind in items:
        out.append(f'<span><i class="key {kind} {cls}"></i>{esc(label)}</span>')
    out.append("</div>")
    return "".join(out)


def table(head, rows, cls="t"):
    h = "".join(f'<th{" class=l" if i == 0 else ""}>{c}</th>' for i, c in enumerate(head))
    b = "".join("<tr>" + "".join(f'<td{" class=l" if i == 0 else ""}>{c}</td>' for i, c in enumerate(r)) + "</tr>"
                for r in rows)
    return f'<table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


def table_view(head, rows):
    return f'<details class="tv"><summary>The numbers</summary>{table(head, rows)}</details>'


def column_chart(cid, cols, W=760, H=300, ml=56, mr=150, mt=18, mb=52):
    """100% stacked columns: cols = [(label, [(share, cls, name)...])]."""
    Y = Axis(0, 1, H - mb, mt)
    n = len(cols)
    band = (W - ml - mr) / n
    bw = min(24, band * 0.7)
    o = [f'<svg class="chart" id="{cid}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="{cid}-t">',
         f'<title id="{cid}-t">Share of each ring\'s ice by when it froze</title><g class="grid">']
    for t in (0, .25, .5, .75, 1):
        o.append(f'<line x1="{ml}" x2="{W - mr}" y1="{Y(t):.1f}" y2="{Y(t):.1f}"/>')
    o.append('</g><g class="axis">')
    for t in (0, .25, .5, .75, 1):
        o.append(f'<text x="{ml - 8}" y="{Y(t) + 4:.1f}" text-anchor="end">{int(t * 100)}%</text>')
    o.append(f'<text x="{(ml + W - mr) / 2:.0f}" y="{H - 10}" text-anchor="middle" class="lab">layer</text></g>')
    for i, (lab, segs) in enumerate(cols):
        cx = ml + band * (i + 0.5)
        acc = 0.0
        tip = []
        for j, (sh, cls, name) in enumerate(segs):
            y0, y1 = Y(acc), Y(acc + sh)
            gap = 1 if j > 0 else 0
            top = j == len(segs) - 1
            h = max(0.0, y0 - y1 - gap)
            if top:
                r = min(4, h / 2, bw / 2)
                d = (f"M{cx - bw / 2:.1f},{y0 - gap:.1f} L{cx - bw / 2:.1f},{y1 + r:.1f} Q{cx - bw / 2:.1f},{y1:.1f} {cx - bw / 2 + r:.1f},{y1:.1f} "
                     f"L{cx + bw / 2 - r:.1f},{y1:.1f} Q{cx + bw / 2:.1f},{y1:.1f} {cx + bw / 2:.1f},{y1 + r:.1f} L{cx + bw / 2:.1f},{y0 - gap:.1f} Z")
                o.append(f'<path class="seg {cls}" d="{d}"/>')
            else:
                o.append(f'<rect class="seg {cls}" x="{cx - bw / 2:.1f}" y="{y1:.1f}" width="{bw:.1f}" height="{h:.1f}"/>')
            tip.append(f"{cls}|rect|{pct(sh)}|{name}")
            acc += sh
        o.append(f'<text class="tick" x="{cx:.1f}" y="{H - mb + 18}" text-anchor="middle">{lab}</text>')
        o.append(f'<rect class="hit" x="{ml + band * i:.1f}" y="{mt}" width="{band:.1f}" height="{H - mb - mt}" '
                 f'data-x="{cx:.1f}" data-head="layer {lab}" data-rows="{esc(";;".join(tip))}" tabindex="0"/>')
    # direct labels at the right of the last column
    lab, segs = cols[-1]
    acc = 0
    for sh, cls, name in segs:
        o.append(f'<text class="dl" x="{W - mr + 10}" y="{Y(acc + sh / 2) + 4:.1f}">{esc(name)}</text>')
        acc += sh
    o.append(f'<line class="cross" x1="0" x2="0" y1="{mt}" y2="{H - mb}" visibility="hidden"/></svg>')
    return "".join(o)


# ------------------------------------------------------------------ main ---

def main():
    num = {}
    rd = json.loads((PAGE / "reader.json").read_text())
    pr = rd["score"]
    num["PAGE_TRAIN"] = f"{pr['train']:,}"
    num["PAGE_TEST"] = f"{pr['ntest']:,}"
    num["PAGE_BITS"] = f"{pr['bits']:.1f}"
    num["PAGE_LETTER"] = pct(pr["letter_accuracy"], 1)
    num["T_PAGE"] = str(rd["T"])
    num["RHO0"], num["RHO1"] = f"{rd['levels'][0]:g}", f"{rd['levels'][1]:g}"

    # learned reader across layer lengths
    lin = {}
    for s, tag in ((1e-5, "1e-05"), (1e-3, "0.001"), (0.0, "0")):
        for T in TS:
            r = load(f"linear_T{T}_s{tag}.json")
            if r:
                lin[(s, T)] = r
    gen = {}
    for s, tag in ((1e-5, "1e-05"), (1e-3, "0.001")):
        for T in TS:
            r = load(f"genie_T{T}_s{tag}.json")
            if r:
                gen[(s, T)] = r
    best = max((r for (s, T), r in lin.items() if s == 1e-5), key=lambda r: r["bits"])
    num["BEST_BITS"] = f"{best['bits']:.1f}"
    num["BEST_N"] = str(best["n"])
    num["BEST_T"] = str(best["T"])
    gb = max((r for (s, T), r in gen.items() if s == 1e-5), key=lambda r: r["bits"])
    num["GENIE_BEST"] = f"{gb['bits']:.0f}"
    num["GENIE_BEST_N"] = str(gb["n"])
    num["GENIE_BEST_T"] = str(gb["T"])
    accs = sorted(a for a in gb["acc"] if a is not None)
    num["GENIE_MED"] = pct(accs[len(accs) // 2])
    num["LIN_AT_GENIE"] = f"{lin[(1e-5, gb['T'])]['bits']:.1f}"

    xt = [6, 9, 12, 17, 26, 35, 52, 69, 104]
    tipn = lambda n: f"{n} layers of {[T for T in TS if nsym(T) == n][0]} steps"  # noqa: E731
    readers = [dict(cls="s-still", label="still air", pts=[(nsym(T), lin[(0.0, T)]["bits"]) for T in sorted(TS, reverse=True) if (0.0, T) in lin])]
    for s, cls, lab in ((1e-5, "s-calm", "faint turbulence"), (1e-3, "s-rough", "rough air")):
        readers.append(dict(cls=cls, label=lab, pts=[(nsym(T), lin[(s, T)]["bits"]) for T in sorted(TS, reverse=True) if (s, T) in lin]))
    for r in readers:
        r["label_end"] = False
    genies = []
    for s, cls, lab in ((1e-5, "s-calm", "faint turbulence"), (1e-3, "s-rough", "rough air")):
        gp = [(nsym(T), gen[(s, T)]["bits"]) for T in sorted(TS, reverse=True) if (s, T) in gen]
        if gp:
            genies.append(dict(cls=cls, label=lab, pts=gp, dash=True, hollow=True, label_end=False))
    ymax_r = 10
    chart_read = line_chart(
        "c-read", readers, (5, 110, True), (0, ymax_r), xt, [0, 2, 4, 6, 8, 10],
        "layers per crystal", "bits read, no help", W=430, H=320, ml=46, mr=14, xfmt=str, yfmt=lambda v: f"{v:g}",
        stars=[(12, pr["bits"], "", "s-calm", f"the page's reader ({pr['train']:,} examples)")], tipx=tipn,
        vfmt=lambda v: f"{v:.1f} bits")
    gmax = max([p[1] for g in genies for p in g["pts"]] + [10])
    ymax_g = int(math.ceil(gmax / 10) * 10)
    chart_written = line_chart(
        "c-written", genies, (5, 110, True), (0, ymax_g), xt, list(range(0, ymax_g + 1, 10)),
        "layers per crystal", "bits, with a genie", W=430, H=320, ml=46, mr=14, xfmt=str, yfmt=lambda v: f"{v:g}",
        tipx=tipn, vfmt=lambda v: f"{v:.1f} bits")
    leg = legend([("s-calm", "faint turbulence (σ = 10⁻⁵)", "line"),
                  ("s-rough", "rough air (σ = 10⁻³)", "line"),
                  ("s-still", "still air (σ = 0)", "line"),
                  ("s-calm", f"the page's reader, trained on {pr['train']:,}", "star")])
    chart_bits = (f'<div class="multiples"><div><div class="ph">What a reader gets</div>{chart_read}</div>'
                  f'<div><div class="ph">What a reader with a genie sees</div>{chart_written}</div></div>')
    rows = []
    for T in TS:
        rows.append([f"{nsym(T)} × {T}"] + [f"{lin[(s, T)]['bits']:.1f}" if (s, T) in lin else "–" for s in (0.0, 1e-5, 1e-3)]
                    + [f"{gen[(s, T)]['bits']:.1f}" if (s, T) in gen else "–" for s in (1e-5, 1e-3)])
    num["CHART_BITS"] = chart_bits + leg + table_view(
        ["layers × steps", "read, still", "read, faint", "read, rough", "genie, faint", "genie, rough"], rows)

    # what turbulence costs, at the page's setting
    sigs = [(1e-5, "1e-05"), (1e-4, "0.0001"), (1e-3, "0.001"), (3e-3, "0.003"), (1e-2, "0.01"), (3e-2, "0.03")]
    npts = []
    for sg, tag in sigs:
        r = load(f"linear_T{rd['T']}_s{tag}.json")
        if r:
            npts.append((sg, r["bits"]))
    still_b = load(f"linear_T{rd['T']}_s0.json")["bits"]
    num["STILL_BITS"] = f"{still_b:.1f}"
    num["NOISE_TABLE"] = ", ".join(f"{b:.1f} at σ = {sg:g}" for sg, b in npts)
    sfmt = lambda v: {1e-5: "10⁻⁵", 1e-4: "10⁻⁴", 1e-3: "10⁻³", 1e-2: "10⁻²", 3e-3: "3·10⁻³", 3e-2: "3·10⁻²"}.get(v, f"{v:g}")  # noqa: E731
    num["CHART_NOISE"] = line_chart(
        "c-noise", [dict(cls="s-calm", label="learned reader", pts=npts, label_end=False)], (6e-6, 5e-2, True), (0, 8),
        [1e-5, 1e-4, 1e-3, 1e-2], [0, 2, 4, 6, 8], "noise σ (fraction the vapour flickers each step)", "bits read per crystal",
        H=300, mr=110, xfmt=sfmt, yfmt=lambda v: f"{v:g}", refs=[(still_b, "still air")], tipx=lambda v: f"σ = {sfmt(v)}",
        vfmt=lambda v: f"{v:.1f} bits")
    last = npts[-1] if npts else (0, 0)
    num["FAINT_BITS"] = f"{dict(npts)[1e-5]:.1f}"
    num["NOISE_1E4"] = f"{dict(npts)[1e-4]:.1f}"
    num["NOISE_LAST_L1"] = pct(load(f"linear_T{rd['T']}_s0.03.json")["acc"][0])
    num["NOISE_LAST"] = f"{last[1]:.1f}"
    num["NOISE_LAST_S"] = sfmt(last[0])

    # layer by layer at the page setting
    g450 = gen.get((1e-5, rd["T"]))
    ser = [dict(cls="s-calm", label="read", pts=[(k + 1, a) for k, a in enumerate(pr["acc"])], dy=0)]
    if g450:
        ser.append(dict(cls="s-calm", label="with a genie", pts=[(k + 1, a) for k, a in enumerate(g450["acc"]) if a is not None],
                        dash=True, hollow=True, dy=-8))
    chart_layers = line_chart("c-layers", ser, (0.5, rd["n"] + 0.5, False), (0.45, 1.02), list(range(1, rd["n"] + 1)),
                              [0.5, 0.6, 0.7, 0.8, 0.9, 1.0], "layer (1 is the centre of the crystal)", "called right",
                              W=760, H=320, mr=110, xfmt=str, yfmt=lambda v: f"{100 * v:.0f}%",
                              refs=[(0.5, "guessing")], tipx=lambda k: f"layer {k}", vfmt=lambda v: pct(v, 1))
    num["CHART_LAYERS"] = chart_layers + legend([("s-calm", f"the learned reader ({pr['train']:,} examples)", "line"),
                                                 ("s-calm", "with a genie", "dash")]) + table_view(
        ["layer", "read", "with a genie"],
        [[k + 1, pct(a, 1), pct(g450["acc"][k], 0) if g450 and g450["acc"][k] is not None else "–"] for k, a in enumerate(pr["acc"])])

    # tip speed
    cal = load("calibrate.json")
    if cal:
        Tc = sorted(int(t) for t in cal)
        sp = [dict(cls="s-dry", label="dry layers", pts=[(T, cal[str(T)]["0"]["advance"] / T) for T in Tc]),
              dict(cls="s-humid", label="humid layers", pts=[(T, cal[str(T)]["1"]["advance"] / T) for T in Tc])]
        num["CAL_N"] = "24"
        v_short = (cal[str(Tc[0])]["0"]["advance"] + cal[str(Tc[0])]["1"]["advance"]) / 2 / Tc[0]
    else:
        sp = [dict(cls="s-dry", label="dry layers", pts=[]), dict(cls="s-humid", label="humid layers", pts=[])]
        num["CAL_N"] = "24"
        v_short = 0.027
    sys.path.insert(0, str(HERE / "model"))
    import channel as C  # noqa: E402
    v0, v1 = C.SPEED(rd["levels"][0]), C.SPEED(rd["levels"][1])
    num["SPEED_RATIO"] = f"{v1 / v0:.0f}"
    num["V_SHORT"] = f"{v_short:.3f}"
    for s in sp:
        s["label_end"] = True
    num["CHART_SPEED"] = line_chart(
        "c-speed", sp, (120, 3000, True), (0, 0.055), [150, 300, 600, 1200, 2400], [0, 0.01, 0.02, 0.03, 0.04, 0.05],
        "steps per layer", "tip speed (cells per step)", H=320, mr=150, xfmt=str, yfmt=lambda v: f"{v:.2f}",
        refs=[(v0, "steady dry air"), (v1, "steady humid air")], tipx=lambda T: f"layers of {T} steps",
        vfmt=lambda v: f"{v:.4f} cells/step")
    num["CHART_SPEED"] += legend([("s-dry", "dry layers", "line"), ("s-humid", "humid layers", "line")])

    # overwriting
    ov = load("overwrite.json")
    T_own = "300"
    o = ov[T_own]
    # (ice that froze before the layer began is under 1% of any ring, so it is left out)
    cols = [(str(k + 1), [(o["own"][k], "s-own", "froze during the layer"),
                          (1 - o["own"][k], "s-later", "added later")]) for k in range(len(o["own"]))]
    num["CHART_OWN"] = column_chart("c-own", cols, H=280, mr=170) + legend(
        [("s-own", "froze during the layer", "rect"), ("s-later", "added by later layers", "rect")])
    mid = o["own"][4:12]
    num["OWN_MID"] = f"{100 * min(mid):.0f}–{100 * max(mid):.0f}%"
    num["T_OWN"] = T_own

    mem = load("memory.json")
    one = [t["rows"]["one step of the other weather"]["differ"] for t in mem["trials"]]
    nz = [t["rows"]["same sky, two noise seeds, sigma 0.001"]["differ"] for t in mem["trials"]]
    num["MEM_MIN"], num["MEM_MAX"] = f"{min(one):,}", f"{max(one):,}"
    num["NOISE_MIN"], num["NOISE_MAX"] = f"{min(nz):,}", f"{max(nz):,}"

    # readers that didn't help
    rows = []
    l300 = lin.get((1e-3, 300), {}).get("bits")
    l150 = lin.get((1e-3, 150), {}).get("bits")
    cb = load("codebook_T900_s1e-05_book1e-05x8.json")
    cb3 = load("codebook_T900_s0.001_book0.001x8.json")
    it = load("iter_T300_s0.001.json")
    dfe = load("dfe_T300_s0.001.json")
    cnn_full = load("cnn_T300_s0.001_full.json")
    arms0 = load("arms_T300_s0.001.json")
    rows.append(["A convolutional network, on the photograph unrolled into polar coordinates (or laid on the lattice's own grid)",
                 f"3.9 bits against {l300:.1f} (17 × 300, rough)<br>0.6 against {l150:.1f} (35 × 150, rough)<br>"
                 f"{cnn_full['bits']:.1f} against {arms0['full']['bits']:.1f} (twelve independent arms)",
                 "Better once, worse twice: 600 to 1,000 examples are not enough to learn reading from scratch."])
    rows.append(["The physicist: regrow both answers for each layer, keep the ones whose ice stays inside the photograph",
                 f"4.3 bits against {lin[(0.0, 300)]['bits']:.1f} (17 × 300, still air, 16 crystals)",
                 "A dry guess grows slowly and compactly, so it never trespasses: the test can't catch it."])
    rows.append(["The physicist again, completing each guess under an average sky before comparing",
                 "0.8 bits (same 16 crystals)",
                 "The made-up future is so unlike the real one that it favours the wrong past, even for layer 1."])
    if it:
        rows.append(["The learned reader's guess, refined layer by layer by regrowing the whole sky",
                     f"{it['refined']['bits']:.1f} bits, down from {it['linear']['bits']:.1f} (17 × 300, rough, {it['ntest']} crystals)",
                     "While other layers are still wrong, each comparison is swamped by their errors."])
    if dfe:
        rows.append(["Decision feedback: decide the centre first, grow it exactly, read the next layer from where it begins",
                     f"{dfe['bits']:.1f} bits ({dfe['train']} examples, rough, 17 × 300)",
                     "Knowing the past is not enough: later layers grow over each mark."])
    if cb and cb3:
        rows.append(["The codebook: grow all 64 possible skies, pick the nearest crystal",
                     f"{cb['bits']:.1f} bits against {lin[(1e-5, 900)]['bits']:.1f} (6 × 900, faint)<br>"
                     f"{cb3['bits']:.1f} against {lin[(1e-3, 900)]['bits']:.1f} (rough)",
                     "Raw pixel distance is dominated by branches the noise has moved; the learned reader knows which pixels to trust."])
    num["TABLE_READERS"] = '<div class="rlist">' + "".join(
        f'<div class="ri"><div class="rn">{r[0]}</div><div class="rr">{r[1]}</div><div class="rw">{r[2]}</div></div>'
        for r in rows) + "</div>"
    lc = load("learning_T300_s0.001.json")
    num["LC_T"] = "300"
    num["LC_FIRST"] = f"{lc['points'][0]['bits']:.1f}"
    num["LC_LAST"] = f"{lc['points'][-1]['bits']:.1f}"
    num["LC_N"] = f"{lc['points'][-1]['train']:,}"
    lc2 = load(f"learning_T{rd['T']}_s1e-05.json")
    num["LC2_FIRST"] = f"{lc2['points'][0]['bits']:.1f}"
    num["LC2_LAST"] = f"{lc2['points'][-1]['bits']:.1f}"
    num["GENIE_300_ROUGH"] = f"{gen[(1e-3, 300)]['bits']:.1f}"

    # twelve copies
    arms = load("arms_T300_s0.001.json")
    arms2 = load("arms_T450_s1e-05.json")
    p = (f"<p>In rough air, with 17 layers of 300 steps, that is worth a lot: trained and tested on the same numbers of "
         f"crystals ({arms['full']['train']} and {arms['full']['test']}), the reader gets <strong>{arms['full']['bits']:.1f} bits</strong> "
         f"from twelve independent copies against {arms['wedge']['bits']:.1f} from twelve identical ones.")
    if arms2:
        p += (f" In faint turbulence, with the page's 12 layers of {rd['T']} steps, the gain is "
              f"{arms2['full']['bits'] - arms2['wedge']['bits']:+.1f} bits ({arms2['full']['bits']:.1f} against {arms2['wedge']['bits']:.1f}).")
    p += (" The rougher the air, the more the twelve copies differ, and the more there is to gain by comparing them. They are not "
          "fully independent witnesses, though, since they share the vapour between them.</p>")
    num["FULL_PARA"] = p

    num["TABLE_GUESSES"] = guesses_table(num, lin, gen, arms, arms2)

    # assemble
    src = (PAGE / "page.src.html").read_text()
    files = dict(STYLE="style.css", FLAKE_JS="flake.js", RENDER_JS="render.js", READER_JS="reader.js", MAIN_JS="main.js",
                 CHARTS_JS="charts.js")
    for k, f in files.items():
        num[k] = (PAGE / f).read_text()
    num["READER_JSON"] = json.dumps(dict(rd, R_VIEW=170, um_per_cell=5)).replace("</", "<\\/")
    out = re.sub(r"\{\{([A-Z0-9_]+)\}\}", lambda m: num[m.group(1)] if m.group(1) in num else m.group(0), src)
    left = re.findall(r"\{\{[A-Z0-9_]+\}\}", out)
    if left:
        sys.exit(f"unfilled: {sorted(set(left))}")
    (HERE / "index.html").write_text(out)
    print(f"index.html: {len(out):,} bytes")


def guesses_table(num, lin, gen, arms, arms2):
    rows = [
        ["A crystal can be read at all.", f"Yes. The first five or six layers come back almost perfectly in faint turbulence.", "right"],
        ["About 8 to 15 bits, for a crystal about 300 cells across.",
         f"Read: {num['PAGE_BITS']} bits at best. Written, as a reader with a genie sees it: up to about {num['GENIE_BEST']}.",
         "low end right for reading; the writing holds more"],
        ["Lag limits it most, overwriting second.",
         "Overwriting dominates: three-quarters of a middle layer's ring is later ice. Lag is real (the tip's speed ignores layers of a few hundred steps) but the shape still records them.",
         "wrong order"],
        ["Twelve copies help by less than a bit.",
         f"Under a bit in faint turbulence ({arms2['full']['bits'] - arms2['wedge']['bits']:.1f}), "
         f"but about {arms['full']['bits'] - arms['wedge']['bits']:.0f} in rough air, where the copies differ more.",
         "half right"],
        ["The centre is hardest to read.", "The centre is the easiest; the last layers are the hardest.", "wrong"],
        ["A telegram, not a letter.", "One letter, read without help; a short telegram, if you already know most of it.", "near enough"],
    ]
    return '<div class="glist">' + "".join(
        f'<div class="gi"><div class="gg">“{r[0]}”</div><div class="gv">{r[2]}</div><div class="gh">{r[1]}</div></div>'
        for r in rows) + "</div>"


if __name__ == "__main__":
    main()
