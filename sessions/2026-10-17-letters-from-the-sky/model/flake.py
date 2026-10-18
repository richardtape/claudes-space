"""Python side of the snow-crystal model: a thin ctypes wrapper round flake.c.

    f = Flake(R=200)
    f.grow(schedule(WEATHER["plate"], 4000))
    f.a, f.c, f.tatt     # crystal mask, ice mass, time of attachment
"""
import ctypes
import pathlib
import subprocess

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
LIB = HERE / "libflake.dylib"
SRC = HERE / "flake.c"
if not LIB.exists() or LIB.stat().st_mtime < SRC.stat().st_mtime:
    subprocess.check_call(["cc", "-O3", "-ffp-contract=off", "-shared", "-o", str(LIB), str(SRC)])
_lib = ctypes.CDLL(str(LIB))

P = ctypes.POINTER
u8 = np.ctypeslib.ndpointer(np.uint8, flags="C")
f64 = np.ctypeslib.ndpointer(np.float64, flags="C")
i32 = np.ctypeslib.ndpointer(np.int32, flags="C")
_lib.classify.argtypes = [ctypes.c_int, ctypes.c_double, u8, u8]
_lib.run.argtypes = [ctypes.c_int, ctypes.c_double, u8, f64, f64, f64, i32, u8, u8, f64, f64,
                     ctypes.c_int, ctypes.c_int, ctypes.c_double, P(ctypes.c_uint32), ctypes.c_int,
                     ctypes.c_double, ctypes.c_double, f64]
_lib.run.restype = ctypes.c_int

KEYS = ("rho", "beta", "alpha", "theta", "kappa", "mu", "gamma")
SQ3 = np.sqrt(3) / 2


def Q(x):
    """The model's mass grid, 2^-40, as in flake.c."""
    return np.floor(np.asarray(x, float) * 2.0 ** 40 + 0.5) / 2.0 ** 40


def schedule(weather, steps):
    """steps copies of one weather (a dict of the seven parameters)."""
    return np.tile(np.array([weather[k] for k in KEYS], float), (steps, 1))


class Flake:
    def __init__(self, R=200, rho=0.5, sigma=0.0, seed=1, rescale=True):
        self.R = R
        # a disc of radius R reaches 2R/sqrt(3) along the axial directions
        self.L = L = 2 * int(np.ceil(2 * R / np.sqrt(3))) + 5
        self.h = L // 2
        self.a = np.zeros(L * L, np.uint8)
        self.b = np.zeros(L * L)
        self.c = np.zeros(L * L)
        self.d = np.full(L * L, float(Q(rho)))
        self.tatt = np.full(L * L, -1, np.int32)
        self.kind = np.zeros(L * L, np.uint8)
        self.scratch = np.zeros(L * L)
        self.nc = np.zeros(L * L, np.uint8)
        o = self.h * L + self.h
        self.a[o], self.c[o], self.d[o], self.tatt[o] = 1, 1.0, 0.0, 0
        _lib.classify(L, float(R), self.a, self.kind)
        self.d[self.kind == 2] = Q(rho)
        self.sigma = sigma
        self.rng = ctypes.c_uint32(seed or 1)
        self.rescale = rescale
        self.t = 0
        self.rho = float(rho)  # far field now
        self.tip = np.zeros(0)

    def grow(self, sched, stop_r=None):
        sched = np.ascontiguousarray(sched, float)
        n = len(sched)
        tip = np.zeros(n)
        stop = float(stop_r if stop_r is not None else self.R - 3)
        k = _lib.run(self.L, float(self.R), self.a, self.b, self.c, self.d, self.tatt, self.kind,
                     self.nc, self.scratch, sched, n, self.t, float(self.sigma), ctypes.byref(self.rng),
                     int(self.rescale), self.rho, stop, tip)
        if k:
            self.rho = float(sched[k - 1, 0])
        self.t += k
        self.tip = np.concatenate([self.tip, tip[:k]])
        return k

    def copy(self):
        g = Flake.__new__(Flake)
        g.__dict__.update(self.__dict__)
        for k in ("a", "b", "c", "d", "tatt", "kind", "nc", "scratch", "tip"):
            setattr(g, k, getattr(self, k).copy())
        g.rng = ctypes.c_uint32(self.rng.value)
        return g

    def grid(self, name):
        return getattr(self, name).reshape(self.L, self.L)

    def xy(self):
        """Euclidean coordinates of every site (centre at 0)."""
        r, q = np.mgrid[0:self.L, 0:self.L]
        return (q - self.h) + 0.5 * (r - self.h), SQ3 * (r - self.h)

    def radius(self):
        x, y = self.xy()
        m = self.grid("a") > 0
        return float(np.sqrt((x[m] ** 2 + y[m] ** 2).max()))


_lib.run_wedge.argtypes = [ctypes.c_int, i32, f64, u8, f64, f64, f64, f64, i32, u8, u8, f64, ctypes.c_int,
                           ctypes.c_int, ctypes.c_double, P(ctypes.c_uint32), ctypes.c_int, ctypes.c_double,
                           ctypes.c_double, f64]
_lib.run_wedge.restype = ctypes.c_int

_TABLES = {}


def canon(x, z):
    """Canonical image of axial points (arrays) under the lattice's 12 symmetries, as
    cube coordinates sorted the same way as page/flake.js."""
    v = np.stack([x, -x - z, z], -1)
    s1 = -np.sort(-v, -1)
    s2 = -np.sort(v, -1)
    better2 = np.zeros(s1.shape[:-1], bool)
    decided = np.zeros(s1.shape[:-1], bool)
    for k in range(3):
        gt = (s2[..., k] > s1[..., k]) & ~decided
        lt = (s2[..., k] < s1[..., k]) & ~decided
        better2 |= gt
        decided |= gt | lt
    return np.where(better2[..., None], s2, s1)


def tables(R):
    """Wedge sites for a disc of radius R: representatives (axial x, z), neighbour
    table (n = sky), squared radius and orbit size. Sites are ordered by canonical key."""
    if R in _TABLES:
        return _TABLES[R]
    ext = int(np.ceil(2 * R / np.sqrt(3))) + 2
    z, x = np.mgrid[-ext:ext + 1, -ext:ext + 1]
    x, z = x.ravel(), z.ravel()
    inside = x * x + x * z + z * z <= R * R
    x, z = x[inside], z[inside]
    cv = canon(x, z)
    key = cv[:, 0] * 100003 + cv[:, 1]
    uk, first, orbit = np.unique(key, return_index=True, return_counts=True)
    rep = np.stack([cv[first, 0], cv[first, 2]], 1)  # axial (x, z) of the canonical image
    n = len(uk)
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1)]
    nbr = np.full((n, 6), n, np.int32)
    for k, (dq, dr) in enumerate(dirs):
        qx, qz = rep[:, 0] + dq, rep[:, 1] + dr
        ins = qx * qx + qx * qz + qz * qz <= R * R
        cn = canon(qx, qz)
        kk = cn[:, 0] * 100003 + cn[:, 1]
        idx = np.searchsorted(uk, kk)
        nbr[ins, k] = idx[ins]
    dist2 = (rep[:, 0] ** 2 + rep[:, 0] * rep[:, 1] + rep[:, 1] ** 2).astype(float)
    _TABLES[R] = dict(n=n, rep=rep, nbr=np.ascontiguousarray(nbr.ravel()), dist2=dist2, orbit=orbit, key=uk)
    return _TABLES[R]


class WedgeFlake:
    """Flake on one twelfth of the lattice (symmetric noise only). Same interface."""

    def __init__(self, R=200, rho=0.5, sigma=0.0, seed=1, rescale=True):
        tb = tables(R)
        n = tb["n"]
        self.R, self.n, self.tb = R, n, tb
        self.a = np.zeros(n + 1, np.uint8)
        self.b = np.zeros(n + 1)
        self.c = np.zeros(n + 1)
        self.d = np.full(n + 1, float(Q(rho)))
        self.nd = np.zeros(n + 1)
        self.tatt = np.full(n + 1, -1, np.int32)
        self.kind = np.ones(n + 1, np.uint8)
        self.kind[n] = 2
        self.nc = np.zeros(n + 1, np.uint8)
        o = int(np.nonzero(tb["dist2"] == 0)[0][0])
        self.a[o], self.c[o], self.d[o], self.tatt[o], self.kind[o] = 1, 1.0, 0.0, 0, 0
        self.sigma = sigma
        self.rng = ctypes.c_uint32(seed or 1)
        self.rescale = rescale
        self.t = 0
        self.rho = float(rho)
        self.tip = np.zeros(0)

    def grow(self, sched, stop_r=None):
        sched = np.ascontiguousarray(sched, float)
        k0 = len(sched)
        tip = np.zeros(k0)
        stop = float(stop_r if stop_r is not None else self.R - 3)
        tb = self.tb
        k = _lib.run_wedge(self.n, tb["nbr"], tb["dist2"], self.a, self.b, self.c, self.d, self.nd, self.tatt,
                           self.kind, self.nc, sched, k0, self.t, float(self.sigma), ctypes.byref(self.rng),
                           int(self.rescale), self.rho, stop, tip)
        if k:
            self.rho = float(sched[k - 1, 0])
        self.t += k
        self.tip = np.concatenate([self.tip, tip[:k]])
        return k

    def copy(self):
        g = WedgeFlake.__new__(WedgeFlake)
        g.__dict__.update(self.__dict__)
        for k in ("a", "b", "c", "d", "nd", "tatt", "kind", "nc", "tip"):
            setattr(g, k, getattr(self, k).copy())
        g.rng = ctypes.c_uint32(self.rng.value)
        return g

    def radius(self):
        m = self.a[:-1] > 0
        return float(np.sqrt(self.tb["dist2"][m].max()))

    def unfold(self, name="a"):
        """A wedge field spread back over the full L x L axial grid, as a Flake would hold it."""
        R = self.R
        L = 2 * int(np.ceil(2 * R / np.sqrt(3))) + 5
        h = L // 2
        z, x = np.mgrid[0:L, 0:L]
        x, z = (x - h).ravel(), (z - h).ravel()
        out = np.zeros(L * L, getattr(self, name).dtype)
        inside = x * x + x * z + z * z <= R * R
        cv = canon(x[inside], z[inside])
        idx = np.searchsorted(self.tb["key"], cv[:, 0] * 100003 + cv[:, 1])
        out[inside] = getattr(self, name)[idx]
        return out
