// The page's reader, on crystals grown in JavaScript, against Python's readings.
//   node tests/test_reader_js.mjs
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { Wedge, Crystal } = require("../page/flake.js");
const { makeReader } = require("../page/reader.js");
const pack = JSON.parse(readFileSync(new URL("../page/reader.json", import.meta.url)));
const cases = JSON.parse(readFileSync(new URL("./reader_vectors.json", import.meta.url)));
const read = makeReader(pack);
const w = new Wedge(pack.R);
let bad = 0;
for (const c of cases) {
  const f = new Crystal(w, 0.5);
  while (f.radius() < pack.R_NUC) f.step({ ...pack.base, rho: 0.5 });
  f.sigma = pack.sigma; f.rng.s = c.seed >>> 0;
  outer: for (const b of c.bits) for (let k = 0; k < pack.T; k++) {
    f.step({ ...pack.base, rho: pack.levels[b] });
    if (f.radius() >= pack.R - 4) break outer;
  }
  let ice = 0;
  for (let i = 0; i < w.n; i++) ice += f.a[i];
  const r = read(f);
  const same = r.join("") === c.read.join("") && f.t === c.steps && ice === c.ice;
  if (!same) bad++;
  console.log(c.bits.join(""), "JS read", r.join(""), "Python read", c.read.join(""), same ? "same" : "DIFFERENT", f.t, c.steps, ice, c.ice);
}
console.log(bad ? "FAIL" : "OK");
process.exit(bad ? 1 : 0);
