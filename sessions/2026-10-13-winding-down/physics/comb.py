"""Cut a comb for the tune: one tooth per entry in tune/tune.json's comb.

Design rules (mine, not a maker's):
  * every tooth is 0.50 mm thick and 1.2 mm wide, A4 = 440 Hz, equal temperament;
  * a tooth is as long as its pitch needs, up to 40 mm;
  * below that, the tooth stays 40 mm and gets lead under its outer half
    (s = 0.50..0.95), as much as it takes to pull the pitch down.

For each tooth the beam model gives the partials and the root force of a
pluck, which become the synth parameters on the page. Writes physics/comb.json.
"""
import json
import os

import numpy as np

from tooth import E_STEEL, RHO_LEAD, RHO_STEEL, Tooth, length_for

HERE = os.path.dirname(os.path.abspath(__file__))
TUNE = os.path.join(HERE, "..", "tune", "tune.json")
H, B, LMAX = 0.5e-3, 1.2e-3, 40e-3
LEAD_SPAN = (0.50, 0.95)
N = 120
K = 4                              # partials kept
Q = [600, 450, 350, 300]           # quality factors per mode (chosen, not measured)
T60_CAP = 4.5                      # s


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def design(f):
    L = length_for(f, H)
    if L <= LMAX:
        return Tooth(L, B, H, n=N), 0.0
    # bisect on lead mass (kg) at L = LMAX
    lo, hi = 0.0, 1e-3
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        f1 = Tooth(LMAX, B, H, n=N, lead=(*LEAD_SPAN, mid)).modes(1)[0][0]
        lo, hi = (mid, hi) if f1 > f else (lo, mid)
    m = 0.5 * (lo + hi)
    return Tooth(LMAX, B, H, n=N, lead=(*LEAD_SPAN, m)), m


def main():
    tune = json.load(open(TUNE))
    k_ref = None
    teeth = []
    for t in tune["comb"]:
        f = hz(t["midi"])
        tooth, lead = design(f)
        p = tooth.pluck(k=K)
        freqs = p["freqs"]
        shear = np.abs(p["shear"])
        k_tip = 3 * E_STEEL * B * H**3 / 12 / tooth.L**3
        k_ref = k_ref or k_tip
        t60 = [min(T60_CAP, 6.91 * 2 * q / (2 * np.pi * fr)) for q, fr in zip(Q, freqs)]
        teeth.append(dict(
            name=t["name"], midi=t["midi"], f=f,
            L_mm=round(tooth.L * 1e3, 3), lead_mg=round(lead * 1e6, 2),
            lead_ratio=round(lead / (RHO_STEEL * B * H * tooth.L), 3),
            ratios=[round(x, 4) for x in freqs / freqs[0]],
            freqs=[round(x, 3) for x in freqs],
            amps=[round(x, 4) for x in shear / shear[0]],
            t60=[round(x, 3) for x in t60],
            k_tip=k_tip,
        ))
    # loudness: the same pin lift pushes a short tooth harder (k ~ 1/L^3). A real box is
    # treble-heavy; I soften that to a cube root so the bass still carries.
    ks = np.array([t["k_tip"] for t in teeth])
    for t in teeth:
        t["gain"] = round(float((t["k_tip"] / ks.max()) ** (1 / 3)), 4)
        del t["k_tip"]
    json.dump(dict(h_mm=H * 1e3, b_mm=B * 1e3, Lmax_mm=LMAX * 1e3, lead_span=LEAD_SPAN, Q=Q,
                   rho_lead=RHO_LEAD, teeth=teeth),
              open(os.path.join(HERE, "comb.json"), "w"), indent=1)
    for t in teeth:
        print("%-4s %7.1f Hz  L %5.2f mm  lead %6.1f mg (%4.2fx)  ratios %s  gain %.2f  t60 %s" % (
            t["name"], t["f"], t["L_mm"], t["lead_mg"], t["lead_ratio"], t["ratios"][1:3], t["gain"], t["t60"][:2]))


if __name__ == "__main__":
    main()
