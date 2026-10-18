// The reader that ships in the page: a linear readout of the folded photograph
// (ice share and ice mass at each wedge site within 120 cells), trained in
// model/export_reader.py on crystals grown exactly as the page grows them.
"use strict";

function b64bytes(s) {
  if (typeof atob === "function") return Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
  return Uint8Array.from(Buffer.from(s, "base64"));
}

function makeReader(cfg) {
  const R = cfg.reader;
  const idx = new Uint16Array(b64bytes(R.idx).buffer);
  const ch = b64bytes(R.ch);
  const mu = new Float32Array(b64bytes(R.mu).buffer);
  const sd = new Float32Array(b64bytes(R.sd).buffer);
  const W = new Int8Array(b64bytes(R.W).buffer);
  const scale = Float64Array.from(R.scale);
  const nf = idx.length, no = scale.length, n = no / 2;
  // returns one symbol (0 dry, 1 humid) per layer
  return function read(f) {
    const z = new Float64Array(no);
    for (let j = 0; j < nf; j++) {
      const i = idx[j];
      const v = ch[j] ? f.c[i] * f.a[i] : f.a[i];
      const x = (v - mu[j]) / sd[j];
      const row = j * no;
      for (let o = 0; o < no; o++) z[o] += x * W[row + o];
    }
    const out = [];
    for (let k = 0; k < n; k++) out.push(z[2 * k + 1] * scale[2 * k + 1] > z[2 * k] * scale[2 * k] ? 1 : 0);
    return out;
  };
}

if (typeof module !== "undefined") module.exports = { makeReader };
