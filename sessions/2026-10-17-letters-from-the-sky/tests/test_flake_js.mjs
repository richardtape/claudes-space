// The JavaScript wedge model against the C full-lattice model, bit for bit.
//   node tests/test_flake_js.mjs
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { Wedge, Crystal, canon } = require("../page/flake.js");
const v = JSON.parse(readFileSync(new URL("./vectors.json", import.meta.url)));

const w = new Wedge(v.R);
const f = new Crystal(w, v.plan[0][0]);
let t0 = Date.now(), steps = 0;
outer: for (const [rho, T] of v.plan) {
  const p = { ...v.base, rho };
  for (let k = 0; k < T; k++) {
    f.step(p); steps++;
    if (f.radius() >= v.R - 4) break outer;
  }
}
let bad = 0, n = 0;
const seen = new Set();
for (const [x, z, t, cq] of v.sites) {
  const i = w.index(x, z);
  n++;
  if (!f.a[i] || f.tatt[i] !== t || Math.round(f.c[i] * 2 ** 40) !== cq) {
    if (bad < 5) console.log("mismatch at", x, z, "C:", t, cq, "JS:", f.a[i], f.tatt[i], Math.round(f.c[i] * 2 ** 40));
    bad++;
  }
  seen.add(i);
}
let extra = 0;
for (let i = 0; i < w.n; i++) if (f.a[i] && !seen.has(i)) extra++;
// total vapour over the open lattice: sum over wedge sites weighted by orbit size
let dsum = 0n;
for (let i = 0; i < w.n; i++) if (f.kind[i] === 1) dsum += BigInt(Math.round(f.d[i] * 2 ** 40)) * BigInt(w.orbit[i]);
console.log(`steps ${steps} (C ${v.steps}), ice sites checked ${n}, mismatches ${bad}, extra JS ice ${extra}, ` +
  `vapour sum ${dsum === BigInt(v.d_sum) ? "equal" : "DIFFERENT " + dsum + " vs " + v.d_sum}, ${Date.now() - t0} ms`);
if (bad || extra || steps !== v.steps || dsum !== BigInt(v.d_sum)) { console.log("FAIL"); process.exit(1); }
console.log("OK");

// with symmetric noise, as the page grows its letters: wedge against wedge
{
  const nz = v.noisy;
  const f = new Crystal(w, 0.5);
  while (f.radius() < 10) f.step({ ...v.base, rho: 0.5 });
  if (f.t !== nz.nucleus_steps) { console.log("nucleus steps differ", f.t, nz.nucleus_steps); process.exit(1); }
  f.sigma = nz.sigma; f.rng.s = nz.seed;
  outer2: for (const [rho, T] of v.plan.slice(1)) {
    for (let k = 0; k < T; k++) { f.step({ ...v.base, rho }); if (f.radius() >= v.R - 4) break outer2; }
  }
  let bad2 = 0, ice = 0;
  for (const [x, z, t, cq] of nz.sites) {
    const i = w.index(x, z);
    if (!f.a[i] || f.tatt[i] !== t || Math.round(f.c[i] * 2 ** 40) !== cq) bad2++;
  }
  for (let i = 0; i < w.n; i++) ice += f.a[i];
  console.log(`noisy: steps ${f.t} (C ${nz.steps}), ice ${ice} (C ${nz.sites.length}), mismatches ${bad2}`);
  if (bad2 || ice !== nz.sites.length || f.t !== nz.steps) { console.log("FAIL"); process.exit(1); }
  console.log("OK");
}
