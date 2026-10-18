// The Gravner–Griffeath snow-crystal model, as in model/flake.c, computed on
// one twelfth of the lattice. Without noise the crystal keeps the lattice's
// twelve symmetries exactly (masses live on a 2^-40 grid, so every sum is exact),
// so each site stands for its whole orbit. The results match flake.c bit for bit
// (tests/test_flake_js.mjs).
"use strict";

const SCALE = 1099511627776; // 2^40
const INV = 1 / 1099511627776;
const ONE7 = 1 / 7;
const Q = (x) => Math.floor(x * SCALE + 0.5) * INV;

// canonical image of a lattice point under the 12 symmetries, in cube coordinates
function canon(x, z) {
  const y = -x - z;
  const s1 = [x, y, z].sort((p, q) => q - p);
  const s2 = [-x, -y, -z].sort((p, q) => q - p);
  for (let k = 0; k < 3; k++) {
    if (s2[k] > s1[k]) return s2;
    if (s2[k] < s1[k]) return s1;
  }
  return s1;
}

const DIRS = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, -1], [-1, 1]]; // axial (q, r)

class Wedge {
  // R: radius of the disc of air; outside it is "sky", held at the far-field rho.
  // Sites are ordered by canonical key, exactly as model/flake.py's tables(), so
  // noise draws are consumed in the same order as in flake.c's run_wedge.
  constructor(R) {
    this.R = R;
    const ext = Math.ceil(2 * R / Math.sqrt(3)) + 2;
    const key = (c) => c[0] * 100003 + c[1];
    const inside = (q, r) => q * q + q * r + r * r <= R * R;
    const seen = new Map();
    for (let r = -ext; r <= ext; r++)
      for (let q = -ext; q <= ext; q++) {
        if (!inside(q, r)) continue;
        const c = canon(q, r);
        const k = key(c);
        const o = seen.get(k);
        if (o) o.orbit++;
        else seen.set(k, { k, rep: [c[0], c[2]], orbit: 1 }); // rep as axial (x, z)
      }
    const sites = [...seen.values()].sort((u, v) => u.k - v.k);
    const n = sites.length;
    const id = new Map();
    sites.forEach((s, i) => id.set(s.k, i));
    this.n = n;
    this.SKY = n; // one extra slot holds the sky's vapour
    this.rep = sites.map((s) => s.rep);
    this.orbit = Float64Array.from(sites, (s) => s.orbit);
    this.nbr = new Int32Array(6 * n);
    this.dist2 = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      const [q, r] = this.rep[i];
      this.dist2[i] = q * q + q * r + r * r;
      for (let k = 0; k < 6; k++) {
        const qq = q + DIRS[k][0], rr = r + DIRS[k][1];
        this.nbr[6 * i + k] = inside(qq, rr) ? id.get(key(canon(qq, rr))) : n;
      }
    }
    this.id = id;
    this.key = key;
  }

  // the wedge index of any lattice point (axial), or -1 outside the disc
  index(q, r) {
    if (q * q + q * r + r * r > this.R * this.R) return -1;
    return this.id.get(this.key(canon(q, r)));
  }
}

// xorshift32, as flake.c's xs32
function xs32(st) {
  let x = st.s;
  x ^= x << 13; x >>>= 0;
  x ^= x >>> 17;
  x ^= x << 5; x >>>= 0;
  st.s = x;
  return x;
}

class Crystal {
  // sigma > 0 adds symmetric noise: each open site's vapour is multiplied by
  // 1 + sigma or 1 - sigma just after diffusion, one random bit per site.
  constructor(wedge, rho, sigma = 0, seed = 1) {
    this.sigma = sigma;
    this.rng = { s: (seed >>> 0) || 1 };
    this.nbits = 0;
    this.bits = 0;
    const w = wedge, n = w.n;
    this.w = w;
    this.a = new Uint8Array(n + 1); // slot n is the sky: never ice
    this.b = new Float64Array(n);
    this.c = new Float64Array(n);
    this.d = new Float64Array(n + 1);
    this.nd = new Float64Array(n + 1);
    this.nc = new Uint8Array(n + 1);
    this.kind = new Uint8Array(n + 1).fill(1); // 0 crystal, 1 open, 2 sky, 3 joining this step
    this.kind[n] = 2;
    this.tatt = new Int32Array(n).fill(-1);
    this.t = 0;
    this.rho = Q(rho);
    this.d.fill(this.rho);
    this.far2 = 0;
    const o = w.index(0, 0);
    this.a[o] = 1; this.kind[o] = 0; this.c[o] = 1; this.d[o] = 0; this.tatt[o] = 0;
    for (let k = 0; k < 6; k++) this.recount(w.nbr[6 * o + k]);
    this.bl = [];
    for (let i = 0; i < n; i++) if (this.kind[i] === 1 && this.nc[i]) this.bl.push(i);
    this.inb = new Uint8Array(n);
    for (const i of this.bl) this.inb[i] = 1;
  }

  radius() { return Math.sqrt(this.far2); }

  // crystal neighbours of site u, counted from u's own representative: a site on a
  // mirror line can touch two members of another orbit, so counts are not symmetric
  recount(u) {
    if (u === this.w.n) return;
    const nbr = this.w.nbr, a = this.a, j = 6 * u;
    this.nc[u] = a[nbr[j]] + a[nbr[j + 1]] + a[nbr[j + 2]] + a[nbr[j + 3]] + a[nbr[j + 4]] + a[nbr[j + 5]];
  }

  // one step in weather p = {rho, beta, alpha, theta, kappa, mu, gamma}
  step(p) {
    const w = this.w, n = w.n, nbr = w.nbr;
    const rho = Q(p.rho);
    let d = this.d, nd = this.nd;
    const { a, b, c, nc, kind } = this;
    if (rho !== this.rho) {
      const f = rho / this.rho;
      if (this.rho > 0) for (let i = 0; i < n; i++) if (kind[i] === 1) d[i] = Q(d[i] * f);
      this.rho = rho;
    }
    d[n] = rho; nd[n] = rho;
    // (i) diffusion
    const sigma = this.sigma, up = 1 + sigma, down = 1 - sigma;
    for (let i = 0; i < n; i++) {
      if (kind[i] === 1) {
        const j = 6 * i;
        let v = Q((d[i] * (1 + nc[i]) + d[nbr[j]] + d[nbr[j + 1]] + d[nbr[j + 2]] + d[nbr[j + 3]] +
          d[nbr[j + 4]] + d[nbr[j + 5]]) * ONE7);
        if (sigma > 0) {
          if (!this.nbits) { this.bits = xs32(this.rng); this.nbits = 32; }
          v = Q(v * ((this.bits & 1) ? up : down));
          this.bits >>>= 1; this.nbits--;
        }
        nd[i] = v;
      } else nd[i] = 0;
    }
    this.d = nd; this.nd = d; d = this.d;
    const bl = this.bl;
    const kappa = p.kappa, beta = p.beta, alpha = p.alpha, theta = p.theta, mu = p.mu, gamma = p.gamma;
    // (ii) freezing
    for (let m = 0; m < bl.length; m++) {
      const i = bl[m];
      const fb = Q((1 - kappa) * d[i]);
      b[i] += fb; c[i] += d[i] - fb; d[i] = 0;
    }
    // (iii) attachment
    let nnew = 0;
    for (let m = 0; m < bl.length; m++) {
      const i = bl[m], k = nc[i];
      let join;
      if (k <= 2) join = b[i] >= beta;
      else if (k === 3) {
        if (b[i] >= 1) join = true;
        else {
          const j = 6 * i;
          const s = d[i] + d[nbr[j]] + d[nbr[j + 1]] + d[nbr[j + 2]] + d[nbr[j + 3]] + d[nbr[j + 4]] + d[nbr[j + 5]];
          join = s < theta && b[i] >= alpha;
        }
      } else join = true;
      if (join) { kind[i] = 3; nnew++; }
    }
    // (iv) melting
    for (let m = 0; m < bl.length; m++) {
      const i = bl[m];
      if (kind[i] === 3) continue;
      const mb = Q(mu * b[i]), gc = Q(gamma * c[i]);
      b[i] -= mb; c[i] -= gc; d[i] += mb + gc;
    }
    // apply
    if (nnew) {
      const m0 = bl.length, touched = [];
      for (let m = 0; m < m0; m++) {
        const i = bl[m];
        if (kind[i] !== 3) continue;
        a[i] = 1; kind[i] = 0; this.inb[i] = 0;
        c[i] += b[i]; b[i] = 0; d[i] = 0;
        this.tatt[i] = this.t;
        for (let k = 0; k < 6; k++) touched.push(nbr[6 * i + k]);
        if (w.dist2[i] > this.far2) this.far2 = w.dist2[i];
      }
      for (const u of touched) {
        if (u === n || kind[u] !== 1) continue;
        this.recount(u);
        if (!this.inb[u]) { this.inb[u] = 1; bl.push(u); }
      }
      let wv = 0;
      for (let m = 0; m < bl.length; m++) if (kind[bl[m]] === 1) bl[wv++] = bl[m];
      bl.length = wv;
    }
    this.t++;
  }
}

if (typeof module !== "undefined") module.exports = { Wedge, Crystal, Q, canon, xs32 };
