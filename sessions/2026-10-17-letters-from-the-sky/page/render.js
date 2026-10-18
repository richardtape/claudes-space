// Drawing crystals from the wedge model onto a canvas.
//   view = makeView(wedge, px, extent)   // once per canvas size
//   drawPhoto(ctx, view, crystal, theme)  // the photograph: ice lit by its thickness
//   drawRings(ctx, view, crystal, layerOf, theme)  // which layer of sky each site froze in
"use strict";

const SQ3_2 = Math.sqrt(3) / 2;

function cubeRound(qf, rf) {
  const xf = qf, zf = rf, yf = -xf - zf;
  let rx = Math.round(xf), ry = Math.round(yf), rz = Math.round(zf);
  const dx = Math.abs(rx - xf), dy = Math.abs(ry - yf), dz = Math.abs(rz - zf);
  if (dx > dy && dx > dz) rx = -ry - rz;
  else if (dz >= dy) rz = -rx - ry;
  return [rx, rz];
}

// For each pixel of a px x px canvas covering [-extent, extent]^2, the wedge site it shows.
function makeView(w, px, extent) {
  const map = new Int32Array(px * px).fill(-1);
  const cache = new Map();
  for (let j = 0; j < px; j++) {
    const y = extent - (j + 0.5) / px * 2 * extent;
    for (let i = 0; i < px; i++) {
      const x = (i + 0.5) / px * 2 * extent - extent;
      const rf = y / SQ3_2, qf = x - rf / 2;
      const [q, r] = cubeRound(qf, rf);
      const k = q * 8192 + r;
      let id = cache.get(k);
      if (id === undefined) { id = w.index(q, r); if (id === undefined) id = -1; cache.set(k, id); }
      map[j * px + i] = id;
    }
  }
  return { map, px, extent, w, th: new Float32Array(px * px), img: null };
}

const THEMES = {
  dark: { plate: [7, 9, 13], plateMid: [16, 21, 29], ice: [0.80, 0.89, 1.0], glow: [0.95, 0.98, 1.0] },
  light: { plate: [10, 13, 19], plateMid: [22, 28, 38], ice: [0.80, 0.89, 1.0], glow: [0.95, 0.98, 1.0] },
};

function plateColour(theme, i, j, px) {
  const cx = (i / px - 0.5), cy = (j / px - 0.48);
  const v = Math.max(0, 1 - Math.sqrt(cx * cx + cy * cy) * 1.6);
  const p = theme.plate, m = theme.plateMid;
  return [p[0] + (m[0] - p[0]) * v, p[1] + (m[1] - p[1]) * v, p[2] + (m[2] - p[2]) * v];
}

function ensureImage(ctx, view) {
  if (!view.img || view.img.width !== view.px) view.img = ctx.createImageData(view.px, view.px);
  return view.img;
}

// The photograph, in the manner of Bentley's glass plates: a translucent body
// whose brightness follows ice thickness (the ice mass c), bright ridges where the
// thickness changes, bright rims at the edges, and a soft light from the upper left.
// Gradients are taken per lattice cell, so the look does not depend on canvas size.
function drawPhoto(ctx, view, f, theme = THEMES.dark) {
  const { map, px, th, extent } = view;
  const a = f.a, c = f.c;
  for (let k = 0; k < map.length; k++) {
    const id = map[k];
    if (id < 0 || !a[id]) { th[k] = -1; continue; }
    const t = (c[id] - 0.5) / 1.3;
    th[k] = t < 0 ? 0 : t > 1 ? 1 : t;
  }
  const img = ensureImage(ctx, view), D = img.data;
  const tint = [0.80, 0.90, 1.0];
  // per-pixel differences -> per-cell, then to the reference scale the constants were tuned at
  const k = (px / (2 * extent)) / (600 / (2 * 168));
  for (let j = 0; j < px; j++)
    for (let i = 0; i < px; i++) {
      const q = j * px + i, o = 4 * q;
      const pc = plateColour(theme, i, j, px);
      const t0 = th[q];
      const ice = t0 >= 0 ? 1 : 0;
      const at = (ii, jj) => (ii < 0 || jj < 0 || ii >= px || jj >= px) ? -1 : th[jj * px + ii];
      const tl = at(i - 1, j), tr = at(i + 1, j), tu = at(i, j - 1), td = at(i, j + 1);
      const v0 = (x) => (x < 0 ? 0 : x);
      const gx = (v0(tr) - v0(tl)) / 2 * k, gy = (v0(td) - v0(tu)) / 2 * k;
      const ax = ((tr >= 0) - (tl >= 0)) / 2 * k, ay = ((td >= 0) - (tu >= 0)) / 2 * k;
      const edge = Math.min(1, Math.hypot(ax, ay) * 1.5);
      let v;
      if (ice) {
        const ridge = Math.min(1, Math.hypot(gx, gy) * 6);
        let light = (-gx - gy) * 6;
        light = light < -1 ? -1 : light > 1 ? 1 : light;
        v = 0.20 + 0.35 * t0 + 0.18 * light + 0.7 * ridge + 0.75 * edge;
      } else v = 0.75 * edge;
      v = v <= 0 ? 0 : v >= 1 ? 1 : Math.pow(v, 0.85);
      D[o] = pc[0] * (1 - v) + 255 * v * tint[0];
      D[o + 1] = pc[1] * (1 - v) + 255 * v * tint[1];
      D[o + 2] = pc[2] * (1 - v) + 255 * v * tint[2];
      D[o + 3] = 255;
    }
  ctx.putImageData(img, 0, 0);
}

// The growth rings: each ice site coloured by the layer it froze in.
// layerOf(t) -> [symbol, layerIndex] or null for the nucleus; colours[symbol] = [r, g, b].
function drawRings(ctx, view, f, layerOf, colours, theme = THEMES.dark) {
  const { map, px } = view;
  const img = ensureImage(ctx, view), D = img.data;
  for (let j = 0; j < px; j++)
    for (let i = 0; i < px; i++) {
      const k = j * px + i, o = 4 * k, id = map[k];
      if (id < 0 || !f.a[id]) {
        const pc = plateColour(theme, i, j, px);
        D[o] = pc[0]; D[o + 1] = pc[1]; D[o + 2] = pc[2]; D[o + 3] = 255;
        continue;
      }
      const L = layerOf(f.tatt[id]);
      let col, shade;
      if (!L) { col = [0.75, 0.75, 0.78]; shade = 0.6; }
      else { col = colours[L[0]]; shade = L[1] % 2 ? 1.0 : 0.72; }
      D[o] = 255 * col[0] * shade; D[o + 1] = 255 * col[1] * shade; D[o + 2] = 255 * col[2] * shade; D[o + 3] = 255;
    }
  ctx.putImageData(img, 0, 0);
}

if (typeof module !== "undefined") module.exports = { makeView, drawPhoto, drawRings, THEMES, cubeRound };
