"""Core model for woven cloth: designs, the over/under graph, hanging together.

A design is an n x n 0/1 numpy array D with D[y, x] = 1 when warp x (a column,
running vertically) lies on top of weft y (a row) at their crossing. The design
is one period of a doubly periodic cloth, so it wraps round a torus.

Threads are numbered 0..n-1 for warps (columns) and n..2n-1 for wefts (rows).
At every crossing an arrow runs from the upper thread to the lower one. A set
of threads can be lifted off the rest exactly when no arrow enters it from
outside, so the cloth hangs together exactly when the graph is strongly
connected (Clapham's criterion; for a periodic cloth the torus graph suffices,
see NOTES.md for the argument).
"""
from __future__ import annotations

import itertools
from functools import lru_cache
from math import comb

import numpy as np


def arrows(D: np.ndarray) -> list[list[int]]:
    """Adjacency lists: thread -> threads it lies on top of."""
    n_rows, n_cols = D.shape
    out = [[] for _ in range(n_cols + n_rows)]
    for y in range(n_rows):
        for x in range(n_cols):
            if D[y, x]:
                out[x].append(n_cols + y)      # warp x over weft y
            else:
                out[n_cols + y].append(x)      # weft y over warp x
    return out


def components(D: np.ndarray) -> list[int]:
    """Strongly connected component label for every thread (Tarjan, iterative).

    Labels are numbered in reverse topological order of Tarjan's output, then
    renumbered so that component 0 is a top layer (nothing outside it lies on
    it) and labels increase downwards along a topological order.
    """
    adj = arrows(D)
    N = len(adj)
    index = [None] * N
    low = [0] * N
    on = [False] * N
    stack: list[int] = []
    comp = [-1] * N
    counter = 0
    ncomp = 0
    for root in range(N):
        if index[root] is not None:
            continue
        work = [(root, 0)]
        index[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on[root] = True
        while work:
            v, i = work[-1]
            if i < len(adj[v]):
                work[-1] = (v, i + 1)
                w = adj[v][i]
                if index[w] is None:
                    index[w] = low[w] = counter
                    counter += 1
                    stack.append(w)
                    on[w] = True
                    work.append((w, 0))
                elif on[w]:
                    low[v] = min(low[v], index[w])
            else:
                work.pop()
                if work:
                    u = work[-1][0]
                    low[u] = min(low[u], low[v])
                if low[v] == index[v]:
                    while True:
                        w = stack.pop()
                        on[w] = False
                        comp[w] = ncomp
                        if w == v:
                            break
                    ncomp += 1
    # Tarjan emits sinks first; reverse so 0 is a source (a top layer).
    return [ncomp - 1 - c for c in comp]


def hangs_together(D: np.ndarray) -> bool:
    return len(set(components(D))) == 1


def layers(D: np.ndarray) -> list[dict]:
    """The strongly connected pieces, top first, with their warps and wefts."""
    n_rows, n_cols = D.shape
    comp = components(D)
    out = []
    for c in sorted(set(comp)):
        warps = [t for t in range(n_cols) if comp[t] == c]
        wefts = [t - n_cols for t in range(n_cols, n_cols + n_rows) if comp[t] == c]
        out.append({"warps": warps, "wefts": wefts})
    return out


# ---------------------------------------------------------------------------
# Counting labelled designs that hang together.
#
# f(a, b) = number of a x b designs (a warps, b wefts, every warp crossing
# every weft once) whose arrow graph is strongly connected. Every design has
# at least one source component (a top layer). Summing (-1)^(k+1) over the
# non-empty sets of k source components gives 1 for each design, so
#   2^(ab) = sum over sets U that are unions of source components ...
# Source components can't be joined by arrows, and every warp crosses every
# weft, so a set of k >= 2 source components is k lone warps or k lone wefts.
# A lone warp is a source when it lies on every weft (and similarly for
# wefts). A single source component with both kinds of thread is a strongly
# connected sub-design. Arrows from U to the rest are forced; the rest is free.
# ---------------------------------------------------------------------------

@lru_cache(maxsize=None)
def f(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 1 if a + b == 1 else 0  # a single thread with nothing to cross
    total = 2 ** (a * b)
    for a1 in range(1, a + 1):
        for b1 in range(1, b + 1):
            if (a1, b1) == (a, b):
                continue
            total -= comb(a, a1) * comb(b, b1) * f(a1, b1) * 2 ** ((a - a1) * (b - b1))
    for k in range(1, a + 1):
        total -= comb(a, k) * (-1) ** (k + 1) * 2 ** ((a - k) * b)
    for k in range(1, b + 1):
        total -= comb(b, k) * (-1) ** (k + 1) * 2 ** (a * (b - k))
    return total


def brute_count(a: int, b: int) -> int:
    n = 0
    for bits in itertools.product((0, 1), repeat=a * b):
        D = np.array(bits, dtype=np.uint8).reshape(b, a)
        n += hangs_together(D)
    return n


# ---------------------------------------------------------------------------
# Symmetry. A symmetry is (M, t) with M one of the 8 matrices of the square's
# dihedral group acting on (x, y) and t a translation mod n, such that
#     D(M p + t) = D(p) XOR c   for all cells p, for one constant c.
# A swap of axes turns warps into wefts, which reverses the colour; turning
# the cloth over reverses it too. Turning over is always allowed, so every
# (M, t) that maps the design to itself or to its complement is a symmetry
# of the cloth (with the cloth turned over iff c XOR swaps(M) = 1).
# ---------------------------------------------------------------------------

DIHEDRAL = [  # (a, b, c, d): (x, y) -> (a x + b y, c x + d y)
    (1, 0, 0, 1), (-1, 0, 0, 1), (1, 0, 0, -1), (-1, 0, 0, -1),
    (0, 1, 1, 0), (0, -1, 1, 0), (0, 1, -1, 0), (0, -1, -1, 0),
]


def swaps(M) -> bool:
    return M[0] == 0


def transform(D: np.ndarray, M, t) -> np.ndarray:
    """The design E with E(M p + t) = D(p)."""
    n = D.shape[0]
    a, b, c, d = M
    E = np.empty_like(D)
    for y in range(n):
        for x in range(n):
            X = (a * x + b * y + t[0]) % n
            Y = (c * x + d * y + t[1]) % n
            E[Y, X] = D[y, x]
    return E


def symmetries(D: np.ndarray) -> list[tuple]:
    n = D.shape[0]
    out = []
    for M in DIHEDRAL:
        for tx in range(n):
            for ty in range(n):
                E = transform(D, M, (tx, ty))
                if np.array_equal(E, D):
                    out.append((M, (tx, ty), 0))
                elif np.array_equal(E, 1 - D):
                    out.append((M, (tx, ty), 1))
    return out


def line_image(M, t, n, line):
    """Where (M, t) sends a line: ('c', x) is warp x, ('r', y) is weft y."""
    a, b, c, d = M
    kind, k = line
    if not swaps(M):
        if kind == "c":
            return ("c", (a * k + t[0]) % n)
        return ("r", (d * k + t[1]) % n)
    # swapping: (x, y) -> (b y + tx, c x + ty)
    if kind == "c":
        return ("r", (c * k + t[1]) % n)
    return ("c", (b * k + t[0]) % n)


def is_isonemal(D: np.ndarray) -> bool:
    n = D.shape[0]
    lines = [("c", k) for k in range(n)] + [("r", k) for k in range(n)]
    syms = symmetries(D)
    seen = {("c", 0)}
    frontier = [("c", 0)]
    while frontier:
        l = frontier.pop()
        for M, t, _ in syms:
            m = line_image(M, t, n, l)
            if m not in seen:
                seen.add(m)
                frontier.append(m)
    return len(seen) == len(lines)


def all_images(D: np.ndarray):
    """Every design congruent to D as a cloth: isometries, with or without
    complementing (turning over)."""
    n = D.shape[0]
    for M in DIHEDRAL:
        for tx in range(n):
            for ty in range(n):
                E = transform(D, M, (tx, ty))
                yield E
                yield 1 - E


def canonical(D: np.ndarray) -> str:
    return min("".join(map(str, E.flatten())) for E in all_images(D))


def minimal_period(D: np.ndarray) -> int:
    n = D.shape[0]
    for m in range(1, n + 1):
        if n % m:
            continue
        if np.array_equal(np.roll(D, m, axis=0), D) and np.array_equal(np.roll(D, m, axis=1), D):
            return m
    return n


def reduce_to_period(D: np.ndarray) -> np.ndarray:
    m = minimal_period(D)
    return D[:m, :m].copy()


def from_string(s: str) -> np.ndarray:
    n = int(round(len(s) ** 0.5))
    return np.array([int(ch) for ch in s], dtype=np.uint8).reshape(n, n)


def shafts_needed(D: np.ndarray) -> int:
    """Distinct warp columns = shafts on a dobby (lift-plan) loom."""
    return len({tuple(D[:, x]) for x in range(D.shape[1])})


def treadles_needed(D: np.ndarray) -> int:
    """Distinct weft rows = treadles if each pick uses one treadle."""
    return len({tuple(D[y, :]) for y in range(D.shape[0])})


def face_up_symmetries(D: np.ndarray) -> list[tuple]:
    """Symmetries that don't turn the cloth over: colour-preserving ones that
    keep axes, and colour-reversing ones that swap them."""
    return [(M, t, c) for M, t, c in symmetries(D) if c == (1 if swaps(M) else 0)]


def transitive(D: np.ndarray, syms) -> bool:
    n = D.shape[0]
    seen = {("c", 0)}
    frontier = [("c", 0)]
    while frontier:
        l = frontier.pop()
        for M, t, _ in syms:
            m = line_image(M, t, n, l)
            if m not in seen:
                seen.add(m)
                frontier.append(m)
    return len(seen) == 2 * n


def isonemal_face_up(D: np.ndarray) -> bool:
    """Every thread can be carried to every other without turning the cloth over."""
    return transitive(D, face_up_symmetries(D))
