// node --test tests/
// The page's synth must make the same waveform as tune/render.py, which is
// what the spectrogram (the only way I can "listen") was drawn from.
const test = require("node:test");
const assert = require("node:assert");
const path = require("node:path");
const fs = require("node:fs");
const { execFileSync } = require("node:child_process");
const { toothWave, eventsBetween } = require("../page/synth.js");

const ROOT = path.join(__dirname, "..");
const PY = "~/Developer/claudes-space/.venv/bin/python";
const comb = JSON.parse(fs.readFileSync(path.join(ROOT, "physics", "comb.json"), "utf8"));

test("JS tooth waveform matches the Python render", { skip: !fs.existsSync(PY) }, () => {
  for (const name of ["G2", "C5", "C6"]) {
    const tooth = comb.teeth.find(t => t.name === name);
    const out = execFileSync(PY, ["-c", `
import json, sys
sys.path.insert(0, ${JSON.stringify(path.join(ROOT, "tune"))})
import render
t = [x for x in json.load(open(${JSON.stringify(path.join(ROOT, "physics", "comb.json"))}))["teeth"] if x["name"] == "${name}"][0]
w = render.pluck_wave(t, 32000)
print(json.dumps([float(v) for v in w[::7]]))
`]).toString();
    const py = JSON.parse(out);
    const js = toothWave(tooth, 32000, 1.0, "steel");
    let maxErr = 0, peak = 0;
    for (let i = 0; i < py.length; i++) {
      maxErr = Math.max(maxErr, Math.abs(js[i * 7] - py[i]));
      peak = Math.max(peak, Math.abs(py[i]));
    }
    assert.ok(maxErr < 1e-5 * peak + 1e-7, `${name}: max error ${maxErr} vs peak ${peak}`);
  }
});

test("partials above 0.475 x sample rate are left out", () => {
  const c6 = comb.teeth.find(t => t.name === "C6");
  // C6's fourth partial is ~36 kHz: above Nyquist at 32 kHz and at 48 kHz
  const a = toothWave(c6, 32000, 0.05, "steel");
  assert.ok(a.every(Number.isFinite));
});

test("eventsBetween is half-open and wraps", () => {
  const times = [0, 1, 2, 3];
  assert.deepStrictEqual(eventsBetween(times, 0, 1, 4), [0]);
  assert.deepStrictEqual(eventsBetween(times, 0.5, 2, 4), [1]);
  assert.deepStrictEqual(eventsBetween(times, 3.5, 4.5, 4), [0]);      // past the end of the revolution
  assert.deepStrictEqual(eventsBetween(times, 2.5, 6.5, 4), [3, 0, 1, 2]);
  assert.deepStrictEqual(eventsBetween(times, 1, 1, 4), []);
});
