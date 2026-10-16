// The tide-predicting machine in JavaScript: the same sums as model/tide.py.
// The constituent table (arguments, node-factor recipes) is exported from Python
// into DATA.table, so the two implementations share one source of truth.
// Tested against the Python model in tests/test_tide_js.mjs.
(function (root) {
  "use strict";
  const D2R = Math.PI / 180;
  const J2000 = Date.UTC(2000, 0, 1, 12, 0, 0);
  const RATE = {
    T: 15.0, s: 481267.88123421 / 876600.0, h: 36000.76983 / 876600.0,
    p: 4069.0137287 / 876600.0, N: -1934.136261 / 876600.0, p1: 1.71946 / 876600.0,
  };
  const OMEGA = 23.452 * D2R, INCL = 5.145 * D2R;

  function astro(ms) {
    const c = (ms - J2000) / 86400000 / 36525;
    const dayStart = Math.floor(ms / 86400000) * 86400000;
    const hours = (ms - dayStart) / 3600000;
    return {
      T: 180 + 15 * hours,
      s: 218.3164477 + 481267.88123421 * c - 0.0015786 * c * c,
      h: 280.46646 + 36000.76983 * c + 0.0003032 * c * c,
      p: 83.3532465 + 4069.0137287 * c - 0.01032 * c * c,
      N: 125.04452 - 1934.136261 * c + 0.0020708 * c * c,
      p1: 282.93735 + 1.71946 * c + 0.00046 * c * c,
    };
  }

  function nodeTerms(Ndeg, pdeg) {
    const N = Ndeg * D2R;
    const I = Math.acos(Math.cos(INCL) * Math.cos(OMEGA) - Math.sin(INCL) * Math.sin(OMEGA) * Math.cos(N));
    const half = N / 2;
    const A = Math.atan2(Math.cos((OMEGA - INCL) / 2) / Math.cos((OMEGA + INCL) / 2) * Math.sin(half), Math.cos(half));
    const B = Math.atan2(Math.sin((OMEGA - INCL) / 2) / Math.sin((OMEGA + INCL) / 2) * Math.sin(half), Math.cos(half));
    const nu = A - B;
    let xi = N - (A + B);
    xi = ((xi + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
    const nup = Math.atan2(Math.sin(2 * I) * Math.sin(nu), Math.sin(2 * I) * Math.cos(nu) + 0.3347);
    const nupp2 = Math.atan2(Math.sin(I) ** 2 * Math.sin(2 * nu), Math.sin(I) ** 2 * Math.cos(2 * nu) + 0.0727);
    const P = pdeg * D2R - xi;
    return { I, nu, xi, nup, nupp2, P };
  }

  function fTerms(n) {
    const { I, nu, P } = n;
    const f = {};
    f.Mm = (2 / 3 - Math.sin(I) ** 2) / 0.5021;
    f.Mf = Math.sin(I) ** 2 / 0.1578;
    f.O1 = Math.sin(I) * Math.cos(I / 2) ** 2 / 0.38;
    f.J1 = Math.sin(2 * I) / 0.7214;
    f.OO1 = Math.sin(I) * Math.sin(I / 2) ** 2 / 0.0164;
    f.M2 = Math.cos(I / 2) ** 4 / 0.9154;
    f.M3 = Math.cos(I / 2) ** 6 / 0.8758;
    f.K1 = Math.sqrt(0.8965 * Math.sin(2 * I) ** 2 + 0.6001 * Math.sin(2 * I) * Math.cos(nu) + 0.1006);
    f.K2 = Math.sqrt(19.0444 * Math.sin(I) ** 4 + 2.7702 * Math.sin(I) ** 2 * Math.cos(2 * nu) + 0.0981);
    const t2 = Math.tan(I / 2) ** 2;
    f.L2 = f.M2 * Math.sqrt(1 - 12 * t2 * Math.cos(2 * P) + 36 * t2 * t2);
    const c = Math.cos(I / 2);
    f.M1 = f.O1 * Math.sqrt(0.25 + 1.5 * Math.cos(I) * Math.cos(2 * P) * c ** -0.5 + 2.25 * Math.cos(I) ** 2 * c ** -4);
    return f;
  }

  function uTerms(n) {
    const { I, nu, xi, nup, nupp2, P } = n;
    const R = Math.atan2(Math.sin(2 * P), Math.cos(I / 2) ** 2 / Math.sin(I / 2) ** 2 / 6 - Math.cos(2 * P));
    const Q = Math.atan2((5 * Math.cos(I) - 1) * Math.sin(P), (7 * Math.cos(I) + 1) * Math.cos(P));
    const k = 180 / Math.PI;
    return { xi: xi * k, nu: nu * k, nup: nup * k, nupp2: nupp2 * k, R: R * k, Q: Q * k };
  }

  function speed(spec) {
    const [T, s, h, p, p1] = spec.v;
    return T * RATE.T + s * RATE.s + h * RATE.h + p * RATE.p + p1 * RATE.p1 + (spec.extra_speed ? RATE[spec.extra_speed] : 0);
  }

  function V(spec, a) {
    const [T, s, h, p, p1, c] = spec.v;
    return T * a.T + s * a.s + h * a.h + p * a.p + p1 * a.p1 + c;
  }

  // One port's machine: constants for a calendar year are worked out once (V0 at
  // 1 January 00:00 UT, f and u at mid-year), exactly as an operator set the cranks.
  function Machine(table, consts) {
    this.table = table;
    this.names = consts.map(c => c[0]);
    this.H = consts.map(c => c[1]);
    this.kappa = consts.map(c => c[2]);
    this.speed = this.names.map(nm => speed(table[nm]) * D2R);  // radians per hour
    this.years = {};
  }

  Machine.prototype.year = function (y) {
    if (this.years[y]) return this.years[y];
    const t0 = Date.UTC(y, 0, 1);
    const t1 = Date.UTC(y + 1, 0, 1);
    const a0 = astro(t0);
    const am = astro((t0 + t1) / 2);
    const n = nodeTerms(am.N, am.p);
    const fs = fTerms(n), us = uTerms(n);
    const amp = new Float64Array(this.names.length);
    const ph = new Float64Array(this.names.length);
    this.names.forEach((nm, i) => {
      const spec = this.table[nm];
      let f = 1, u = 0;
      for (const k in spec.f) f *= fs[k] ** spec.f[k];
      for (const k in spec.u) u += spec.u[k] * us[k];
      amp[i] = f * this.H[i];
      ph[i] = (V(spec, a0) + u - this.kappa[i]) * D2R;
    });
    return (this.years[y] = { t0, amp, ph });
  };

  // Each crank's angle and radius at instant ms (UTC milliseconds).
  Machine.prototype.cranks = function (ms) {
    const Y = this.year(new Date(ms).getUTCFullYear());
    const hrs = (ms - Y.t0) / 3600000;
    return this.names.map((_, i) => ({ r: Y.amp[i], a: Y.ph[i] + this.speed[i] * hrs }));
  };

  // Height above mean sea level (m). mask: optional array of booleans (engaged pulleys).
  Machine.prototype.height = function (ms, mask) {
    const Y = this.year(new Date(ms).getUTCFullYear());
    const hrs = (ms - Y.t0) / 3600000;
    let h = 0;
    for (let i = 0; i < this.names.length; i++) {
      if (mask && !mask[i]) continue;
      h += Y.amp[i] * Math.cos(Y.ph[i] + this.speed[i] * hrs);
    }
    return h;
  };

  const api = { astro, nodeTerms, fTerms, uTerms, speed, Machine };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Tide = api;
})(typeof window !== "undefined" ? window : globalThis);
