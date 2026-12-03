"""Split isonemal fabrics into twills, satins and others, as OEIS A005441 does:
a(n) = A000046(n) twills + A193140(n) satins + A262589(n) others.
Also computes A000046 (primitive binary necklaces up to rotation, reversal and
complement) by brute force, independently of the fabric search."""
import json
import sys
import numpy as np
from weave import *

A005441 = dict(zip(range(2, 20), [1, 1, 4, 4, 9, 8, 55, 21, 104, 62, 429, 196, 800, 698, 4674, 2070, 7721, 7154]))
A262589 = dict(zip(range(2, 20), [0, 0, 2, 0, 4, 0, 40, 0, 64, 0, 316, 6, 448, 90, 3529, 14, 3836, 0]))
A193140 = dict(zip(range(2, 21), [0, 0, 0, 1, 0, 0, 1, 0, 1, 0, 1, 1, 0, 1, 1, 1, 0, 0, 1]))

def necklaces(n):
    mask = (1 << n) - 1
    seen = bytearray(1 << n)
    count = 0
    for w in range(1 << n):
        if seen[w]:
            continue
        orbit = set()
        for v in (w, int(format(w, f'0{n}b')[::-1], 2)):
            for c in (v, v ^ mask):
                u = c
                for _ in range(n):
                    orbit.add(u)
                    u = ((u << 1) | (u >> (n - 1))) & mask
        for u in orbit:
            seen[u] = 1
        # primitive: rotation orbit of w has size n
        u, rots = w, set()
        for _ in range(n):
            rots.add(u)
            u = ((u << 1) | (u >> (n - 1))) & mask
        if len(rots) == n:
            count += 1
    return count

def is_twill(D):
    n = D.shape[0]
    return any(np.array_equal(np.roll(np.roll(D, 1, 1), s, 0), D) for s in (1, -1))

def is_satin(D):
    rows = D.sum(1)
    cols = D.sum(0)
    n = D.shape[0]
    one = (all(rows == 1) and all(cols == 1)) or (all(rows == n - 1) and all(cols == n - 1))
    regular = any(np.array_equal(np.roll(np.roll(D, s, 1), 1, 0), D) for s in range(n))
    return one and regular and not is_twill(D)

out = {}
for n in range(2, int(sys.argv[1]) + 1):
    tw = sa = ot = 0
    for s in open(f'results/iso{n}.txt').read().split()[1::2]:
        D = from_string(s)
        if not hangs_together(D):
            continue
        if is_twill(D): tw += 1
        elif is_satin(D): sa += 1
        else: ot += 1
    neck = necklaces(n)
    flags = []
    if n in A005441: flags.append('total ' + ('ok' if tw + sa + ot == A005441[n] else f'MISMATCH {A005441[n]}'))
    if n in A262589: flags.append('others ' + ('ok' if ot == A262589[n] else f'MISMATCH {A262589[n]}'))
    if n in A193140: flags.append('satins ' + ('ok' if sa == A193140[n] else f'MISMATCH {A193140[n]}'))
    flags.append('twills=necklaces ' + ('ok' if tw == neck else f'MISMATCH {neck}'))
    print(n, 'twills', tw, 'satins', sa, 'others', ot, 'total', tw + sa + ot, ' '.join(flags))
    out[n] = dict(twills=tw, satins=sa, others=ot, total=tw + sa + ot, necklaces=neck)
json.dump(out, open('results/split.json', 'w'), indent=1)
