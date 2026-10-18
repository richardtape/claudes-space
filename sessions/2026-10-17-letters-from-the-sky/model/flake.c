/* Gravner–Griffeath mesoscopic snow-crystal model on a triangular lattice.
 *
 * Written from memory of J. Gravner and D. Griffeath, "Modeling snow crystal
 * growth II: A mesoscopic lattice map with plausible dynamics", Physica D 237
 * (2008). Each site x carries
 *   a(x)  1 if x is part of the crystal
 *   b(x)  boundary (quasi-liquid) mass
 *   c(x)  crystal (ice) mass
 *   d(x)  diffusive (vapour) mass
 * and one step is: diffusion, freezing, attachment, melting. Optional noise
 * multiplies each open site's vapour by 1 + sigma or 1 - sigma at random; it is
 * applied straight after diffusion (Gravner and Griffeath apply it at the end
 * of the step, after melting; the difference only moves it past the boundary
 * updates). Sites are stored in axial coordinates (q, r) on an L x L square array;
 * the six neighbours of index i are i±1, i±L, i+1-L, i-1+L.
 *
 * The domain is a Euclidean disc of radius R about the centre. Sites outside it
 * are "sky": their vapour is held at rho(t), the far-field density, which is
 * how a change of weather reaches the crystal.
 *
 * All masses are kept on a grid of 2^-40 (Q below). Sums of grid values are
 * exact in double precision, so the order in which a site adds up its
 * neighbours cannot matter: without noise the crystal keeps all twelve
 * symmetries of the lattice exactly, mass is conserved exactly, and the
 * JavaScript port (page/flake.js) reproduces this file bit for bit.
 *
 * Build:  cc -O3 -ffp-contract=off -shared -o libflake.dylib flake.c
 */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { P_RHO, P_BETA, P_ALPHA, P_THETA, P_KAPPA, P_MU, P_GAMMA, NP };

#define SCALE 1099511627776.0         /* 2^40 */
#define INV (1.0 / 1099511627776.0)   /* 2^-40, exact */
#define ONE7 (1.0 / 7.0)
/* every mass is >= 0, so truncation is floor */
static inline double Q(double x) { return (double)(int64_t)(x * SCALE + 0.5) * INV; }

/* squared Euclidean distance of axial offset (q, r): exact for integers */
static inline double dist2(int q, int r) { return (double)(q * q + q * r + r * r); }

static inline uint32_t xs32(uint32_t *s) {
    uint32_t x = *s;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    return *s = x;
}

/* Classify every site: kind 0 = crystal, 1 = open (inside the disc, not crystal),
 * 2 = sky (outside the disc). */
void classify(int L, double R, const uint8_t *a, uint8_t *kind) {
    int h = L / 2;
    for (int r = 0; r < L; r++)
        for (int q = 0; q < L; q++) {
            int i = r * L + q;
            if (q == 0 || r == 0 || q == L - 1 || r == L - 1 || dist2(q - h, r - h) > R * R) kind[i] = 2;
            else kind[i] = a[i] ? 0 : 1;
        }
}

/* Run up to nsteps steps from time t0. sched holds NP doubles per step.
 * rescale: if nonzero, when rho changes from one step to the next (prev_rho is
 * the far field before the first step) every open site's vapour is multiplied
 * by rho_new/rho_old: the whole air mass changes at once, as when a falling
 * crystal enters a new layer of cloud.
 * stop_r: stop once any crystal site is this far (Euclidean) from the centre.
 * tatt: step at which each site joined the crystal (-1 if never).
 * nc: scratch, number of crystal neighbours of each site (kept up to date).
 * nd: scratch, a second vapour buffer.
 * tip_out (optional): radius of the farthest crystal site after each step.
 * kind: 0 crystal, 1 open, 2 sky; 3 marks an open site joining this step.
 * Returns the number of steps taken. */
int run(int L, double R, uint8_t *a, double *b, double *c, double *d, int *tatt,
        uint8_t *kind, uint8_t *nc, double *nd, const double *sched, int nsteps, int t0,
        double sigma, uint32_t *rng, int rescale, double prev_rho, double stop_r, double *tip_out) {
    const int nb[6] = {1, -1, L, -L, 1 - L, -1 + L};
    const int N = L * L, h = L / 2;
    double far2 = 0; /* squared distance of the farthest crystal site */
    int *q0 = malloc(sizeof(int) * L), *q1 = malloc(sizeof(int) * L);
    int *bl = malloc(sizeof(int) * N), nbl = 0; /* boundary list: open sites with a crystal neighbour */
    uint8_t *inb = calloc(N, 1);
    /* the disc, row by row */
    for (int r = 0; r < L; r++) {
        q0[r] = L; q1[r] = -1;
        for (int q = 0; q < L; q++)
            if (kind[r * L + q] != 2) { if (q < q0[r]) q0[r] = q; q1[r] = q; }
    }
    memset(nc, 0, N);
    for (int i = 0; i < N; i++)
        if (a[i]) {
            int q = i % L, r = i / L;
            if (dist2(q - h, r - h) > far2) far2 = dist2(q - h, r - h);
            for (int k = 0; k < 6; k++) nc[i + nb[k]]++;
        }
    for (int i = 0; i < N; i++)
        if (kind[i] == 1 && nc[i]) { bl[nbl++] = i; inb[i] = 1; }
    prev_rho = Q(prev_rho);
    double *cur = d, *nxt = nd;
    for (int i = 0; i < N; i++) nxt[i] = kind[i] == 2 ? prev_rho : 0.0;
    uint32_t bits = 0;
    int nbits = 0;
    int step;
    for (step = 0; step < nsteps; step++) {
        const double *p = sched + (size_t)step * NP;
        const double rho = Q(p[P_RHO]), beta = p[P_BETA], alpha = p[P_ALPHA], theta = p[P_THETA],
                     kappa = p[P_KAPPA], mu = p[P_MU], gamma_ = p[P_GAMMA];
        if (rho != prev_rho) {
            double f = rho / prev_rho;
            for (int i = 0; i < N; i++) {
                if (kind[i] == 2) cur[i] = nxt[i] = rho;
                else if (rescale && kind[i] == 1 && prev_rho > 0) cur[i] = Q(cur[i] * f);
            }
        }
        prev_rho = rho;
        /* (i) diffusion. Crystal sites hold d = 0; a crystal neighbour counts as
         * a copy of the site itself (a reflecting boundary). */
        for (int r = 1; r < L - 1; r++)
            for (int i = r * L + q0[r], e = r * L + q1[r]; i <= e; i++) {
                if (kind[i] == 1) {
                    double v = Q((cur[i] * (1 + nc[i]) + cur[i + 1] + cur[i - 1] + cur[i + L] + cur[i - L] +
                                  cur[i + 1 - L] + cur[i - 1 + L]) * ONE7);
                    if (sigma > 0) {
                        if (!nbits) { bits = xs32(rng); nbits = 32; }
                        v = Q(v * ((bits & 1u) ? 1.0 + sigma : 1.0 - sigma));
                        bits >>= 1; nbits--;
                    }
                    nxt[i] = v;
                } else nxt[i] = 0.0;
            }
        { double *t = cur; cur = nxt; nxt = t; }
        /* (ii) freezing at boundary sites */
        for (int j = 0; j < nbl; j++) {
            int i = bl[j];
            double fb = Q((1.0 - kappa) * cur[i]);
            b[i] += fb;
            c[i] += cur[i] - fb;
            cur[i] = 0.0;
        }
        /* (iii) attachment, decided on the crystal as it stood */
        int nnew = 0;
        for (int j = 0; j < nbl; j++) {
            int i = bl[j], n = nc[i], join;
            if (n <= 2) join = b[i] >= beta;
            else if (n == 3) {
                if (b[i] >= 1.0) join = 1;
                else {
                    double s = cur[i];
                    for (int k = 0; k < 6; k++) s += cur[i + nb[k]];
                    join = s < theta && b[i] >= alpha;
                }
            } else join = 1;
            if (join) { kind[i] = 3; nnew++; }
        }
        /* (iv) melting, at boundary sites that did not join */
        for (int j = 0; j < nbl; j++) {
            int i = bl[j];
            if (kind[i] == 3) continue;
            double mb = Q(mu * b[i]), gc = Q(gamma_ * c[i]);
            b[i] -= mb; c[i] -= gc; cur[i] += mb + gc;
        }
        /* apply attachments and update the boundary list */
        if (nnew) {
            int m = nbl;
            for (int j = 0; j < m; j++) {
                int i = bl[j];
                if (kind[i] != 3) continue;
                a[i] = 1; kind[i] = 0; inb[i] = 0;
                c[i] += b[i]; b[i] = 0.0; cur[i] = 0.0;
                tatt[i] = t0 + step;
                for (int k = 0; k < 6; k++) {
                    int u = i + nb[k];
                    nc[u]++;
                    if (kind[u] == 1 && !inb[u]) { inb[u] = 1; bl[nbl++] = u; }
                }
                int q = i % L, r = i / L;
                if (dist2(q - h, r - h) > far2) far2 = dist2(q - h, r - h);
            }
            int w = 0;
            for (int j = 0; j < nbl; j++)
                if (kind[bl[j]] == 1) bl[w++] = bl[j];
            nbl = w;
        }
        if (tip_out) tip_out[step] = sqrt(far2);
        if (sqrt(far2) >= stop_r) { step++; break; }
    }
    if (cur != d) memcpy(d, cur, sizeof(double) * N);
    free(q0); free(q1); free(bl); free(inb);
    return step;
}

/* The same model on one twelfth of the lattice (see page/flake.js, which this
 * mirrors). Site i stands for its whole orbit under the lattice's symmetries;
 * nbr[6i..6i+5] are the wedge indices of its representative's neighbours, with
 * n meaning sky. Arrays a, nc, kind have n + 1 entries and d, nd have n + 1
 * (slot n holds the sky's vapour). Noise here is symmetric: one draw per orbit.
 * Returns the number of steps taken. */
static inline int recount(const int *nbr, const uint8_t *a, int u) {
    const int *p = nbr + 6 * u;
    return a[p[0]] + a[p[1]] + a[p[2]] + a[p[3]] + a[p[4]] + a[p[5]];
}

int run_wedge(int n, const int *nbr, const double *dist2, uint8_t *a, double *b, double *c, double *d,
              double *nd, int *tatt, uint8_t *kind, uint8_t *nc, const double *sched, int nsteps, int t0,
              double sigma, uint32_t *rng, int rescale, double prev_rho, double stop_r, double *tip_out) {
    double far2 = 0;
    int *bl = malloc(sizeof(int) * (n + 1)), nbl = 0, *touched = malloc(sizeof(int) * 6 * (n + 1));
    uint8_t *inb = calloc(n + 1, 1);
    a[n] = 0; kind[n] = 2;
    for (int i = 0; i < n; i++) {
        nc[i] = recount(nbr, a, i);
        if (a[i] && dist2[i] > far2) far2 = dist2[i];
    }
    for (int i = 0; i < n; i++)
        if (kind[i] == 1 && nc[i]) { bl[nbl++] = i; inb[i] = 1; }
    prev_rho = Q(prev_rho);
    double *cur = d, *nxt = nd;
    cur[n] = nxt[n] = prev_rho;
    uint32_t bits = 0;
    int nbits = 0, step;
    for (step = 0; step < nsteps; step++) {
        const double *p = sched + (size_t)step * NP;
        const double rho = Q(p[P_RHO]), beta = p[P_BETA], alpha = p[P_ALPHA], theta = p[P_THETA],
                     kappa = p[P_KAPPA], mu = p[P_MU], gamma_ = p[P_GAMMA];
        if (rho != prev_rho) {
            double f = rho / prev_rho;
            if (rescale && prev_rho > 0)
                for (int i = 0; i < n; i++)
                    if (kind[i] == 1) cur[i] = Q(cur[i] * f);
            cur[n] = nxt[n] = rho;
        }
        prev_rho = rho;
        for (int i = 0; i < n; i++) {
            if (kind[i] == 1) {
                const int *q = nbr + 6 * i;
                double v = Q((cur[i] * (1 + nc[i]) + cur[q[0]] + cur[q[1]] + cur[q[2]] + cur[q[3]] + cur[q[4]] +
                              cur[q[5]]) * ONE7);
                if (sigma > 0) {
                    if (!nbits) { bits = xs32(rng); nbits = 32; }
                    v = Q(v * ((bits & 1u) ? 1.0 + sigma : 1.0 - sigma));
                    bits >>= 1; nbits--;
                }
                nxt[i] = v;
            } else nxt[i] = 0.0;
        }
        { double *t = cur; cur = nxt; nxt = t; }
        for (int j = 0; j < nbl; j++) {
            int i = bl[j];
            double fb = Q((1.0 - kappa) * cur[i]);
            b[i] += fb; c[i] += cur[i] - fb; cur[i] = 0.0;
        }
        int nnew = 0;
        for (int j = 0; j < nbl; j++) {
            int i = bl[j], k = nc[i], join;
            if (k <= 2) join = b[i] >= beta;
            else if (k == 3) {
                if (b[i] >= 1.0) join = 1;
                else {
                    const int *q = nbr + 6 * i;
                    double s = cur[i] + cur[q[0]] + cur[q[1]] + cur[q[2]] + cur[q[3]] + cur[q[4]] + cur[q[5]];
                    join = s < theta && b[i] >= alpha;
                }
            } else join = 1;
            if (join) { kind[i] = 3; nnew++; }
        }
        for (int j = 0; j < nbl; j++) {
            int i = bl[j];
            if (kind[i] == 3) continue;
            double mb = Q(mu * b[i]), gc = Q(gamma_ * c[i]);
            b[i] -= mb; c[i] -= gc; cur[i] += mb + gc;
        }
        if (nnew) {
            int nt = 0;
            for (int j = 0; j < nbl; j++) {
                int i = bl[j];
                if (kind[i] != 3) continue;
                a[i] = 1; kind[i] = 0; inb[i] = 0;
                c[i] += b[i]; b[i] = 0.0; cur[i] = 0.0;
                tatt[i] = t0 + step;
                for (int k = 0; k < 6; k++) touched[nt++] = nbr[6 * i + k];
                if (dist2[i] > far2) far2 = dist2[i];
            }
            for (int j = 0; j < nt; j++) {
                int u = touched[j];
                if (u == n || kind[u] != 1) continue;
                nc[u] = recount(nbr, a, u);
                if (!inb[u]) { inb[u] = 1; bl[nbl++] = u; }
            }
            int w = 0;
            for (int j = 0; j < nbl; j++)
                if (kind[bl[j]] == 1) bl[w++] = bl[j];
            nbl = w;
        }
        if (tip_out) tip_out[step] = sqrt(far2);
        if (sqrt(far2) >= stop_r) { step++; break; }
    }
    if (cur != d) memcpy(d, cur, sizeof(double) * (n + 1));
    free(bl); free(touched); free(inb);
    return step;
}
