"""Questions about one tooth, answered with the beam model in tooth.py.

Writes physics/results.json (numbers quoted in NOTES.md and drawn on the page).

1. Partials of a plain tooth (checked against the closed form in the tests).
2. Where does grinding raise the pitch, and where lower it? Crossover per mode.
3. What does lead under the outer half do to the fundamental and the overtones?
4. What reaches the comb when a pin lets go: the share of root force and moment
   in each mode.
"""
import json
import os

import numpy as np

from tooth import BETA_L, Tooth, length_for

HERE = os.path.dirname(os.path.abspath(__file__))
H = 0.5e-3      # tooth thickness, m (plausible for a small movement; not measured)
B = 1.2e-3      # tooth width, m
N = 200


def crossover(s, sens):
    """Positions where the sensitivity changes sign (linear interpolation)."""
    out = []
    for i in range(len(s) - 1):
        if sens[i] == 0 or np.sign(sens[i]) != np.sign(sens[i + 1]):
            t = sens[i] / (sens[i] - sens[i + 1])
            out.append(float(s[i] + t * (s[i + 1] - s[i])))
    return out


def mode_shapes(tooth, k=3, pts=101):
    f, V = tooth.modes(k)
    w = V[0::2, :]                       # displacement DOFs at the n+1 nodes
    x = np.linspace(0, 1, tooth.n + 1)
    xs = np.linspace(0, 1, pts)
    shapes = [np.interp(xs, x, w[:, j] / np.abs(w[:, j]).max()).round(4).tolist() for j in range(k)]
    return xs.round(3).tolist(), shapes


def main():
    res = {}
    L = length_for(523.25, H)                 # a plain C5 tooth
    plain = Tooth(L, B, H, n=N)
    f, _ = plain.modes(4)
    res["plain"] = dict(L_mm=L * 1e3, h_mm=H * 1e3, b_mm=B * 1e3, freqs=f.tolist(),
                        ratios=(f / f[0]).tolist(),
                        analytic=[(b / BETA_L[0]) ** 2 for b in BETA_L],
                        cents_above_2oct=float(1200 * np.log2(f[1] / f[0] / 4)))
    xs, shapes = mode_shapes(plain)
    res["shapes"] = dict(s=xs, w=shapes)

    # 2. grinding map
    sens = [plain.sensitivity(m, k=4) for m in range(3)]
    s = plain.s_mid
    res["grind"] = dict(s=s.round(4).tolist(),
                        sens=[(x * N).round(5).tolist() for x in sens],   # per unit length of tooth
                        crossover=[crossover(s, x) for x in sens])

    # 3. lead under the outer part of a tooth: s from 0.5 to 0.95 (an assumption)
    m_tooth = 7850 * B * H * L
    lead = []
    for frac in np.linspace(0, 3.6, 37):
        t = Tooth(L, B, H, n=N, lead=(0.5, 0.95, frac * m_tooth))
        ff, _ = t.modes(3)
        lead.append(dict(mass_ratio=float(frac), f1_rel=float(ff[0] / f[0]),
                         r2=float(ff[1] / ff[0]), r3=float(ff[2] / ff[0])))
    res["lead"] = lead

    # 4. pluck: release from a static tip push
    p = Tooth(L, B, H, n=N).pluck(k=12)
    res["pluck_plain"] = dict(shear=p["shear"].tolist(), moment=p["moment"].tolist(),
                              tip=(p["tip"] / p["tip"][0]).tolist(),
                              accel=(p["accel_tip"] / p["accel_tip"][0]).tolist())
    pl = Tooth(L, B, H, n=N, lead=(0.5, 0.95, 1.0 * m_tooth)).pluck(k=12)
    res["pluck_lead1"] = dict(freqs_rel=(pl["freqs"] / pl["freqs"][0]).tolist(),
                              shear=pl["shear"].tolist(), moment=pl["moment"].tolist())

    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1)

    # print a summary
    print("plain C5 tooth: L = %.2f mm, ratios %s" % (L * 1e3, np.round(f / f[0], 4)))
    print("  2nd partial is %.1f cents above two octaves" % res["plain"]["cents_above_2oct"])
    for m in range(3):
        print("mode %d crossovers (s = x/L): %s" % (m + 1, np.round(res["grind"]["crossover"][m], 3)))
    for row in lead[::5]:
        print("lead %.1f x tooth mass: f1 x%.3f, r2 %.3f, r3 %.3f" %
              (row["mass_ratio"], row["f1_rel"], row["r2"], row["r3"]))
    print("pluck shear shares  :", np.round(p["shear"][:4], 3))
    print("pluck moment shares :", np.round(p["moment"][:4], 3))
    print("leaded shear shares :", np.round(pl["shear"][:4], 3), "ratios", np.round(pl["freqs"][:4] / pl["freqs"][0], 3))


if __name__ == "__main__":
    main()
