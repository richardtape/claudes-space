"""A tide-predicting machine in numpy.

h(t) = sum_i f_i H_i cos(V_i(t) + u_i - kappa_i)

H, kappa: a station's harmonic constants (NOAA's amplitude and phase_GMT).
V:        the equilibrium argument, a whole-number mix of five astronomical angles
          plus the hour angle of the mean sun (Schureman 1958, Table 2).
f, u:     node factor and node correction, slow functions of the moon's node N
          (period 18.61 years).

All formulas below are written from memory of Schureman's Manual (Special
Publication 98) and were then checked against NOAA's own predictions; see
tests/test_against_noaa.py and model/check.py for how close they come.
"""
import numpy as np

D2R = np.pi / 180.0
R2D = 180.0 / np.pi

# ---------------------------------------------------------------- astronomy

J2000 = np.datetime64("2000-01-01T12:00:00")


def centuries(t):
    """Julian centuries from J2000.0 (UT; Delta-T ignored, worth ~0.02 deg of M2)."""
    days = (np.asarray(t, dtype="datetime64[s]") - J2000) / np.timedelta64(1, "D")
    return days / 36525.0


def astro(t):
    """Mean longitudes (degrees) and the mean-sun hour angle T at UT times t."""
    c = centuries(t)
    s = 218.3164477 + 481267.88123421 * c - 0.0015786 * c * c   # moon
    h = 280.46646 + 36000.76983 * c + 0.0003032 * c * c         # sun
    p = 83.3532465 + 4069.0137287 * c - 0.0103200 * c * c      # lunar perigee
    N = 125.04452 - 1934.136261 * c + 0.0020708 * c * c        # lunar ascending node
    p1 = 282.93735 + 1.71946 * c + 0.00046 * c * c             # solar perigee
    tt = np.asarray(t, dtype="datetime64[s]")
    hours = (tt - tt.astype("datetime64[D]")) / np.timedelta64(1, "h")
    T = 180.0 + 15.0 * hours
    return dict(T=T, s=s, h=h, p=p, N=N, p1=p1)


# rates in degrees per mean solar hour, from the polynomials above
RATE = dict(T=15.0, s=481267.88123421 / 876600.0, h=36000.76983 / 876600.0,
            p=4069.0137287 / 876600.0, N=-1934.136261 / 876600.0,
            p1=1.71946 / 876600.0)

OMEGA = 23.452 * D2R  # obliquity used by Schureman
INCL = 5.145 * D2R    # inclination of the moon's orbit to the ecliptic


def node_terms(N, p):
    """Schureman's I, nu, xi, nu', 2nu'' and P (degrees) from N and p."""
    N = np.asarray(N, float) * D2R
    cosI = np.cos(INCL) * np.cos(OMEGA) - np.sin(INCL) * np.sin(OMEGA) * np.cos(N)
    I = np.arccos(cosI)
    half = N / 2
    A = np.arctan2(np.cos((OMEGA - INCL) / 2) / np.cos((OMEGA + INCL) / 2) * np.sin(half), np.cos(half))
    B = np.arctan2(np.sin((OMEGA - INCL) / 2) / np.sin((OMEGA + INCL) / 2) * np.sin(half), np.cos(half))
    nu = A - B
    xi = N - (A + B)
    xi = (xi + np.pi) % (2 * np.pi) - np.pi
    nup = np.arctan2(np.sin(2 * I) * np.sin(nu), np.sin(2 * I) * np.cos(nu) + 0.3347)
    nupp2 = np.arctan2(np.sin(I) ** 2 * np.sin(2 * nu), np.sin(I) ** 2 * np.cos(2 * nu) + 0.0727)
    P = np.asarray(p, float) * D2R - xi
    return dict(I=I, nu=nu, xi=xi, nup=nup, nupp2=nupp2, P=P)


def f_terms(n):
    """Node factors f (Schureman's formula numbers in brackets)."""
    I, nu, P = n["I"], n["nu"], n["P"]
    f = {}
    f["Mm"] = (2 / 3 - np.sin(I) ** 2) / 0.5021                       # 73
    f["Mf"] = np.sin(I) ** 2 / 0.1578                                 # 74
    f["O1"] = np.sin(I) * np.cos(I / 2) ** 2 / 0.3800                 # 75
    f["J1"] = np.sin(2 * I) / 0.7214                                  # 76
    f["OO1"] = np.sin(I) * np.sin(I / 2) ** 2 / 0.0164                # 77
    f["M2"] = np.cos(I / 2) ** 4 / 0.9154                             # 78
    f["M3"] = np.cos(I / 2) ** 6 / 0.8758                             # 149
    f["K1"] = np.sqrt(0.8965 * np.sin(2 * I) ** 2 + 0.6001 * np.sin(2 * I) * np.cos(nu) + 0.1006)  # 227
    f["K2"] = np.sqrt(19.0444 * np.sin(I) ** 4 + 2.7702 * np.sin(I) ** 2 * np.cos(2 * nu) + 0.0981)  # 235
    t2 = np.tan(I / 2) ** 2
    f["L2"] = f["M2"] * np.sqrt(1 - 12 * t2 * np.cos(2 * P) + 36 * t2 * t2)  # 215
    # 206 with Schureman's 1/Qa (197). I first remembered the middle term's factor as
    # cos(I/2)^-2; cos(I/2)^-1/2 (as pytides transcribes it) fits NOAA's predictions
    # twice as well (Seattle: 0.38 mm rms against 0.69), so that is what is used.
    c = np.cos(I / 2)
    f["M1"] = f["O1"] * np.sqrt(0.25 + 1.5 * np.cos(I) * np.cos(2 * P) * c ** -0.5
                                + 2.25 * np.cos(I) ** 2 * c ** -4)
    return f


def u_terms(n):
    """Node corrections u (degrees) that the table below refers to by key."""
    I, nu, xi, nup, nupp2, P = (n[k] for k in ("I", "nu", "xi", "nup", "nupp2", "P"))
    R = np.arctan2(np.sin(2 * P), np.cos(I / 2) ** 2 / np.sin(I / 2) ** 2 / 6 - np.cos(2 * P))
    Q = np.arctan2((5 * np.cos(I) - 1) * np.sin(P), (7 * np.cos(I) + 1) * np.cos(P))
    d = dict(xi=xi * R2D, nu=nu * R2D, nup=nup * R2D, nupp2=nupp2 * R2D,
             R=R * R2D, Q=Q * R2D)
    return d


# --------------------------------------------------------------- the table
# name: (coefficients of T, s, h, p, p1, constant degrees),
#       u as {term: multiplier}, f as {factor: power}
C = {}


def con(name, T, s, h, p, p1, c, u=None, f=None):
    C[name] = dict(v=(T, s, h, p, p1, c), u=u or {}, f=f or {})


M2u = {"xi": 2, "nu": -2}
O1u = {"xi": 2, "nu": -1}
con("M2", 2, -2, 2, 0, 0, 0, M2u, {"M2": 1})
con("S2", 2, 0, 0, 0, 0, 0)
con("N2", 2, -3, 2, 1, 0, 0, M2u, {"M2": 1})
con("K1", 1, 0, 1, 0, 0, -90, {"nup": -1}, {"K1": 1})
con("M4", 4, -4, 4, 0, 0, 0, {"xi": 4, "nu": -4}, {"M2": 2})
con("O1", 1, -2, 1, 0, 0, 90, O1u, {"O1": 1})
con("M6", 6, -6, 6, 0, 0, 0, {"xi": 6, "nu": -6}, {"M2": 3})
con("MK3", 3, -2, 3, 0, 0, -90, {"xi": 2, "nu": -2, "nup": -1}, {"M2": 1, "K1": 1})
con("S4", 4, 0, 0, 0, 0, 0)
con("MN4", 4, -5, 4, 1, 0, 0, {"xi": 4, "nu": -4}, {"M2": 2})
con("NU2", 2, -3, 4, -1, 0, 0, M2u, {"M2": 1})
con("S6", 6, 0, 0, 0, 0, 0)
con("MU2", 2, -4, 4, 0, 0, 0, M2u, {"M2": 1})
con("2N2", 2, -4, 2, 2, 0, 0, M2u, {"M2": 1})
con("OO1", 1, 2, 1, 0, 0, -90, {"xi": -2, "nu": -1}, {"OO1": 1})
con("LAM2", 2, -1, 0, 1, 0, 180, M2u, {"M2": 1})
con("S1", 1, 0, 0, 0, 0, 0)
# M1: NOAA lists the speed of T - s + h + p, but its predictions use Schureman's
# combined M1 (argument T - s + h - 90, u = xi - nu + Q, f from formula 206), with
# V0 taken at the start of the year. Found by fitting NOAA's predictions (model/diagnose.py).
con("M1", 1, -1, 1, 0, 0, -90, {"xi": 1, "nu": -1, "Q": 1}, {"M1": 1})
C["M1"]["extra_speed"] = "p"   # NOAA's listed speed 14.4966939 deg/h includes the perigee
con("J1", 1, 1, 1, -1, 0, -90, {"nu": -1}, {"J1": 1})
con("MM", 0, 1, 0, -1, 0, 0, {}, {"Mm": 1})
con("SSA", 0, 0, 2, 0, 0, 0)
con("SA", 0, 0, 1, 0, 0, 0)
con("MSF", 0, 2, -2, 0, 0, 0, {"xi": -2, "nu": 2}, {"M2": 1})   # NOAA: S2 - M2, not Schureman's lunar MSf
con("MF", 0, 2, 0, 0, 0, 0, {"xi": -2}, {"Mf": 1})
con("RHO", 1, -3, 3, -1, 0, 90, O1u, {"O1": 1})
con("Q1", 1, -3, 1, 1, 0, 90, O1u, {"O1": 1})
con("T2", 2, 0, -1, 0, 1, 0)
con("R2", 2, 0, 1, 0, -1, 180)
con("2Q1", 1, -4, 1, 2, 0, 90, O1u, {"O1": 1})
con("P1", 1, 0, -1, 0, 0, 90)
con("2SM2", 2, 2, -2, 0, 0, 0, {"xi": -2, "nu": 2}, {"M2": 1})
con("M3", 3, -3, 3, 0, 0, 0, {"xi": 3, "nu": -3}, {"M3": 1})
con("L2", 2, -1, 2, -1, 0, 180, {"xi": 2, "nu": -2, "R": -1}, {"L2": 1})
con("2MK3", 3, -4, 3, 0, 0, 90, {"xi": 4, "nu": -4, "nup": 1}, {"M2": 2, "K1": 1})
con("K2", 2, 0, 2, 0, 0, 0, {"nupp2": -1}, {"K2": 1})
con("M8", 8, -8, 8, 0, 0, 0, {"xi": 8, "nu": -8}, {"M2": 4})
con("MS4", 4, -2, 2, 0, 0, 0, M2u, {"M2": 1})

NAMES = list(C)

# Astronomical diurnals that appear only in NOAA's longer lists (Anchorage).
con("SIGMA1", 1, -4, 3, 0, 0, 90, {"xi": 4, "nu": -2}, {"O1": 2})   # NOAA: 2O1 - P1
con("CHI1", 1, -1, 3, -1, 0, -90, {"nu": -1}, {"J1": 1})
con("THETA1", 1, 1, -1, 1, 0, -90, {"nu": -1}, {"J1": 1})

# Compound (shallow-water) constituents as sums of the basic ones above.
# Names follow the usual rule: members are added until their species exceeds
# the final number, the rest subtracted. Every speed checked against NOAA's.
COMPOUND = {
    "MP1": {"M2": 1, "P1": -1}, "2PO1": {"P1": 2, "O1": -1}, "SO1": {"S2": 1, "O1": -1},
    "TK1": {"T2": 1, "K1": -1}, "RP1": {"R2": 1, "P1": -1, "_180": 1}, "KP1": {"K2": 1, "P1": -1},
    "MSN2": {"M2": 1, "S2": 1, "N2": -1}, "MNS2": {"M2": 1, "N2": 1, "S2": -1},
    "OP2": {"O1": 1, "P1": 1}, "MKS2": {"M2": 1, "K2": 1, "S2": -1},
    "2NS2": {"N2": 2, "S2": -1}, "MLN2S2": {"M2": 1, "L2": 1, "N2": 1, "S2": -2},
    "2ML2S2": {"M2": 2, "L2": 1, "S2": -2}, "SKM2": {"S2": 1, "K2": 1, "M2": -1},
    "2MS2K2": {"M2": 2, "S2": 1, "K2": -2}, "MKL2S2": {"M2": 1, "K2": 1, "L2": 1, "S2": -2},
    "M2KS2": {"M2": 1, "K2": 2, "S2": -2}, "2SNMK2": {"S2": 2, "N2": 1, "M2": -1, "K2": -1},
    "2KMSN2": {"K2": 2, "M2": 1, "S2": -1, "N2": -1}, "KJ2": {"K1": 1, "J1": 1},
    "OO2": {"O1": 1, "Q1": 1},
    "SO3": {"S2": 1, "O1": 1}, "SK3": {"S2": 1, "K1": 1}, "NO3": {"N2": 1, "O1": 1},
    "MK4": {"M2": 1, "K2": 1}, "SN4": {"S2": 1, "N2": 1}, "2MLS4": {"M2": 2, "L2": 1, "S2": -1},
    "3MS4": {"M2": 3, "S2": -1}, "ML4": {"M2": 1, "L2": 1}, "N4": {"N2": 2}, "SL4": {"S2": 1, "L2": 1},
    "MNO5": {"M2": 1, "N2": 1, "O1": 1}, "2MO5": {"M2": 2, "O1": 1}, "2MK5": {"M2": 2, "K1": 1},
    "MSK5": {"M2": 1, "S2": 1, "K1": 1}, "3KM5": {"K2": 1, "K1": 1, "M2": 1}, "2MP5": {"M2": 2, "P1": 1},
    "3MP5": {"M2": 3, "P1": -1}, "MNK5": {"M2": 1, "N2": 1, "K1": 1},
    "2SM6": {"S2": 2, "M2": 1}, "2MN6": {"M2": 2, "N2": 1}, "MSN6": {"M2": 1, "S2": 1, "N2": 1},
    "2MS6": {"M2": 2, "S2": 1}, "2NMLS6": {"N2": 2, "M2": 1, "L2": 1, "S2": -1},
    "2NM6": {"N2": 2, "M2": 1}, "MSL6": {"M2": 1, "S2": 1, "L2": 1}, "2ML6": {"M2": 2, "L2": 1},
    "MSK6": {"M2": 1, "S2": 1, "K2": 1}, "2MLNS6": {"M2": 2, "L2": 1, "N2": 1, "S2": -1},
    "3MLS6": {"M2": 3, "L2": 1, "S2": -1}, "2MK6": {"M2": 2, "K2": 1},
    "2MNO7": {"M2": 2, "N2": 1, "O1": 1}, "2NMK7": {"N2": 2, "M2": 1, "K1": 1},
    "2MSO7": {"M2": 2, "S2": 1, "O1": 1}, "MSKO7": {"M2": 1, "S2": 1, "K2": 1, "O1": 1},
    "2MSN8": {"M2": 2, "S2": 1, "N2": 1}, "3MS8": {"M2": 3, "S2": 1}, "2MS8": {"M2": 2, "S2": 2},
    "2MN8": {"M2": 2, "N2": 2}, "3MN8": {"M2": 3, "N2": 1}, "2MSL8": {"M2": 2, "S2": 1, "L2": 1},
    "4MLS8": {"M2": 4, "L2": 1, "S2": -1}, "3ML8": {"M2": 3, "L2": 1}, "3MK8": {"M2": 3, "K2": 1},
    "2MSK8": {"M2": 2, "S2": 1, "K2": 1},
    "2M2NK9": {"M2": 2, "N2": 2, "K1": 1}, "3MNK9": {"M2": 3, "N2": 1, "K1": 1},
    "4MK9": {"M2": 4, "K1": 1}, "3MSK9": {"M2": 3, "S2": 1, "K1": 1},
    "4MN10": {"M2": 4, "N2": 1}, "M10": {"M2": 5}, "3MNS10": {"M2": 3, "N2": 1, "S2": 1},
    "4MS10": {"M2": 4, "S2": 1}, "3MSL10": {"M2": 3, "S2": 1, "L2": 1}, "3M2S10": {"M2": 3, "S2": 2},
    "4MSK11": {"M2": 4, "S2": 1, "K1": 1},
    "4MNS12": {"M2": 4, "N2": 1, "S2": 1}, "5MS12": {"M2": 5, "S2": 1},
    "4MSL12": {"M2": 4, "S2": 1, "L2": 1}, "4M2S12": {"M2": 4, "S2": 2},
}


def _combine(members):
    v = [0.0] * 6
    u, f = {}, {}
    for m, n in members.items():
        if m == "_180":            # a half-turn convention difference, found by fitting NOAA
            v[5] += 180 * n
            continue
        spec = C[m]
        for k in range(6):
            v[k] += n * spec["v"][k]
        for k, mult in spec["u"].items():
            u[k] = u.get(k, 0) + n * mult
        for k, pw in spec["f"].items():
            f[k] = f.get(k, 0) + abs(n) * pw
    return dict(v=tuple(v), u={k: x for k, x in u.items() if x}, f={k: x for k, x in f.items() if x})


for _name, _members in COMPOUND.items():
    C[_name] = _combine(_members)

# NOAA's predictions give these two no node factor or correction at all (f = 1, u = 0),
# found by fitting (model/diagnose.py on Anchorage).
for _name in ("TK1", "KP1"):
    C[_name]["u"], C[_name]["f"] = {}, {}


def speed(name):
    T, s, h, p, p1, _ = C[name]["v"]
    extra = RATE[C[name]["extra_speed"]] if "extra_speed" in C[name] else 0.0
    return T * RATE["T"] + s * RATE["s"] + h * RATE["h"] + p * RATE["p"] + p1 * RATE["p1"] + extra


def V(name, a):
    T, s, h, p, p1, c = C[name]["v"]
    return T * a["T"] + s * a["s"] + h * a["h"] + p * a["p"] + p1 * a["p1"] + c


def fu(name, t):
    """Node factor and correction (degrees) for constituent `name` at time(s) t."""
    a = astro(t)
    n = node_terms(a["N"], a["p"])
    fs, us = f_terms(n), u_terms(n)
    spec = C[name]
    f = 1.0
    for k, pw in spec["f"].items():
        f = f * fs[k] ** pw
    u = 0.0
    for k, m in spec["u"].items():
        u = u + m * us[k]
    return f, u


# --------------------------------------------------------------- predicting

def year_tables(year, names):
    """NOAA-style constants for one calendar year: V0 at 1 Jan 00:00 UT,
    f and u at the middle of the year (1 July 12:00 UT, our assumption)."""
    t0 = np.datetime64(f"{year}-01-01T00:00:00")
    mid = t0 + (np.datetime64(f"{year + 1}-01-01T00:00:00") - t0) / 2
    a0 = astro(t0)
    out = {}
    for nm in names:
        f, u = fu(nm, mid)
        out[nm] = (float(V(nm, a0)), float(f), float(u), speed(nm))
    return t0, out


def predict(times, consts, mode="yearly", z0=0.0):
    """Sum the constituents. consts: {name: (amplitude m, phase_GMT deg)}.

    mode "yearly": V0 + speed*t with f,u fixed per calendar year (as NOAA's tables are made).
    mode "continuous": V, f and u evaluated afresh at every instant.
    """
    times = np.asarray(times, dtype="datetime64[s]")
    h = np.full(times.shape, z0, float)
    if mode == "continuous":
        a = astro(times)
        n = node_terms(a["N"], a["p"])
        fs, us = f_terms(n), u_terms(n)
        for nm, (H, kappa) in consts.items():
            spec = C[nm]
            f = 1.0
            for k, pw in spec["f"].items():
                f = f * fs[k] ** pw
            u = 0.0
            for k, m in spec["u"].items():
                u = u + m * us[k]
            h += f * H * np.cos(D2R * (V(nm, a) + u - kappa))
        return h
    years = times.astype("datetime64[Y]").astype(int) + 1970
    for y in np.unique(years):
        sel = years == y
        t0, tab = year_tables(int(y), list(consts))
        hrs = (times[sel] - t0) / np.timedelta64(1, "h")
        for nm, (H, kappa) in consts.items():
            V0, f, u, sp = tab[nm]
            h[sel] += f * H * np.cos(D2R * (V0 + u + sp * hrs - kappa))
    return h
