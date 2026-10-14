// The music box: sound, the drawn mechanism, the crank, and the unrolled cylinder.
(function () {
  const D = window.__DATA__;
  const TEETH = D.comb.teeth;
  const EV = D.tune.events.map(e => ({ t: e[0], tooth: e[1], v: e[2] }));
  const TIMES = EV.map(e => e.t);
  const T = D.tune.duration;                  // one revolution of the cylinder
  const LAST = TIMES[TIMES.length - 1];
  const BARS = D.tune.bars;                   // [{bar, chord, t}]
  const SEC_PER_TURN = 3 * 60 / D.tune.tempo; // one turn of the handle = one bar
  const reduced = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ------------------------------------------------------------------ sound
  const Snd = {
    ctx: null, out: null, bufs: new Map(), live: new Map(), click: null,
    flashes: TEETH.map(() => []),
    ensure() {
      if (this.ctx) { if (this.ctx.state === "suspended") this.ctx.resume(); return this.ctx; }
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      const ctx = new AC();
      const out = ctx.createGain();
      out.gain.value = 0.3;
      const comp = ctx.createDynamicsCompressor();
      comp.threshold.value = -8; comp.knee.value = 8; comp.ratio.value = 3;
      comp.attack.value = 0.003; comp.release.value = 0.25;
      out.connect(comp).connect(ctx.destination);
      const cw = clickWave(ctx.sampleRate, 7);
      this.click = ctx.createBuffer(1, cw.length, ctx.sampleRate);
      this.click.getChannelData(0).set(cw);
      this.ctx = ctx; this.out = out;
      return ctx;
    },
    buffer(key, tooth, timbre) {
      if (this.bufs.has(key)) return this.bufs.get(key);
      const sr = this.ctx.sampleRate;
      const secs = Math.min(5, Math.max(...tooth.t60) * 1.05 + 0.1);
      const w = toothWave(tooth, sr, secs, timbre);
      const b = this.ctx.createBuffer(1, w.length, sr);
      b.getChannelData(0).set(w);
      this.bufs.set(key, b);
      return b;
    },
    // Play one tooth. `voice` names the damper: a new pluck on the same voice
    // stops the old ring with a 15 ms fade, as the damper wire would.
    play(tooth, timbre, when, voice, bufKey, withClick) {
      const ctx = this.ensure();
      if (!ctx) return;
      when = Math.max(when, ctx.currentTime + 0.002);
      const prev = this.live.get(voice);
      if (prev) {
        try {
          prev.g.gain.cancelScheduledValues(when);
          prev.g.gain.setValueAtTime(1, when);
          prev.g.gain.linearRampToValueAtTime(0, when + 0.015);
          prev.s.stop(when + 0.02);
        } catch (e) { /* already stopped */ }
      }
      const s = ctx.createBufferSource();
      s.buffer = this.buffer(bufKey, tooth, timbre);
      const g = ctx.createGain();
      s.connect(g).connect(this.out);
      s.start(when);
      const rec = { s, g };
      this.live.set(voice, rec);
      s.onended = () => { if (this.live.get(voice) === rec) this.live.delete(voice); };
      if (withClick) {
        const c = ctx.createBufferSource();
        c.buffer = this.click;
        const cg = ctx.createGain();
        cg.gain.value = tooth.gain;
        c.connect(cg).connect(this.out);
        c.start(when);
      }
    },
    pluck(i, when) {
      this.play(TEETH[i], "steel", when, "t" + i, "t" + i, true);
      const f = this.flashes[i];
      f.push(when);
      if (f.length > 4) f.shift();
      kick();
    },
  };
  window.MusicBox = { Snd, TEETH };

  // ------------------------------------------------------------------ state
  let pos = 0;              // tune seconds at the comb, 0 <= pos < T
  let mode = "idle";        // idle | wind | crank
  let windCtx0 = 0, windPos0 = 0, nextIdx = 0, timer = null;
  const windBtn = document.getElementById("wind");
  const againBtn = document.getElementById("again");
  const where = document.getElementById("where");

  function idxAtOrAfter(p) {
    let lo = 0, hi = TIMES.length;
    while (lo < hi) { const m = (lo + hi) >> 1; if (TIMES[m] < p) lo = m + 1; else hi = m; }
    return lo;
  }
  function livePos() {
    if (mode === "wind" && Snd.ctx) return Math.min(T, windPos0 + Math.max(0, Snd.ctx.currentTime - windCtx0));
    return pos;
  }
  function wind() {
    const ctx = Snd.ensure();
    if (!ctx) return;
    if (pos >= LAST - 1e-6) pos = 0;
    mode = "wind";
    windCtx0 = ctx.currentTime + 0.06;
    windPos0 = pos;
    nextIdx = idxAtOrAfter(pos);
    clearInterval(timer);
    timer = setInterval(tick, 25);
    tick();
    windBtn.textContent = "Stop";
    windBtn.setAttribute("aria-pressed", "true");
    kick();
  }
  function stopWind() {
    if (mode !== "wind") return;
    pos = livePos();
    if (pos >= T) pos = 0;
    mode = "idle";
    clearInterval(timer);
    timer = null;
    // let what's already plucked ring; cancel anything scheduled ahead
    windBtn.textContent = "Wind it up";
    windBtn.setAttribute("aria-pressed", "false");
  }
  function tick() {
    const ctx = Snd.ctx;
    const horizon = ctx.currentTime + 0.15;
    while (nextIdx < EV.length) {
      const e = EV[nextIdx];
      const when = windCtx0 + (e.t - windPos0);
      if (when > horizon) break;
      Snd.pluck(e.tooth, when);
      nextIdx++;
    }
    if (ctx.currentTime - windCtx0 + windPos0 >= T) { stopWind(); pos = 0; }
  }
  // Turning the handle: dt tune-seconds forward. Pins the comb passes are plucked now.
  function advance(dt) {
    if (!(dt > 0)) return;
    const ctx = Snd.ensure();
    if (mode === "wind") stopWind();
    mode = "crank";
    const p1 = pos + dt;
    const now = ctx ? ctx.currentTime : 0;
    for (const i of eventsBetween(TIMES, pos, p1, T)) Snd.pluck(EV[i].tooth, now + 0.004);
    pos = p1 % T;
    clearTimeout(advance.idle);
    advance.idle = setTimeout(() => { if (mode === "crank") mode = "idle"; windBtn.textContent = "Wind it up"; }, 400);
    kick();
  }
  windBtn.addEventListener("click", () => (mode === "wind" ? stopWind() : wind()));
  againBtn.addEventListener("click", () => {
    const was = mode === "wind";
    stopWind();
    pos = 0;
    if (was) wind(); else kick();
  });

  // ------------------------------------------------------------------ crank
  const crank = document.getElementById("crank");
  const arm = document.getElementById("crank-arm");
  let dragging = false, lastA = 0;
  function angleOf(e) {
    const r = crank.getBoundingClientRect();
    const x = e.clientX - (r.left + r.width / 2), y = e.clientY - (r.top + r.height / 2);
    return { a: Math.atan2(y, x), r: Math.hypot(x, y) };
  }
  crank.addEventListener("pointerdown", e => {
    crank.setPointerCapture(e.pointerId);
    dragging = true;
    lastA = angleOf(e).a;
    Snd.ensure();
    e.preventDefault();
  });
  crank.addEventListener("pointermove", e => {
    if (!dragging) return;
    const { a, r } = angleOf(e);
    if (r < 6) return;
    let d = a - lastA;
    if (d > Math.PI) d -= 2 * Math.PI;
    if (d < -Math.PI) d += 2 * Math.PI;
    lastA = a;
    if (d > 0) advance(Math.min(d, Math.PI / 2) / (2 * Math.PI) * SEC_PER_TURN);
  });
  const endDrag = () => { dragging = false; };
  crank.addEventListener("pointerup", endDrag);
  crank.addEventListener("pointercancel", endDrag);
  crank.addEventListener("keydown", e => {
    if (["ArrowRight", "ArrowDown", "ArrowUp", " ", "Enter"].includes(e.key)) {
      advance(SEC_PER_TURN / 8);
      e.preventDefault();
    }
  });

  // ------------------------------------------------------------------ the drawing
  const box = document.getElementById("box");
  const bctx = box.getContext("2d");
  let G = null;                  // geometry
  let layer = null;              // pre-drawn case, comb and cylinder body
  let dpr = 1;

  function rng(seed) { let s = seed; return () => { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; }; }

  function layoutBox() {
    const w = box.clientWidth || 600;
    const aspect = parseFloat(new URLSearchParams(location.search).get("aspect"));
    const h = Math.round(w * (aspect > 0 ? aspect : w < 560 ? 0.9 : 0.6));
    dpr = Math.min(2, window.devicePixelRatio || 1);
    box.width = Math.round(w * dpr); box.height = Math.round(h * dpr);
    box.style.height = h + "px";
    const m = Math.max(10, w * 0.03);
    const x0 = m + w * 0.055, x1 = w - m - w * 0.055;
    const cy = h * 0.255, R = h * 0.15;
    const n = TEETH.length;
    const span = x1 - x0 - 8;
    const p = span / n;
    const tipY = cy + R * 0.9;
    const maxL = h - m - tipY - Math.max(26, h * 0.1);
    G = { w, h, m, x0, x1, cy, R, n, p, tipY, maxL,
          tx: i => x0 + 4 + p * (i + 0.5),
          tw: Math.max(2, p * 0.62),
          len: i => TEETH[i].L_mm / 40 * maxL };
    drawLayer();
    kick();
  }

  function drawLayer() {
    const { w, h, m, x0, x1, cy, R, n, p, tipY } = G;
    layer = document.createElement("canvas");
    layer.width = box.width; layer.height = box.height;
    const c = layer.getContext("2d");
    c.scale(dpr, dpr);
    // rosewood
    c.fillStyle = "#2c1716"; c.fillRect(0, 0, w, h);
    const r = rng(42);
    for (let k = 0; k < 70; k++) {
      const y0 = r() * h, amp = 2 + r() * 7, fr = 0.004 + r() * 0.01, ph = r() * 6;
      c.strokeStyle = r() < 0.5 ? "rgba(84,40,34,0.35)" : "rgba(14,6,6,0.35)";
      c.lineWidth = 0.6 + r() * 1.6;
      c.beginPath();
      for (let x = 0; x <= w; x += 8) {
        const y = y0 + amp * Math.sin(x * fr + ph) + 3 * Math.sin(x * fr * 3.1 + ph * 2);
        x ? c.lineTo(x, y) : c.moveTo(x, y);
      }
      c.stroke();
    }
    // recessed bed
    c.fillStyle = "rgba(0,0,0,0.22)";
    roundRect(c, m, m * 0.7, w - 2 * m, h - 1.4 * m, 6); c.fill();
    // comb base: its edge follows the tooth roots
    const roots = [];
    for (let i = 0; i < n; i++) roots.push(tipY + G.len(i));
    const bottom = h - m * 0.9;
    const bg = c.createLinearGradient(0, Math.min(...roots), 0, bottom);
    bg.addColorStop(0, "#9aa3a8"); bg.addColorStop(1, "#5f676c");
    c.fillStyle = bg;
    c.beginPath();
    c.moveTo(x0 + 2, bottom);
    c.lineTo(x0 + 2, roots[0]);
    for (let i = 0; i < n; i++) {
      const xa = G.tx(i) - p / 2, xb = G.tx(i) + p / 2;
      c.lineTo(xa, roots[i]); c.lineTo(xb, roots[i]);
    }
    c.lineTo(x1 - 2, roots[n - 1]);
    c.lineTo(x1 - 2, bottom);
    c.closePath(); c.fill();
    // screws
    for (const fx of [0.12, 0.5, 0.88]) {
      const sx = x0 + (x1 - x0) * fx, sy = bottom - Math.max(9, (bottom - Math.max(...roots)) * 0.45);
      const sr = Math.max(4, w * 0.008);
      const sg = c.createRadialGradient(sx - sr * 0.3, sy - sr * 0.3, 1, sx, sy, sr);
      sg.addColorStop(0, "#e2e6e8"); sg.addColorStop(1, "#5c6368");
      c.fillStyle = sg; c.beginPath(); c.arc(sx, sy, sr, 0, 7); c.fill();
      c.strokeStyle = "#3b4044"; c.lineWidth = 1.2;
      c.beginPath(); c.moveTo(sx - sr * 0.7, sy + sr * 0.2); c.lineTo(sx + sr * 0.7, sy - sr * 0.2); c.stroke();
    }
    // tuning marks scratched on the base
    c.fillStyle = "rgba(34,38,42,0.72)";
    c.font = `${Math.max(8, Math.min(11, p * 0.42))}px "Old Standard TT", Georgia, serif`;
    c.textAlign = "center";
    for (let i = 0; i < n; i++) {
      const nm = TEETH[i].name.replace("b", "♭").replace("#", "♯");
      if (p >= 17 || /^C\d/.test(TEETH[i].name)) c.fillText(nm, G.tx(i), roots[i] + 13);
    }
    // lead under the bass teeth
    for (let i = 0; i < n; i++) {
      const lr = TEETH[i].lead_ratio;
      if (!lr) continue;
      const L = G.len(i), lw = Math.min(G.p * 0.96, G.tw * (1.3 + 0.55 * Math.min(lr, 3.4) / 3.4));
      c.fillStyle = "#3d4043";
      roundRect(c, G.tx(i) - lw / 2, tipY + L * 0.5, lw, L * 0.45, Math.min(2, lw / 3)); c.fill();
      c.strokeStyle = "rgba(0,0,0,0.35)"; c.lineWidth = 0.8; c.stroke();
    }
    // teeth
    for (let i = 0; i < n; i++) {
      const x = G.tx(i) - G.tw / 2, L = G.len(i);
      const tg = c.createLinearGradient(x, 0, x + G.tw, 0);
      tg.addColorStop(0, "#8f989d"); tg.addColorStop(0.45, "#dfe4e6"); tg.addColorStop(1, "#89939a");
      c.fillStyle = tg;
      c.fillRect(x, tipY - 3, G.tw, L + 4);
    }
    // bearing blocks and axle
    const bw = w * 0.04;
    for (const bx of [x0 - bw, x1]) {
      const g2 = c.createLinearGradient(0, cy - R * 1.3, 0, cy + R * 1.3);
      g2.addColorStop(0, "#7a5a22"); g2.addColorStop(0.4, "#d1a650"); g2.addColorStop(1, "#5b3f12");
      c.fillStyle = g2;
      roundRect(c, bx, cy - R * 1.28, bw, R * 2.56, 3); c.fill();
    }
    c.fillStyle = "#9aa3a8";
    c.fillRect(x1 + bw, cy - 3, w - (x1 + bw), 6);
    // the cylinder
    const cg = c.createLinearGradient(0, cy - R, 0, cy + R);
    cg.addColorStop(0, "#4a3210"); cg.addColorStop(0.16, "#8f6a28"); cg.addColorStop(0.36, "#e9c87a");
    cg.addColorStop(0.46, "#f7e2a4"); cg.addColorStop(0.62, "#c99a45"); cg.addColorStop(0.88, "#7a5419");
    cg.addColorStop(1, "#3d2a0c");
    c.fillStyle = cg;
    c.fillRect(x0, cy - R, x1 - x0, 2 * R);
    c.fillStyle = "rgba(60,40,10,0.55)";
    c.fillRect(x0, cy - R, 4, 2 * R); c.fillRect(x1 - 4, cy - R, 4, 2 * R);
  }

  function roundRect(c, x, y, w, h, r) {
    c.beginPath();
    c.moveTo(x + r, y); c.lineTo(x + w - r, y); c.quadraticCurveTo(x + w, y, x + w, y + r);
    c.lineTo(x + w, y + h - r); c.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    c.lineTo(x + r, y + h); c.quadraticCurveTo(x, y + h, x, y + h - r);
    c.lineTo(x, y + r); c.quadraticCurveTo(x, y, x + r, y); c.closePath();
  }

  function drawBox(p, now) {
    const c = bctx;
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.drawImage(layer, 0, 0);
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    const { cy, R, p: pitch } = G;
    const pr = Math.max(1.3, Math.min(3.2, pitch * 0.15));
    // pins on the visible half of the cylinder
    for (let k = 0; k < EV.length; k++) {
      let d = TIMES[k] - p;
      d = ((d % T) + T) % T;
      if (d >= T / 2) continue;
      const ang = 2 * Math.PI * d / T;           // 0 at the comb, pi at the far edge
      const y = cy + R * Math.cos(ang);
      const sq = Math.sin(ang);
      const x = G.tx(EV[k].tooth);
      const shade = 0.35 + 0.65 * Math.pow(sq, 0.6);
      c.fillStyle = `rgba(32,30,28,${0.9 * shade})`;
      c.beginPath(); c.ellipse(x, y, pr, Math.max(pr * 0.35, pr * sq), 0, 0, 7); c.fill();
      c.fillStyle = `rgba(255,250,235,${0.55 * shade})`;
      c.beginPath(); c.arc(x - pr * 0.3, y - pr * 0.3 * sq, pr * 0.35, 0, 7); c.fill();
    }
    // teeth just plucked catch the light
    let active = false;
    for (let i = 0; i < TEETH.length; i++) {
      let tf = -1;
      for (const f of Snd.flashes[i]) if (f <= now && f > tf) tf = f;
      if (tf < 0) continue;
      const k = Math.exp(-(now - tf) / 0.28);
      if (k < 0.02) continue;
      active = true;
      const x = G.tx(i), L = G.len(i);
      c.fillStyle = `rgba(255,246,222,${0.7 * k})`;
      c.fillRect(x - G.tw / 2, G.tipY - 3, G.tw, L + 4);
      if (!reduced) {
        const gl = c.createRadialGradient(x, G.tipY, 0, x, G.tipY, 14);
        gl.addColorStop(0, `rgba(255,236,190,${0.55 * k})`); gl.addColorStop(1, "rgba(255,236,190,0)");
        c.fillStyle = gl; c.beginPath(); c.arc(x, G.tipY, 14, 0, 7); c.fill();
      }
    }
    return active;
  }

  // tap a tooth to hear it alone
  box.addEventListener("pointerdown", e => {
    const r = box.getBoundingClientRect();
    const x = e.clientX - r.left, y = e.clientY - r.top;
    if (y < G.tipY - 6) return;
    const i = Math.floor((x - G.x0 - 4) / G.p);
    if (i < 0 || i >= TEETH.length) return;
    if (y > G.tipY + G.len(i) + 18) return;
    const ctx = Snd.ensure();
    if (ctx) Snd.pluck(i, ctx.currentTime);
  });

  // ------------------------------------------------------------------ the unrolled cylinder
  const pins = document.getElementById("pins");
  const pctx = pins.getContext("2d");
  let P = null, pinLayer = null;
  function cssVar(n) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim(); }
  function layoutPins() {
    const w = pins.clientWidth || 600;
    const strip = w >= 700 ? 12 : w >= 480 ? 9 : 7;
    const rows = Math.ceil(T / strip);
    const lane = w >= 700 ? 3.4 : 2.9;
    const top = 24;
    const rowH = top + lane * TEETH.length + 14;
    const h = Math.ceil(rows * rowH);
    pins.width = Math.round(w * dpr); pins.height = Math.round(h * dpr);
    pins.style.height = h + "px";
    const padL = 28, padR = 4;
    P = { w, h, strip, rows, lane, top, rowH, padL, padR,
          x: t => padL + ((t % strip) / strip) * (w - padL - padR),
          row: t => Math.min(rows - 1, Math.floor(t / strip)),
          y: (row, i) => row * rowH + top + (TEETH.length - 1 - i) * lane + lane / 2 };
    drawPinLayer();
  }
  function drawPinLayer() {
    pinLayer = document.createElement("canvas");
    pinLayer.width = pins.width; pinLayer.height = pins.height;
    const c = pinLayer.getContext("2d");
    c.scale(dpr, dpr);
    const ink = cssVar("--ink"), soft = cssVar("--ink-soft"), faint = cssVar("--ink-faint"),
          grid = cssVar("--grid"), steel = cssVar("--mark-steel");
    const { w, rows, rowH, top, lane, padL, padR } = P;
    c.font = '12px "Old Standard TT", Georgia, serif';
    for (let r = 0; r < rows; r++) {
      const y0 = r * rowH + top;
      const tEnd = Math.min(T, (r + 1) * P.strip);
      const xEnd = P.x(r * P.strip) + (tEnd - r * P.strip) / P.strip * (w - padL - padR);
      // C lanes as guides
      c.strokeStyle = grid; c.lineWidth = 1;
      TEETH.forEach((t, i) => {
        if (!/^C\d/.test(t.name)) return;
        const y = Math.round(P.y(r, i)) + 0.5;
        c.beginPath(); c.moveTo(padL, y); c.lineTo(xEnd, y); c.stroke();
        c.fillStyle = faint; c.textAlign = "right"; c.fillText(t.name, padL - 5, y + 4);
      });
      // bar lines, numbers, chords
      for (const b of BARS) {
        if (P.row(b.t + 1e-9) !== r && !(b.t === r * P.strip)) continue;
        const x = Math.round(P.x(b.t)) + 0.5;
        c.strokeStyle = faint; c.beginPath(); c.moveTo(x, y0 - 4); c.lineTo(x, y0 + lane * TEETH.length); c.stroke();
        const num = String(b.bar), ch = b.chord.replace("b", "♭");
        const wNum = c.measureText(num).width;
        c.font = 'italic 12px "Old Standard TT", Georgia, serif';
        const wCh = c.measureText(ch).width;
        c.font = '12px "Old Standard TT", Georgia, serif';
        // labels sit right of the bar line, or left of it if they'd run off the strip
        const lx = x + 3 + wNum + 6 + wCh > w - 2 ? x - 3 - wCh - 6 - wNum : x + 3;
        c.textAlign = "left";
        c.fillStyle = soft; c.fillText(num, lx, y0 - 8);
        c.fillStyle = ink; c.font = 'italic 12px "Old Standard TT", Georgia, serif';
        c.fillText(ch, lx + wNum + 6, y0 - 8);
        c.font = '12px "Old Standard TT", Georgia, serif';
      }
    }
    const rad = Math.max(1.5, lane * 0.6);
    for (const e of EV) {
      const r = P.row(e.t);
      c.fillStyle = e.v ? steel : soft;
      c.beginPath(); c.arc(P.x(e.t), P.y(r, e.tooth), e.v ? rad * 1.15 : rad, 0, 7); c.fill();
    }
  }
  function drawPins(p) {
    const c = pctx;
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.clearRect(0, 0, pins.width, pins.height);
    c.drawImage(pinLayer, 0, 0);
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (p <= 0 && mode === "idle") return;
    const r = P.row(p), x = P.x(p);
    const y0 = r * P.rowH + P.top - 4, y1 = r * P.rowH + P.top + P.lane * TEETH.length + 2;
    c.strokeStyle = cssVar("--accent"); c.lineWidth = 2;
    c.beginPath(); c.moveTo(x, y0); c.lineTo(x, y1); c.stroke();
  }
  pins.addEventListener("click", e => {
    const rct = pins.getBoundingClientRect();
    const x = e.clientX - rct.left, y = e.clientY - rct.top;
    const row = Math.max(0, Math.min(P.rows - 1, Math.floor(y / P.rowH)));
    const t = row * P.strip + Math.max(0, (x - P.padL) / (P.w - P.padL - P.padR)) * P.strip;
    const was = mode === "wind";
    stopWind();
    pos = Math.max(0, Math.min(LAST, t));
    if (was) wind(); else kick();
  });

  // ------------------------------------------------------------------ loop
  let running = false, lastShownBar = -1, visBox = true, visPins = true;
  function kick() { if (!running) { running = true; requestAnimationFrame(frame); } }
  function frame() {
    const p = livePos();
    const now = Snd.ctx ? Snd.ctx.currentTime : 0;
    const active = visBox ? drawBox(p, now) : false;
    if (visPins) drawPins(p);
    arm.setAttribute("transform", `rotate(${(p / SEC_PER_TURN * 360) % 360} 50 50)`);
    let bar = 1;
    for (const b of BARS) if (b.t <= p + 1e-6) bar = b.bar;
    if (bar !== lastShownBar) { where.textContent = `Bar ${bar} of ${BARS.length}`; lastShownBar = bar; }
    if (mode !== "idle" || active) requestAnimationFrame(frame);
    else running = false;
  }
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(es => { for (const e of es) { if (e.target === box) visBox = e.isIntersecting; else visPins = e.isIntersecting; } kick(); })
      .observe(box);
    new IntersectionObserver(es => { for (const e of es) visPins = e.isIntersecting; kick(); }).observe(pins);
  }
  function relayout() { layoutBox(); layoutPins(); kick(); }
  let rz;
  window.addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(relayout, 120); });
  if (window.matchMedia) matchMedia("(prefers-color-scheme: dark)").addEventListener?.("change", () => { drawPinLayer(); kick(); });
  relayout();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(relayout);

  // A still for thumbnails: ?still=<seconds> draws that moment with a few teeth lit.
  const still = new URLSearchParams(location.search).get("still");
  if (still !== null) {
    pos = parseFloat(still) || 0;
    const fake = 1e9;
    Snd.ctx = { currentTime: fake, state: "running" };
    for (const i of eventsBetween(TIMES, Math.max(0, pos - 0.5), pos + 0.001, T)) Snd.flashes[EV[i].tooth].push(fake - (pos - EV[i].t));
    relayout();
  }
})();
