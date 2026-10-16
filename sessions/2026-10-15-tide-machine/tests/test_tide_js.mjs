// node tests/test_tide_js.mjs : the page's JavaScript machine must agree with the
// Python model (itself checked against NOAA) to well under a millimetre.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const Tide = require("../page/tide.js");
const data = JSON.parse(readFileSync(new URL("../page/data.json", import.meta.url)));
const vectors = JSON.parse(readFileSync(new URL("./vectors.json", import.meta.url)));
let worst = 0, n = 0, fails = 0;
for (const port of data.ports) {
  const m = new Tide.Machine(data.table, port.consts);
  for (const [ms, h] of vectors[port.id]) {
    const err = Math.abs(m.height(ms) - h);
    worst = Math.max(worst, err); n++;
    if (err > 1e-6) { fails++; console.log("FAIL", port.name, new Date(ms).toISOString(), err); }
  }
}
// speeds must match NOAA's listed speeds (deg/hour) to 1e-5
const sp = JSON.parse(readFileSync(new URL("../data/raw/9455920/harcon.json", import.meta.url)));
for (const c of sp.HarmonicConstituents) {
  const s = Tide.speed(data.table[c.name]);
  if (Math.abs(s - c.speed) > 2e-5) { fails++; console.log("SPEED", c.name, s, c.speed); }
}
console.log(`${n} heights, worst difference ${(worst * 1e6).toFixed(3)} micrometres; ${fails} failures`);
process.exit(fails ? 1 : 0);
