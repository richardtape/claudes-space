"""Gather everything the page needs into page/data.json."""
import json
import os

import numpy as np

from weave import (canonical, components, f, from_string, hangs_together,
                   is_isonemal, isonemal_face_up, layers, minimal_period,
                   reduce_to_period, shafts_needed, symmetries)

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
OUT = os.path.join(HERE, "..", "page", "data.json")


def load(n):
    return open(os.path.join(RES, f"iso{n}.txt")).read().split()[1::2]


def is_twill(D):
    return any(np.array_equal(np.roll(np.roll(D, 1, 1), s, 0), D) for s in (1, -1))


def runs(word):
    """Weaver's twill notation from one row: over/under/over/... starting with
    the longest run of 'over'."""
    n = len(word)
    if all(word) or not any(word):
        return None
    best = None
    for k in range(n):
        w = word[k:] + word[:k]
        if w[0] == 1 and w[-1] == 0:
            r, cur, cnt = [], w[0], 0
            for v in w:
                if v == cur:
                    cnt += 1
                else:
                    r.append(cnt)
                    cur, cnt = v, 1
            r.append(cnt)
            key = (r[0], r)
            if best is None or key > best[0]:
                best = (key, r)
    return "/".join(map(str, best[1]))


def name(D):
    D = reduce_to_period(D)
    n = D.shape[0]
    if n == 2:
        return "plain weave"
    rows = D.sum(1)
    if is_twill(D):
        return runs(list(D[0])) + " twill"
    if (all(rows == 1) or all(rows == n - 1)) and all(D.sum(0) == rows[0]):
        for s in range(2, n - 1):
            if np.array_equal(np.roll(np.roll(D, s, 1), 1, 0), D):
                return f"{n}-end satin"
    if n == 4 and canonical(D) == "0011001111001100":
        return "2/2 hopsack"
    return None


def pattern(idx, n):
    s = ["B"] * n
    for i in idx:
        s[i] = "A"
    s = "".join(s)
    return "alternate" if s in ("ABAB" * n)[: n * 2] and (s == ("AB" * n)[:n] or s == ("BA" * n)[:n]) else "pairs"


def main():
    data = {}

    # Random cloths: chance that an n x n design hangs together.
    data["random"] = [
        {"n": n, "p": f(n, n) / 2 ** (n * n), "count": str(f(n, n))} for n in range(1, 21)
    ]

    # Counts of isonemal designs by order.
    split = json.load(open(os.path.join(RES, "split.json")))
    counts = []
    for n in range(1, 21):
        designs = [from_string(s) for s in load(n)]
        apart = sum(1 for D in designs if not hangs_together(D))
        row = {"n": n, "classes": len(designs), "hang": len(designs) - apart, "apart": apart}
        if str(n) in split:
            row.update({k: split[str(n)][k] for k in ("twills", "satins", "others")})
        counts.append(row)
    data["counts"] = counts
    data["oeis_A005441"] = [None, None, 1, 1, 4, 4, 9, 8, 55, 21, 104, 62, 429, 196, 800, 698, 4674, 2070, 7721, 7154]
    data["hoskins_thomas_apart"] = {"4": 3, "8": 5, "12": 8, "16": 34}

    # Swatch book: every isonemal design of order 2..8.
    book = []
    for n in range(2, 9):
        for s in load(n):
            D = from_string(s)
            book.append({"n": n, "d": s, "hangs": bool(hangs_together(D)), "name": name(D),
                         "shafts": shafts_needed(D)})
    data["book"] = book

    # Catalogue: every isonemal design of order <= 20 that falls apart.
    layer_names = {}
    cat = []
    for n in range(4, 21, 4):
        for s in load(n):
            D = from_string(s)
            if hangs_together(D):
                continue
            L = layers(D)
            top = L[0]
            sub = reduce_to_period(D[np.ix_(top["wefts"], top["warps"])])
            key = canonical(sub)
            if key not in layer_names:
                layer_names[key] = name(sub)
            quarter = any(M in [(0, -1, 1, 0), (0, 1, -1, 0)] and c == 1 for M, t, c in symmetries(D)) if n <= 12 else None
            cat.append({
                "n": n, "d": s,
                "top": {"warps": top["warps"], "wefts": top["wefts"]},
                "interleave": pattern(top["warps"], n),
                "layer": key, "layer_n": sub.shape[0],
                "shafts": shafts_needed(D),
            })
    data["catalogue"] = cat
    data["layers"] = [{"d": k, "n": int(round(len(k) ** 0.5)), "name": v} for k, v in layer_names.items()]

    # Which face-up isonemal cloths of order m exist (all appear as layers, m <= 10).
    faceup = {}
    for m in range(2, 11, 2):
        faceup[m] = sum(1 for s in load(m) if hangs_together(from_string(s)) and isonemal_face_up(from_string(s)))
    data["faceup"] = faceup

    with open(OUT, "w") as fh:
        json.dump(data, fh, separators=(",", ":"))
    print("wrote", OUT, os.path.getsize(OUT), "bytes;", len(book), "swatches,", len(cat), "in catalogue,",
          len(layer_names), "layer kinds")
    from collections import Counter
    print(Counter((c["n"], c["interleave"]) for c in cat))
    print(Counter((v or "unnamed") for v in layer_names.values()))
    print(faceup)


if __name__ == "__main__":
    main()
