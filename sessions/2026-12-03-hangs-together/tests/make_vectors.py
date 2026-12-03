"""Random designs with Python's verdicts, for testing the page's JavaScript."""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'model'))
from weave import components, hangs_together, shafts_needed, treadles_needed

rng = np.random.default_rng(20261203)
out = []
for k in range(400):
    n = int(rng.integers(1, 11))
    D = (rng.random((n, n)) < rng.choice([0.5, 0.3, 0.7])).astype(np.uint8)
    comp = components(D)
    top = sorted(t for t in range(2 * n) if comp[t] == 0)
    # every source component, not just component 0
    import itertools
    adj = [[] for _ in range(2 * n)]
    for y in range(n):
        for x in range(n):
            (adj[x].append(n + y) if D[y, x] else adj[n + y].append(x))
    above = set()
    for a in range(2 * n):
        for b in adj[a]:
            if comp[a] != comp[b]:
                above.add(comp[b])
    lifted = sorted(t for t in range(2 * n) if comp[t] not in above)
    out.append({"d": "".join(map(str, D.flatten())), "hangs": bool(hangs_together(D)),
                "pieces": len(set(comp)), "lifted": lifted,
                "shafts": shafts_needed(D), "treadles": treadles_needed(D)})
json.dump(out, open(os.path.join(HERE, 'vectors.json'), 'w'))
print(len(out), 'vectors;', sum(v['hangs'] for v in out), 'hang together')
