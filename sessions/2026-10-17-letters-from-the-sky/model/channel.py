"""The snow channel: a message becomes a sky, the sky grows a crystal, and the
crystal is photographed.

Writing. Each bit is one layer of air the crystal falls through: 0 is dry
(rho = RHO0) and 1 is humid (rho = RHO1); every other parameter is the base
weather. Each layer lasts long enough for the tip to advance about dr cells, so
symbols sit in rings of roughly equal width. A short "nucleus" layer comes
first so that every message starts on the same small hexagon.

Reading sees only what a photograph would: which sites are ice (a) and how
much ice each holds (c). Never the time a site froze.
"""
import numpy as np

from flake import Flake, WedgeFlake, schedule

BASE = dict(rho=0.635, beta=1.6, alpha=0.4, theta=0.025, kappa=0.0075, mu=0.015, gamma=0.0005)
RHO0, RHO1 = 0.42, 0.65
R = 160          # domain radius
R_NUC = 10       # nucleus radius
R_END = 150      # nominal tip radius at the end of the message


def weather(rho):
    w = dict(BASE)
    w["rho"] = rho
    return w


def SPEED(rho):
    """Tip speed (cells/step) against rho for the base weather, interpolated in log
    from tipspeed.py's table (measured from radius 60 to 120)."""
    tab_r = [0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.80]
    tab_v = [0.0020, 0.0032, 0.0058, 0.0138, 0.0200, 0.0286, 0.0385, 0.0500, 0.0625, 0.1000]
    return float(np.exp(np.interp(rho, tab_r, np.log(tab_v))))


def sky(bits, T, levels=None):
    """The schedule for a message: T steps of each symbol's weather. T is a number
    (every layer the same length) or a dict symbol -> steps."""
    levels = levels or {0: RHO0, 1: RHO1}
    if not isinstance(T, dict):
        T = {s: int(T) for s in levels}
    return np.concatenate([schedule(weather(levels[s]), T[s]) for s in bits]), T


_NUCLEUS = {}


def nucleus(full=False):
    """The shared starting crystal: grown in rho = 0.5 to radius R_NUC, no noise.
    full=True gives the whole lattice (independent noise per site possible);
    otherwise the twelfth-of-a-lattice wedge (noise, if any, is symmetric)."""
    if full not in _NUCLEUS:
        f = (Flake if full else WedgeFlake)(R=R, rho=0.5)
        f.grow(schedule(weather(0.5), 10 ** 5), stop_r=R_NUC)
        _NUCLEUS[full] = f
    return _NUCLEUS[full].copy()


def grow(bits, T, sigma=0.0, seed=1, levels=None, full=False):
    f = nucleus(full)
    f.sigma = sigma
    f.rng.value = seed & 0xFFFFFFFF or 1
    sched, T = sky(bits, T, levels)
    f.grow(sched, stop_r=R - 4)
    f.T = T
    return f


# --- the photograph, folded over the twelve symmetries ---------------------

_WEDGE = {}


def wedge(L):
    """For an L x L axial grid: canonical-wedge id of every site (-1 outside the disc)."""
    if L in _WEDGE:
        return _WEDGE[L]
    h = L // 2
    r, q = np.mgrid[0:L, 0:L]
    x, z = q - h, r - h
    y = -x - z
    v = np.stack([x, y, z], -1)
    s1 = -np.sort(-v, -1).reshape(-1, 3)  # v sorted descending
    s2 = -np.sort(v, -1).reshape(-1, 3)   # -v sorted descending
    # canonical image: the lexicographically larger of the two
    better2 = np.zeros(len(s1), bool)
    decided = np.zeros(len(s1), bool)
    for k in range(3):
        gt = (s2[:, k] > s1[:, k]) & ~decided
        lt = (s2[:, k] < s1[:, k]) & ~decided
        better2 |= gt
        decided |= gt | lt
    s1f, s2f = s1, s2
    canon = np.where(better2[:, None], s2f, s1f)
    dist2 = (x * x + x * z + z * z).reshape(-1)
    inside = dist2 <= R_END * R_END + 2 * R_END  # a little beyond the nominal end
    keys = canon[:, 0] * 100003 + canon[:, 1]
    uk, inv = np.unique(keys[inside], return_inverse=True)
    ids = np.full(L * L, -1)
    ids[inside] = inv
    # representative coordinates of each wedge cell (for drawing and radius)
    rep = np.zeros((len(uk), 3), int)
    rep[inv] = canon[inside]
    _WEDGE[L] = (ids, len(uk), rep)
    return _WEDGE[L]


def _folded(f):
    """Per wedge cell (inside the photo's radius): share of the 12 images that are ice,
    and their mean ice mass."""
    if isinstance(f, WedgeFlake):
        keep = f.tb["dist2"] <= R_END * R_END + 2 * R_END
        return f.a[:-1][keep].astype(float), (f.c * f.a)[:-1][keep]
    ids, n, rep = wedge(f.L)
    m = ids >= 0
    cnt = np.bincount(ids[m], minlength=n)
    a = np.bincount(ids[m], weights=f.a[m].astype(float), minlength=n) / cnt
    c = np.bincount(ids[m], weights=(f.c * f.a)[m], minlength=n) / cnt
    return a, c


def photo(f):
    """Features a reader may use: per wedge cell, the share of the 12 images that are ice,
    and their mean ice mass."""
    a, c = _folded(f)
    return np.concatenate([a, c]).astype(np.float32)


_POLAR = {}


def photo_polar(f, nu=150, nth=16):
    """The folded photo resampled on (u, angle): u = radius / the crystal's own outer
    radius, angle across the 30-degree wedge. Lets a reader line up rings whose
    radius drifts from crystal to crystal. Returns ice share and mean ice mass
    per bin, and the outer radius (nu*nth*2 + 1 features)."""
    L = 2 * int(np.ceil(2 * R / np.sqrt(3))) + 5
    ids, n, rep = wedge(L)
    if L not in _POLAR:
        x, y, z = rep[:, 0], rep[:, 1], rep[:, 2]
        # back to axial (q, r) = (x, z) and to the plane
        X = x + 0.5 * z
        Y = np.sqrt(3) / 2 * z
        rad = np.hypot(X, Y)
        ang = np.arctan2(np.abs(Y), np.abs(X))
        ang = np.minimum(ang, np.pi / 3 - ang)  # fold to [0, 30 deg]
        _POLAR[L] = (rad, ang)
    rad, ang = _POLAR[L]
    a, c = _folded(f)
    rout = max(rad[a > 0].max(), 1.0)
    u = np.clip((rad / rout * nu).astype(int), 0, nu)
    t = np.clip((ang / (np.pi / 6) * nth).astype(int), 0, nth - 1)
    keep = u < nu
    bins = (u * nth + t)[keep]
    w = np.bincount(bins, minlength=nu * nth)
    pa = np.bincount(bins, weights=a[keep], minlength=nu * nth) / np.maximum(w, 1)
    pc = np.bincount(bins, weights=c[keep], minlength=nu * nth) / np.maximum(w, 1)
    return np.concatenate([pa, pc, [rout]]).astype(np.float32)
