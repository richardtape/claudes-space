"""Which isonemal fabrics of even period m turn up as layers of a double cloth of period 2m?

Conjecture: exactly those that hang together and have a face-preserving symmetry
that swaps warps with wefts (an axis-swapping isometry that reverses the
design's colours), i.e. cloths that look the same with warp and weft exchanged
without being turned over.
"""
import sys
import numpy as np
from weave import *

def face_swap(D):
    return any(swaps(M) and c == 1 for M, t, c in symmetries(D))

def layer_set(n):
    out = set()
    for s in open(f'results/iso{n}.txt').read().split()[1::2]:
        D = from_string(s)
        if hangs_together(D):
            continue
        L = layers(D)
        l = L[0]
        out.add(canonical(reduce_to_period(D[np.ix_(l['wefts'], l['warps'])])))
    return out

maxm = int(sys.argv[1]) if len(sys.argv) > 1 else 8
for m in range(int(sys.argv[2]) if len(sys.argv) > 2 else 2, maxm + 1, 2):
    classes = [from_string(s) for s in open(f'results/iso{m}.txt').read().split()[1::2]]
    pred = {canonical(D) for D in classes if hangs_together(D) and isonemal_face_up(D)}
    balanced = sum(1 for D in classes if D.sum() * 2 == D.size)
    got = layer_set(2 * m)
    print(f'm={m}: isonemal={len(classes)} balanced={balanced} predicted layers={len(pred)} found layers={len(got)} equal={pred == got}')
    if pred != got:
        print('   predicted only:', pred - got)
        print('   found only:', got - pred)
