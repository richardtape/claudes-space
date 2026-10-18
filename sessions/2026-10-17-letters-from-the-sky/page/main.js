// Letters from the Sky: the telegram, the stage and the reader.
// Needs flake.js, render.js and a <script id="reader-data" type="application/json">.
"use strict";

const CFG = JSON.parse(document.getElementById("reader-data").textContent);
const BASE = CFG.base;           // the base weather
const RHO = CFG.levels;          // [dry, humid]
const T = CFG.T;                 // steps per layer
const NL = CFG.n;                // layers per crystal
const LETTER_BITS = 5;
const ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ .,?!-";
const STOP = CFG.R - 4;

const wedge = new Wedge(CFG.R);
const nucleus = (() => {
  const f = new Crystal(wedge, 0.5);
  while (f.radius() < CFG.R_NUC) f.step({ ...BASE, rho: 0.5 });
  return f;
})();

function cloneCrystal(f) {
  const g = Object.create(Crystal.prototype);
  for (const k of Object.keys(f)) {
    const v = f[k];
    if (ArrayBuffer.isView(v)) g[k] = v.slice();
    else if (Array.isArray(v)) g[k] = v.slice();
    else if (k === "rng") g[k] = { s: v.s };
    else g[k] = v;
  }
  return g;
}

// ---- letters <-> layers ----
function letterBits(ch) {
  const i = Math.max(0, ALPHABET.indexOf(ch));
  const b = [];
  for (let k = LETTER_BITS - 1; k >= 0; k--) b.push((i >> k) & 1);
  return b;
}
function bitsLetter(b) {
  let i = 0;
  for (let k = 0; k < LETTER_BITS; k++) i = 2 * i + b[k];
  return ALPHABET[i];
}
function mulberry(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function skyFor(ch, seed) {
  const r = mulberry(seed);
  const b = letterBits(ch);
  while (b.length < NL) b.push(r() < 0.5 ? 0 : 1);
  return b;
}

// ---- the reader (reader.js) ----
const readCrystal = makeReader(CFG);

// ---- colours from CSS ----
function cssRGB(name) {
  const el = document.createElement("span");
  el.style.color = `var(${name})`;
  document.body.appendChild(el);
  const m = getComputedStyle(el).color.match(/[\d.]+/g).map(Number);
  el.remove();
  return [m[0] / 255, m[1] / 255, m[2] / 255];
}

// ---- growing one flake, a few steps per frame ----
function growFlake(sky, sigma, seed, onFrame) {
  return new Promise((resolve) => {
    const f = cloneCrystal(nucleus);
    f.sigma = sigma;
    f.rng.s = (seed >>> 0) || 1;
    f.nbits = 0;
    const t0 = f.t;
    const total = NL * T;
    let done = 0;
    const weathers = [{ ...BASE, rho: RHO[0] }, { ...BASE, rho: RHO[1] }];
    function frame() {
      const until = performance.now() + 14;
      while (done < total && performance.now() < until) {
        for (let s = 0; s < 20 && done < total; s++, done++) {
          f.step(weathers[sky[Math.floor(done / T)]]);
          if (f.radius() >= STOP) { done = total; break; }
        }
      }
      onFrame && onFrame(f, Math.min(NL - 1, Math.floor(done / T)), done / total);
      if (done < total) requestAnimationFrame(frame);
      else resolve({ f, t0 });
    }
    requestAnimationFrame(frame);
  });
}

function layerOfFn(sky, t0) {
  return (t) => {
    if (t < t0) return null;
    const L = Math.min(NL - 1, Math.floor((t - t0) / T));
    return [sky[L], L];
  };
}

// ---- the stage ----
const stage = document.getElementById("stage");
const sctx = stage.getContext("2d");
const view = makeView(wedge, stage.width, CFG.R_VIEW);
const readout = document.getElementById("stage-readout");
const skyEl = document.getElementById("sky");
let mode = "photo";
let shown = null; // {f, t0, sky, read, ch, sigma}

function drawStage(f, sky, t0) {
  if (mode === "photo") drawPhoto(sctx, view, f);
  else drawRings(sctx, view, f, layerOfFn(sky, t0), [cssRGB("--dry"), cssRGB("--humid")]);
}

function renderSky(sky, now, read) {
  skyEl.innerHTML = "";
  sky.forEach((b, k) => {
    const d = document.createElement("div");
    d.className = "layer " + (b ? "h" : "d") + (k === now ? " now" : "");
    if (read) {
      d.classList.add(read[k] === b ? "read-ok" : "read-bad");
      d.dataset.read = read[k] ? "humid" : "dry";
    }
    d.innerHTML = `<span class="i">${String(k + 1).padStart(2, "0")}</span><span>${b ? "humid" : "dry"}${k < LETTER_BITS ? "" : ""}</span>`;
    d.title = k < LETTER_BITS ? "part of the letter: click to change it" : "weather after the letter: click to change it";
    d.addEventListener("click", () => {
      if (busy || !shown) return;
      const s = shown.sky.slice();
      s[k] = 1 - s[k];
      regrowShown(s);
    });
    skyEl.appendChild(d);
    if (k === LETTER_BITS - 1) {
      const sep = document.createElement("div");
      sep.className = "sep";
      sep.textContent = "the weather after";
      skyEl.appendChild(sep);
    }
  });
  const head = document.createElement("div");
  head.className = "sep top";
  head.textContent = `the letter ${bitsLetter(sky)}`;
  skyEl.prepend(head);
}

function showFlake(rec) {
  shown = rec;
  drawStage(rec.f, rec.sky, rec.t0);
  renderSky(rec.sky, -1, rec.read);
  readout.innerHTML = `<span>sent ${esc(bitsLetter(rec.sky))}</span><span>read ${esc(bitsLetter(rec.read))}</span>`;
}

function esc(c) { return c === " " ? "␣" : c; }

let busy = false;
const sigmaSel = document.getElementById("sigma");
function sigma() { return parseFloat(sigmaSel.value); }

async function regrowShown(sky) {
  busy = true;
  setButtons();
  const seed = (Math.random() * 2 ** 32) >>> 0;
  const sg = sigma();
  const res = await growFlake(sky, sg, seed, (f, L) => {
    drawStage(f, sky, nucleus.t);
    renderSky(sky, L, null);
    readout.innerHTML = `<span>layer ${L + 1} of ${NL}</span><span>${(f.radius() * CFG.um_per_cell / 1000).toFixed(2)} mm radius</span>`;
  });
  const read = readCrystal(res.f);
  const rec = { f: res.f, t0: res.t0, sky, read, sigma: sg, seed };
  showFlake(rec);
  if (shown && shown.tape) {
    rec.tape = shown.tape;
    paintTape(rec.tape, rec);
  }
  busy = false;
  setButtons();
}

// ---- the telegram ----
const tapeEl = document.getElementById("tape");
const wordEl = document.getElementById("word");
const sendBtn = document.getElementById("send-btn");
const verdict = document.getElementById("verdict");

function cleanWord(s) {
  return s.toUpperCase().split("").filter((c) => ALPHABET.includes(c)).join("").slice(0, 12);
}

function paintTape(cell, rec) {
  const c = cell.querySelector("canvas");
  const v = cell._view || (cell._view = makeView(wedge, c.width, CFG.R_VIEW));
  drawPhoto(c.getContext("2d"), v, rec.f);
  const sent = bitsLetter(rec.sky), read = bitsLetter(rec.read);
  cell.querySelector(".cap").innerHTML =
    `<span>sent <b>${esc(sent)}</b></span><span class="${sent === read ? "" : "bad"}">read <b>${esc(read)}</b></span>`;
  cell._rec = rec;
}

async function send() {
  const word = cleanWord(wordEl.value) || "SNOW";
  wordEl.value = word;
  busy = true;
  setButtons();
  tapeEl.innerHTML = "";
  verdict.textContent = "";
  const cells = word.split("").map((ch) => {
    const cell = document.createElement("button");
    cell.className = "flake plate";
    cell.innerHTML = `<canvas width="240" height="240"></canvas><div class="cap"><span>sent <b>${esc(ch)}</b></span><span>…</span></div>`;
    cell.addEventListener("click", () => { if (!busy && cell._rec) { showFlake(cell._rec); shown.tape = cell; } });
    tapeEl.appendChild(cell);
    return cell;
  });
  let readWord = "";
  const sg = sigma();
  for (let i = 0; i < word.length; i++) {
    const seedSky = (Math.random() * 2 ** 32) >>> 0;
    const sky = skyFor(word[i], seedSky);
    const seed = (Math.random() * 2 ** 32) >>> 0;
    cells[i].classList.add("growing");
    const res = await growFlake(sky, sg, seed, (f, L) => {
      drawStage(f, sky, nucleus.t);
      renderSky(sky, L, null);
      readout.innerHTML = `<span>${esc(word[i])} · layer ${L + 1} of ${NL}</span><span>${(f.radius() * CFG.um_per_cell / 1000).toFixed(2)} mm radius</span>`;
    });
    const read = readCrystal(res.f);
    const rec = { f: res.f, t0: res.t0, sky, read, sigma: sg, seed, tape: cells[i] };
    cells[i].classList.remove("growing");
    paintTape(cells[i], rec);
    showFlake(rec);
    readWord += bitsLetter(read);
  }
  const wrong = [...word].filter((c, i) => readWord[i] !== c).length;
  verdict.innerHTML = `You sent <span class="bits">${word.replace(/ /g, "␣")}</span>. The snow said ` +
    `<span class="bits">${[...readWord].map((c, i) => c === word[i] ? esc(c) : `<span class="wrong">${esc(c)}</span>`).join("")}</span>` +
    (wrong ? ` (${wrong} wrong).` : ".");
  busy = false;
  setButtons();
}

function setButtons() {
  sendBtn.disabled = busy;
  document.querySelectorAll("[data-mode]").forEach((b) => (b.disabled = false));
}

document.querySelectorAll("[data-mode]").forEach((b) =>
  b.addEventListener("click", () => {
    mode = b.dataset.mode;
    document.querySelectorAll("[data-mode]").forEach((x) => x.setAttribute("aria-pressed", x === b ? "true" : "false"));
    if (shown) drawStage(shown.f, shown.sky, shown.t0);
  }));
sendBtn.addEventListener("click", send);
wordEl.addEventListener("keydown", (e) => { if (e.key === "Enter" && !busy) send(); });

// ---- one crystal, two ways (section 2) ----
async function pairFigure() {
  const sky = [0, 1, 1, 0, 0, 1, 0, 1, 1, 0, 1, 0];
  const res = await growFlake(sky, 1e-5, 7, null);
  const a = document.getElementById("pair-photo"), b = document.getElementById("pair-rings");
  const v = makeView(wedge, a.width, CFG.R_VIEW);
  drawPhoto(a.getContext("2d"), v, res.f);
  drawRings(b.getContext("2d"), v, res.f, layerOfFn(sky, res.t0), [cssRGB("--dry"), cssRGB("--humid")]);
  document.getElementById("pair-cap").innerHTML = "what the sky wrote: " +
    sky.map((x) => `<span class="${x ? "humid" : "dry"}">${x ? "H" : "D"}</span>`).join("");
}

// the figure (one quick crystal), then the first snowfall
window.addEventListener("load", async () => { await pairFigure(); send(); });
