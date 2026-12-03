"""Describe each falling-apart isonemal design: its two layers and how they interleave."""
import sys
from collections import Counter
import numpy as np
from weave import *

def pattern(idx_top, n):
    s = ['B'] * n
    for i in idx_top: s[i] = 'A'
    return ''.join(s)

def cyc_min(s):
    """least rotation/reflection, with A/B swap allowed"""
    cands = []
    for t in (s, s[::-1], s.translate(str.maketrans('AB', 'BA')), s[::-1].translate(str.maketrans('AB', 'BA'))):
        for k in range(len(t)):
            cands.append(t[k:] + t[:k])
    return min(cands)

maxn = int(sys.argv[1]) if len(sys.argv) > 1 else 16
for n in range(1, maxn + 1):
    try:
        lines = open(f'results/iso{n}.txt').read().split()[1::2]
    except FileNotFoundError:
        break
    rows = []
    for s in lines:
        D = from_string(s)
        if hangs_together(D):
            continue
        L = layers(D)
        info = []
        for l in L:
            sub = reduce_to_period(D[np.ix_(l['wefts'], l['warps'])]) if len(l['warps']) == len(l['wefts']) else None
            info.append(sub)
        same = info[0] is not None and info[1] is not None and canonical(info[0]) == canonical(info[1])
        lay = info[0]
        rows.append(dict(
            sizes=[(len(l['warps']), len(l['wefts'])) for l in L],
            layer_period=lay.shape[0] if lay is not None else None,
            layer_hangs=[hangs_together(x) for x in info if x is not None],
            layer_iso=[is_isonemal(x) for x in info if x is not None],
            congruent=same,
            warp_pat=cyc_min(pattern(L[0]['warps'], n)),
            weft_pat=cyc_min(pattern(L[0]['wefts'], n)),
            layer=canonical(lay) if lay is not None else None,
        ))
    if not rows:
        continue
    print(f'--- n={n}: {len(rows)} fall apart')
    c = Counter((r['layer_period'], r['layer'], tuple(r['layer_hangs']), tuple(r['layer_iso']), r['congruent']) for r in rows)
    for k, v in sorted(c.items(), key=lambda kv: (kv[0][0] or 0, kv[0][1] or '')):
        print('  layer period', k[0], 'layer', k[1], 'hangs', k[2], 'isonemal', k[3], 'congruent', k[4], 'x', v)
    p = Counter((r['warp_pat'], r['weft_pat']) for r in rows)
    print('  interleavings (warps, wefts):', dict(p))
    print('  sizes:', Counter(tuple(r['sizes']) for r in rows))
