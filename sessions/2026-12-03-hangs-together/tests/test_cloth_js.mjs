// node tests/test_cloth_js.mjs : the page's model against Python's.
import { createRequire } from 'module';
import { readFileSync } from 'fs';
const require = createRequire(import.meta.url);
const Cloth = require('../page/cloth.js');
const vectors = JSON.parse(readFileSync(new URL('./vectors.json', import.meta.url)));
const data = JSON.parse(readFileSync(new URL('../page/data.json', import.meta.url)));
let fail = 0;
for (const v of vectors) {
  const D = Cloth.fromString(v.d);
  const a = Cloth.analyse(D);
  const lifted = [...a.lifted.keys()].filter(i => a.lifted[i]);
  const df = Cloth.draft(D);
  if (a.hangs !== v.hangs || a.pieces !== v.pieces || JSON.stringify(lifted) !== JSON.stringify(v.lifted)
      || df.shafts !== v.shafts || df.treadles !== v.treadles) {
    fail++; if (fail < 5) console.log('mismatch', v, a.pieces, lifted, df.shafts, df.treadles);
  }
  // the draft must reproduce the drawdown
  for (let y = 0; y < D.n; y++) for (let x = 0; x < D.n; x++)
    if (df.tieup[df.threading[x]][df.treadling[y]] !== D.d[y * D.n + x]) { fail++; break; }
}
for (const c of data.catalogue) {
  const D = Cloth.fromString(c.d);
  const a = Cloth.analyse(D);
  const want = [...c.top.warps, ...c.top.wefts.map(w => w + c.n)].sort((p, q) => p - q);
  const got = [...a.lifted.keys()].filter(i => a.lifted[i]);
  if (a.pieces !== 2 || JSON.stringify(got) !== JSON.stringify(want)) { fail++; console.log('catalogue mismatch', c.n, c.d.slice(0, 20)); }
}
for (const b of data.book) if (Cloth.analyse(Cloth.fromString(b.d)).hangs !== b.hangs) fail++;
console.log(`${vectors.length} random vectors, ${data.catalogue.length} catalogue, ${data.book.length} swatches: ${fail} failures`);
process.exit(fail ? 1 : 0);
