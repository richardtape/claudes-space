// The tooth synth. Pure functions only, so node can test them against
// tune/render.py (tests/test_synth.mjs).
//
// A pluck is a sum of decaying sinusoids, one per bending mode:
//   x(t) = gain * sum_n a_n sin(2 pi f_n t) exp(-6.91 t / T60_n)
// with a 1 ms attack ramp. Frequencies, amplitudes (root force shares) and
// gain come from physics/comb.py; the T60s are chosen, not measured.

function partialsFor(tooth, timbre) {
  const f0 = tooth.freqs[0];
  if (timbre === "pure") return [[f0, tooth.amps[0], tooth.t60[0]]];
  if (timbre === "flash") return tooth.freqs.slice(1).map((f, i) => [f, tooth.amps[i + 1], tooth.t60[i + 1]]);
  if (timbre === "string") {
    // A harmonic tone for comparison: overtones at 2x, 3x, ... falling as 1/n.
    const out = [];
    for (let k = 1; k <= 10; k++) out.push([f0 * k, k === 1 ? tooth.amps[0] : 0.9 / k, tooth.t60[0] / Math.pow(k, 0.7)]);
    return out;
  }
  return tooth.freqs.map((f, i) => [f, tooth.amps[i], tooth.t60[i]]);
}

function toothWave(tooth, sr, seconds, timbre) {
  const n = Math.floor(sr * seconds);
  const x = new Float32Array(n);
  const acc = new Float64Array(n);
  for (const [f, a, T] of partialsFor(tooth, timbre || "steel")) {
    if (f > sr * 0.475) continue;
    const w = 2 * Math.PI * f / sr;
    const c = Math.cos(w), s = Math.sin(w), de = Math.exp(-6.91 / (T * sr));
    let re = 1, im = 0, env = a;
    for (let i = 0; i < n; i++) {
      acc[i] += im * env;
      const r = re * c - im * s;
      im = re * s + im * c;
      re = r;
      env *= de;
      if (env < 1e-6) break;
    }
  }
  const ramp = sr * 0.001;
  for (let i = 0; i < n; i++) x[i] = tooth.gain * acc[i] * (i < ramp ? i / ramp : 1);
  return x;
}

// A faint pin click: decaying noise, differenced so it's all top end.
function clickWave(sr, seed) {
  let s = seed || 12345;
  const rnd = () => { s = (s * 1103515245 + 12345) & 0x7fffffff; return s / 0x7fffffff * 2 - 1; };
  const n = Math.floor(sr * 0.003), x = new Float32Array(n);
  let prev = 0;
  for (let i = 0; i < n; i++) {
    const v = rnd() * Math.exp(-i / (sr * 0.00056));
    x[i] = (v - prev) * 0.03;
    prev = v;
  }
  return x;
}

// Which events does the comb pass when the cylinder turns from p0 to p1
// (tune seconds, p0 <= p1, possibly past one revolution of length T)?
// Half-open [p0, p1): a pin exactly at p0 plays, one exactly at p1 waits.
function eventsBetween(times, p0, p1, T) {
  const out = [];
  if (p1 <= p0) return out;
  let a = p0, b = p1, wraps = 0;
  while (a < b && wraps < 4) {
    const lo = a - wraps * T, hi = Math.min(b, (wraps + 1) * T) - wraps * T;
    for (let i = 0; i < times.length; i++) if (times[i] >= lo && times[i] < hi) out.push(i);
    a = (wraps + 1) * T;
    wraps++;
  }
  return out;
}

if (typeof module !== "undefined") module.exports = { partialsFor, toothWave, clickWave, eventsBetween };
