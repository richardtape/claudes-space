"""A music-box tooth as a cantilevered steel beam.

Euler-Bernoulli finite elements (Hermite cubics), clamped at x = 0, free at
x = L. Thickness h(x) may vary along the tooth; lead may be added as extra
mass per unit length over any stretch (lead is soft, so it adds no stiffness).

Units are SI throughout. Nothing here is fitted to a real comb: E and rho are
textbook values for hardened carbon steel, and the geometry is plausible, not
measured.
"""
import numpy as np
from scipy.linalg import eigh

E_STEEL = 200e9      # Pa
RHO_STEEL = 7850.0   # kg/m^3
RHO_LEAD = 11340.0   # kg/m^3

# Clamped-free beam: roots of cos(b)cosh(b) = -1 (first four).
BETA_L = (1.8751040687, 4.6940911330, 7.8547574382, 10.9955407349)


def _element(le, EI, m):
    k = EI / le**3 * np.array([
        [12, 6 * le, -12, 6 * le],
        [6 * le, 4 * le**2, -6 * le, 2 * le**2],
        [-12, -6 * le, 12, -6 * le],
        [6 * le, 2 * le**2, -6 * le, 4 * le**2]])
    M = m * le / 420 * np.array([
        [156, 22 * le, 54, -13 * le],
        [22 * le, 4 * le**2, 13 * le, -3 * le**2],
        [54, 13 * le, 156, -22 * le],
        [-13 * le, -3 * le**2, -22 * le, 4 * le**2]])
    return k, M


class Tooth:
    """A tooth of length L, width b, thickness profile h(s) for s = x/L in [0, 1].

    lead: optional (s0, s1, kg) - that mass of lead spread evenly from s0 to s1.
    """

    def __init__(self, L, b, h, n=80, lead=None, E=E_STEEL, rho=RHO_STEEL):
        self.L, self.b, self.n, self.E, self.rho = L, b, n, E, rho
        self.le = L / n
        mids = (np.arange(n) + 0.5) / n
        self.s_mid = mids
        self.h = np.array([h(s) for s in mids]) if callable(h) else np.full(n, float(h))
        self.m_lead = np.zeros(n)
        if lead is not None:
            s0, s1, kg = lead
            inside = (mids >= s0) & (mids <= s1)
            self.m_lead[inside] = kg / (inside.sum() * self.le)
        self.lead_kg = self.m_lead.sum() * self.le
        self._assemble()

    def _assemble(self):
        # Assemble in units where L = 1 and the root's steel EI and mass per length
        # are 1: the SI matrices span ~20 orders of magnitude, which costs the
        # eigensolver several digits. Frequencies are scaled back in modes().
        n = self.n
        le = 1.0 / n
        EI0 = self.E * self.b * self.h[0] ** 3 / 12
        m0 = self.rho * self.b * self.h[0]
        self.f_scale = np.sqrt(EI0 / (m0 * self.L**4))
        N = 2 * (n + 1)
        K = np.zeros((N, N))
        M = np.zeros((N, N))
        self.Ke, self.Me_steel, self.Me = [], [], []
        for e in range(n):
            ke, me_s = _element(le, (self.h[e] / self.h[0]) ** 3, self.h[e] / self.h[0])
            _, me_l = _element(le, 1.0, self.m_lead[e] / m0)
            sl = slice(2 * e, 2 * e + 4)
            K[sl, sl] += ke
            M[sl, sl] += me_s + me_l
            self.Ke.append(ke)
            self.Me_steel.append(me_s)
            self.Me.append(me_s + me_l)
        self.K_full, self.M_full = K, M
        self.K, self.M = K[2:, 2:], M[2:, 2:]

    def modes(self, k=4):
        """Return (freqs_Hz, shapes) with shapes mass-normalised, full DOF vectors."""
        w2, V = eigh(self.K, self.M, subset_by_index=[0, k - 1])
        full = np.zeros((2 * (self.n + 1), k))
        full[2:, :] = V
        # sign convention: tip displacement positive
        full *= np.sign(full[-2, :])
        return np.sqrt(w2) * self.f_scale / (2 * np.pi), full

    def static_tip(self, F=1.0):
        """Deflection under a tip force F (the pin pushing the tip before release),
        in the scaled units of _assemble."""
        f = np.zeros(self.K.shape[0])
        f[-2] = F
        u = np.zeros(2 * (self.n + 1))
        u[2:] = np.linalg.solve(self.K, f)
        return u

    def pluck(self, k=4, F=1.0):
        """Release from a tip push: per-mode initial amplitude, and per-mode share of
        the shear force and bending moment the tooth exerts on the comb at its root.
        Shear comes out in units of F, moment in units of F*L; a, tip and accel_tip
        are in scaled units and only meaningful relative to each other."""
        f, V = self.modes(k)
        u = self.static_tip(F)
        a = V.T @ self.M_full @ u                    # modal coordinates at release
        w2 = (2 * np.pi * f / self.f_scale) ** 2
        # In free vibration of mode j the root reaction is K_full[0:2] @ phi_j
        # (the clamped DOFs' rows; inertia there is zero because u=0 at the clamp).
        R = self.K_full[0:2, :] @ V                  # rows: shear, moment per unit modal coord
        shear = a * R[0]
        moment = a * R[1]
        return dict(freqs=f, a=a, tip=a * V[-2], shear=shear, moment=moment,
                    accel_tip=a * V[-2] * w2, u_static=u)

    def sensitivity(self, mode=0, k=4):
        """d(ln f)/d(ln h) per element: the fractional pitch change per fractional
        thickness change of that element. Negative = thinning there RAISES pitch."""
        f, V = self.modes(k)
        w2 = (2 * np.pi * f[mode] / self.f_scale) ** 2
        phi = V[:, mode]
        out = np.zeros(self.n)
        for e in range(self.n):
            p = phi[2 * e:2 * e + 4]
            dK = 3 * p @ self.Ke[e] @ p          # EI ~ h^3
            dM = p @ self.Me_steel[e] @ p        # steel mass ~ h; lead unchanged
            # d(w2)/d(ln h_e) = dK - w2*dM ; d ln f = 0.5 d(w2)/w2
            out[e] = 0.5 * (dK - w2 * dM) / w2
        return out


def uniform_f1(L, h, E=E_STEEL, rho=RHO_STEEL):
    """Closed form for a uniform clamped-free beam (width cancels)."""
    return BETA_L[0] ** 2 / (2 * np.pi * L**2) * np.sqrt(E * h**2 / (12 * rho))


def length_for(f, h, E=E_STEEL, rho=RHO_STEEL):
    return np.sqrt(BETA_L[0] ** 2 / (2 * np.pi * f) * np.sqrt(E * h**2 / (12 * rho)))
