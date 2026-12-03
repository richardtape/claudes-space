/*
 * isonemal.c: find every isonemal two-way design of a given period n.
 *
 * A design is an n x n 0/1 array on the torus, row y = weft y, column x =
 * warp x, bit set where the warp is on top. Rows are stored as bitmasks.
 *
 * A symmetry of the cloth is a map p -> M p + t (M in the dihedral group of
 * the square, t mod n) that sends the design to itself or to its complement.
 * (Swapping axes reverses colours, turning the cloth over reverses them again;
 * turning over is always allowed, so both kinds count.) The cloth is isonemal
 * when its symmetries act transitively on the 2n threads.
 *
 * How the search works (see NOTES.md for the argument):
 *  - The axis-preserving symmetries act on the rows as a subgroup of the
 *    dihedral group of Z_n. To be transitive on rows it must contain a shift
 *    y -> y + 1 (case d = 1), or a shift y -> y + 2 together with a
 *    reflection y -> k - y with k odd (case d = 2, n even).
 *  - So row 0 plus the generators' parameters determines the whole design.
 *    We enumerate them, with translations used to normalise parameters.
 *  - Then we look for an axis-swapping symmetry, which makes the group
 *    transitive on all threads.
 *  - Each new design's whole congruence class (16 n^2 images) goes into a
 *    hash set, so every class is reported once, as its least image.
 *
 * Modes:
 *   isonemal search N      classes of minimal period exactly N
 *   isonemal brute N       check every design of size N directly (N <= 5)
 *
 * Output: one line per class: "<n> <canonical bit string, row by row>".
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAXN 24
typedef uint32_t row_t;

static int n;
static row_t MASK;

/* ---- bit permutations of one row: bit x -> bit (a x + t) mod n ---- */
static inline row_t rotl(row_t v, int t) {
    t %= n;
    if (t < 0) t += n;
    if (t == 0) return v;
    return ((v << t) | (v >> (n - t))) & MASK;
}
static row_t rev(row_t v) { /* bit x -> bit (-x) mod n */
    row_t r = 0;
    for (int x = 0; x < n; x++)
        if (v >> x & 1) r |= (row_t)1 << ((n - x) % n);
    return r;
}
static inline row_t perm(row_t v, int a, int t) {
    return a == 1 ? rotl(v, t) : rotl(rev(v), t);
}

/* canonical form of a cyclic word under rotation, reflection, complement */
static row_t cyc_canon(row_t v) {
    row_t best = (row_t)-1;
    row_t w[2] = {v, rev(v)};
    for (int s = 0; s < 2; s++)
        for (int t = 0; t < n; t++) {
            row_t u = rotl(w[s], t);
            if (u < best) best = u;
            u ^= MASK;
            if (u < best) best = u;
        }
    return best;
}

static void columns(const row_t *r, row_t *col) {
    for (int x = 0; x < n; x++) {
        row_t c = 0;
        for (int y = 0; y < n; y++)
            if (r[y] >> x & 1) c |= (row_t)1 << y;
        col[x] = c;
    }
}

/* Apply (M, t) and optional complement: E(M p + t) = D(p) ^ comp. */
static const int DIH[8][4] = {
    {1, 0, 0, 1}, {-1, 0, 0, 1}, {1, 0, 0, -1}, {-1, 0, 0, -1},
    {0, 1, 1, 0}, {0, -1, 1, 0}, {0, 1, -1, 0}, {0, -1, -1, 0}};

static void apply(const row_t *r, int m, int tx, int ty, int comp, row_t *out) {
    const int *M = DIH[m];
    for (int y = 0; y < n; y++) out[y] = 0;
    for (int y = 0; y < n; y++)
        for (int x = 0; x < n; x++) {
            int bit = (r[y] >> x & 1) ^ comp;
            if (!bit) continue;
            int X = ((M[0] * x + M[1] * y + tx) % n + n) % n;
            int Y = ((M[2] * x + M[3] * y + ty) % n + n) % n;
            out[Y] |= (row_t)1 << X;
        }
}

/* Is there an axis-swapping symmetry? M = (0,b,c,0): (x,y) -> (b y + tx, c x + ty).
   Condition: D(b y + tx, c x + ty) = D(x, y) ^ k for all x, y.
   For fixed y the left side, as a word in x, is column X = b y + tx read at
   rows c x + ty: that is perm(col[X], c, -c*ty)... computed directly below. */
static int has_swap(const row_t *r, const row_t *col) {
    static const int BC[4][2] = {{1, 1}, {-1, 1}, {1, -1}, {-1, -1}};
    for (int m = 0; m < 4; m++) {
        int b = BC[m][0], c = BC[m][1];
        for (int tx = 0; tx < n; tx++)
            for (int ty = 0; ty < n; ty++) {
                int ok = 1;
                row_t k = 0;
                for (int y = 0; y < n && ok; y++) {
                    int X = ((b * y + tx) % n + n) % n;
                    /* word w with bit x = col[X] bit (c x + ty) */
                    row_t w;
                    if (c == 1) w = rotl(col[X], -ty);           /* bit x = bit x+ty */
                    else w = rotl(rev(col[X]), ty);             /* bit x = bit ty-x */
                    row_t diff = w ^ r[y];
                    if (y == 0) {
                        if (diff == 0) k = 0;
                        else if (diff == MASK) k = MASK;
                        else ok = 0;
                    } else if (diff != k) ok = 0;
                }
                if (ok) return 1;
            }
    }
    return 0;
}

/* ---- minimal period (square, axis-aligned) ---- */
static int min_period(const row_t *r) {
    for (int m = 1; m <= n; m++) {
        if (n % m) continue;
        int ok = 1;
        for (int y = 0; y < n && ok; y++) {
            if (r[y] != r[(y + m) % n]) ok = 0;
            if (rotl(r[y], m) != r[y]) ok = 0;
        }
        if (ok) return m;
    }
    return n;
}

/* ---- hash set of designs, keyed by two 64-bit hashes ---- */
typedef struct { uint64_t h1, h2; } key_t2;
static key_t2 *table;
static size_t cap, used;

static key_t2 hash_design(const row_t *r) {
    uint64_t a = 1469598103934665603ULL, b = 0x9E3779B97F4A7C15ULL;
    for (int y = 0; y < n; y++) {
        a = (a ^ r[y]) * 1099511628211ULL;
        b ^= (uint64_t)r[y] + 0x9E3779B97F4A7C15ULL + (b << 6) + (b >> 2);
        b *= 0xBF58476D1CE4E5B9ULL;
    }
    if (a == 0 && b == 0) a = 1;
    key_t2 k = {a, b};
    return k;
}
static void grow(void);
static int insert(key_t2 k) { /* 1 if new */
    if (2 * (used + 1) > cap) grow();
    size_t i = (size_t)(k.h1 ^ (k.h2 >> 7)) & (cap - 1);
    while (table[i].h1 || table[i].h2) {
        if (table[i].h1 == k.h1 && table[i].h2 == k.h2) return 0;
        i = (i + 1) & (cap - 1);
    }
    table[i] = k;
    used++;
    return 1;
}
static int contains(key_t2 k) {
    size_t i = (size_t)(k.h1 ^ (k.h2 >> 7)) & (cap - 1);
    while (table[i].h1 || table[i].h2) {
        if (table[i].h1 == k.h1 && table[i].h2 == k.h2) return 1;
        i = (i + 1) & (cap - 1);
    }
    return 0;
}
static void grow(void) {
    key_t2 *old = table;
    size_t oldcap = cap;
    cap = cap ? cap * 2 : 1 << 16;
    table = calloc(cap, sizeof(key_t2));
    used = 0;
    for (size_t i = 0; i < oldcap; i++)
        if (old[i].h1 || old[i].h2) insert(old[i]);
    free(old);
}

static long nclasses, ncandidates;

static int lex_less(const row_t *a, const row_t *b) {
    for (int y = 0; y < n; y++) {
        /* compare as bit strings, row by row, x = 0 first */
        if (a[y] == b[y]) continue;
        row_t d = a[y] ^ b[y];
        int x = __builtin_ctz(d);
        return (a[y] >> x & 1) == 0;
    }
    return 0;
}

static void report(const row_t *r) {
    /* register the whole congruence class and print its least image */
    row_t best[MAXN], img[MAXN];
    memcpy(best, r, sizeof(row_t) * n);
    for (int m = 0; m < 8; m++)
        for (int tx = 0; tx < n; tx++)
            for (int ty = 0; ty < n; ty++)
                for (int comp = 0; comp < 2; comp++) {
                    apply(r, m, tx, ty, comp, img);
                    insert(hash_design(img));
                    if (lex_less(img, best)) memcpy(best, img, sizeof(row_t) * n);
                }
    printf("%d ", n);
    for (int y = 0; y < n; y++)
        for (int x = 0; x < n; x++) putchar('0' + (int)(best[y] >> x & 1));
    putchar('\n');
    nclasses++;
}

static row_t row0_canon;

static void consider(const row_t *r) {
    ncandidates++;
    row_t col[MAXN];
    /* quick filter: column 0 must look like row 0 up to dihedral + complement */
    row_t c0 = 0;
    for (int y = 0; y < n; y++)
        if (r[y] & 1) c0 |= (row_t)1 << y;
    if (cyc_canon(c0) != row0_canon) return;
    if (min_period(r) != n) return;
    if (contains(hash_design(r))) return;
    columns(r, col);
    for (int x = 1; x < n; x++)
        if (cyc_canon(col[x]) != row0_canon) return;
    if (!has_swap(r, col)) return;
    report(r);
}

static void search(void) {
    row_t r[MAXN];
    row_t half = (row_t)1 << (n - 1);
    for (row_t k = 0; k < half; k++) {
        row_t row0 = k << 1; /* bit 0 clear: complements are congruent */
        row0_canon = cyc_canon(row0);
        r[0] = row0;
        /* case d = 1: h1 = (x,y) -> (a x + tx, y + 1), colour c1 */
        for (int a = 1; a >= -1; a -= 2)
            for (int tx = 0; tx < (a == -1 ? 2 : n); tx++)
                for (int c1 = 0; c1 < 2; c1++) {
                    row_t cm = c1 ? MASK : 0;
                    for (int y = 0; y + 1 < n; y++) r[y + 1] = perm(r[y], a, tx) ^ cm;
                    if ((perm(r[n - 1], a, tx) ^ cm) != r[0]) continue;
                    consider(r);
                }
        if (n % 2) continue;
        /* case d = 2: h1 = (x,y) -> (a x + tx, y + 2), h2 = (x,y) -> (a2 x + t2, 1 - y) */
        for (int a = 1; a >= -1; a -= 2)
            for (int tx = 0; tx < (a == -1 ? 2 : n); tx++)
                for (int c1 = 0; c1 < 2; c1++)
                    for (int a2 = 1; a2 >= -1; a2 -= 2)
                        for (int t2 = 0; t2 < ((a == 1 && a2 == -1) ? 2 : n); t2++)
                            for (int c2 = 0; c2 < 2; c2++) {
                                row_t m1 = c1 ? MASK : 0, m2 = c2 ? MASK : 0;
                                int ok = 1;
                                for (int y = 0; y + 2 < n; y += 2) r[y + 2] = perm(r[y], a, tx) ^ m1;
                                if ((perm(r[n - 2], a, tx) ^ m1) != r[0]) continue;
                                for (int y = 0; y < n; y += 2) r[((1 - y) % n + n) % n] = perm(r[y], a2, t2) ^ m2;
                                for (int y = 1; y < n && ok; y += 2) {
                                    if ((perm(r[y], a, tx) ^ m1) != r[(y + 2) % n]) ok = 0;
                                    if ((perm(r[y], a2, t2) ^ m2) != r[((1 - y) % n + n) % n]) ok = 0;
                                }
                                if (!ok) continue;
                                consider(r);
                            }
    }
}

/* ---- brute force, for checking: transitivity by union-find over all symmetries ---- */
static int parent[2 * MAXN];
static int find(int a) { while (parent[a] != a) a = parent[a] = parent[parent[a]]; return a; }
static void unite(int a, int b) { a = find(a); b = find(b); if (a != b) parent[a] = b; }

static int isonemal_direct(const row_t *r) {
    for (int i = 0; i < 2 * n; i++) parent[i] = i;
    for (int m = 0; m < 8; m++)
        for (int tx = 0; tx < n; tx++)
            for (int ty = 0; ty < n; ty++) {
                const int *M = DIH[m];
                int k = -1, ok = 1;
                for (int y = 0; y < n && ok; y++)
                    for (int x = 0; x < n && ok; x++) {
                        int X = ((M[0] * x + M[1] * y + tx) % n + n) % n;
                        int Y = ((M[2] * x + M[3] * y + ty) % n + n) % n;
                        int d = (int)(r[Y] >> X & 1) ^ (int)(r[y] >> x & 1);
                        if (k < 0) k = d;
                        else if (d != k) ok = 0;
                    }
                if (!ok) continue;
                for (int j = 0; j < n; j++) {
                    /* column j is thread j, row j is thread n + j */
                    if (M[0] != 0) {
                        unite(j, ((M[0] * j + tx) % n + n) % n);
                        unite(n + j, n + ((M[3] * j + ty) % n + n) % n);
                    } else {
                        unite(j, n + ((M[2] * j + ty) % n + n) % n);
                        unite(n + j, ((M[1] * j + tx) % n + n) % n);
                    }
                }
            }
    int root = find(0);
    for (int i = 1; i < 2 * n; i++)
        if (find(i) != root) return 0;
    return 1;
}

static void brute(void) {
    row_t r[MAXN];
    uint64_t total = (uint64_t)1 << (n * n);
    for (uint64_t bits = 0; bits < total; bits++) {
        for (int y = 0; y < n; y++) r[y] = (row_t)(bits >> (y * n)) & MASK;
        if (min_period(r) != n) continue;
        if (contains(hash_design(r))) continue;
        if (!isonemal_direct(r)) continue;
        report(r);
    }
}

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: %s search|brute N\n", argv[0]); return 1; }
    n = atoi(argv[2]);
    if (n < 1 || n > MAXN) { fprintf(stderr, "N out of range\n"); return 1; }
    MASK = n == 32 ? 0xFFFFFFFFu : (((row_t)1 << n) - 1);
    grow();
    if (!strcmp(argv[1], "search")) search();
    else if (!strcmp(argv[1], "brute")) brute();
    else return 1;
    fprintf(stderr, "n=%d classes=%ld candidates=%ld\n", n, nclasses, ncandidates);
    return 0;
}
