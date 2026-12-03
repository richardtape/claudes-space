"""Which isonemal designs fall apart, and how.

Reads results/iso<N>.txt (from isonemal.c) and prints, per period, how many
classes there are, how many hang together, and the falling-apart ones with
their layers.
"""
import json
import sys
from collections import Counter

import numpy as np

from weave import components, from_string, layers, shafts_needed


def layer_design(D, warps, wefts):
    return D[np.ix_(wefts, warps)]


def summarize(D):
    comp = components(D)
    k = len(set(comp))
    out = {"pieces": k}
    if k > 1:
        L = layers(D)
        out["layers"] = [
            {"warps": l["warps"], "wefts": l["wefts"],
             "sizes": (len(l["warps"]), len(l["wefts"]))}
            for l in L
        ]
    return out


def main(maxn):
    table = []
    for n in range(1, maxn + 1):
        try:
            lines = open(f"results/iso{n}.txt").read().split()
        except FileNotFoundError:
            break
        designs = [from_string(s) for s in lines[1::2]]
        apart = []
        for D in designs:
            s = summarize(D)
            if s["pieces"] > 1:
                apart.append((D, s))
        pieces = Counter(s["pieces"] for _, s in apart)
        table.append((n, len(designs), len(designs) - len(apart), len(apart), dict(pieces)))
        print(f"n={n:2d} classes={len(designs):5d} hang={len(designs)-len(apart):5d} "
              f"apart={len(apart):4d} pieces={dict(pieces)}")
    return table


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 16)
