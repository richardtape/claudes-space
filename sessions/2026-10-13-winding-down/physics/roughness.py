"""Sensory roughness of two notes in two timbres: a music-box tooth and a
harmonic plucked string.

Model: Plomp & Levelt's curve as parameterised by Sethares (d* = 0.24,
s1 = 0.0207, s2 = 18.96, b1 = 3.51, b2 = 5.75; amplitudes combined by min).
Roughness is only one ingredient of consonance (the ear's harmonic templates
are another), so this measures what *beats*, not what sounds "nice".

Question: why can music-box combs be tuned with octaves 10-40 cents wide
(Walker, MMD 1997) without anyone minding? Prediction: a tooth has no partial
anywhere near 2x, 3x or 4x its fundamental, so a wide octave has nothing to
beat against.
"""
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def pair(f1, f2, a1, a2):
    fmin = np.minimum(f1, f2)
    s = 0.24 / (0.0207 * fmin + 18.96)
    x = np.abs(f2 - f1) * s
    return np.minimum(a1, a2) * (np.exp(-3.51 * x) - np.exp(-5.75 * x))


def roughness(spec_a, spec_b):
    """Sum over all partial pairs from both notes (within-note pairs included,
    so a single note's own roughness is part of the baseline)."""
    f = np.concatenate([spec_a[0], spec_b[0]])
    a = np.concatenate([spec_a[1], spec_b[1]])
    i, j = np.triu_indices(len(f), 1)
    return float(pair(f[i], f[j], a[i], a[j]).sum())


def note(f0, ratios, amps):
    return (f0 * np.asarray(ratios), np.asarray(amps, float))


def main():
    res = json.load(open(os.path.join(HERE, "results.json")))
    ratios = res["plain"]["ratios"]
    shear = np.abs(res["pluck_plain"]["shear"][:4])
    steel_amps = shear / shear[0]                         # onset: overtones at full strength
    harm_ratios = np.arange(1, 11)
    harm_amps = 1.0 / harm_ratios

    timbres = {
        "steel": (ratios, steel_amps),
        "string": (harm_ratios, harm_amps),
        "sine": ([1.0], [1.0]),
    }
    f0 = 523.25
    cents = np.arange(0, 1301, 2)
    curves = {}
    for name, (r, a) in timbres.items():
        base = roughness(note(f0, r, a), (np.array([]), np.array([])))
        curves[name] = [roughness(note(f0, r, a), note(f0 * 2 ** (c / 1200), r, a)) - base
                        for c in cents]
    # octave stretch: a lower note at C4, C5 and the upper note an octave + x cents above
    stretch = np.arange(-60, 61, 1)
    oct = {}
    for name, (r, a) in timbres.items():
        rows = {}
        for lo in (261.63, 523.25):
            base = roughness(note(lo, r, a), note(2 * lo, r, a))
            rows[str(lo)] = [roughness(note(lo, r, a), note(2 * lo * 2 ** (x / 1200), r, a)) - base
                             for x in stretch]
        oct[name] = rows
    out = dict(f0=f0, cents=cents.tolist(), curves=curves, stretch=stretch.tolist(), octave=oct,
               steel_amps=steel_amps.tolist(), steel_ratios=ratios)
    json.dump(out, open(os.path.join(HERE, "roughness.json"), "w"))

    # summary
    def at(name, c):
        return curves[name][int(c / 2)]
    print("roughness above baseline at C5 (steel / string / sine):")
    for label, c in [("m2", 100), ("M2", 200), ("m3", 300), ("M3", 400), ("P4", 500), ("TT", 600),
                     ("P5", 700), ("m6", 800), ("M6", 900), ("m7", 1000), ("M7", 1100), ("P8", 1200)]:
        print("  %-3s %6.3f  %6.3f  %6.3f" % (label, at("steel", c), at("string", c), at("sine", c)))
    for name in timbres:
        r = oct[name]["523.25"]
        print("%-6s octave +25c adds %.4f, -25c adds %.4f, +10c adds %.4f" %
              (name, r[85], r[35], r[70]))
    # where does steel roughness fall below 5% of its peak, going up from unison?
    st = np.array(curves["steel"])
    pk = st.argmax()
    below = pk + np.argmax(st[pk:] < 0.05 * st[pk])
    print("steel: peak at %d cents, below 5%% of peak from %d cents; max beyond that %.4f (at %d c)" %
          (cents[pk], cents[below], st[below:].max(), cents[below + st[below:].argmax()]))
    sr = np.array(curves["string"])
    print("string: peak %.3f at %d cents" % (sr.max(), cents[sr.argmax()]))


if __name__ == "__main__":
    main()
