// The machine: cranks, slotted yokes, pulleys, one wire, a pen and a paper roll.
// Everything it draws comes from Tide.Machine (page/tide.js) and DATA (page/data.json).
(function () {
  "use strict";
  const DATA = window.TIDE_DATA;
  const ZONES = {
    "8443970": "America/New_York", "8410140": "America/New_York", "8447930": "America/New_York",
    "9414290": "America/Los_Angeles", "9447130": "America/Los_Angeles", "9455920": "America/Anchorage",
    "8729840": "America/Chicago", "1612340": "Pacific/Honolulu", "8771450": "America/Chicago",
    "8724580": "America/New_York",
  };
  const SPEEDS = [
    { label: "An hour a second", hps: 1, window: 72 },
    { label: "Six hours", hps: 6, window: 240 },
    { label: "A day a second", hps: 24, window: 720 },
  ];
  const HOUR = 3600000;
  const COL = {
    brass: "#c39a45", brassDark: "#7c5f22", brassHi: "#e3c57c", steel: "#7f8b92", steelDark: "#4a565d",
    wire: "#ece6d2", label: "#cdbd93", labelOff: "#6b767c", roll: "#eef1ea", rollGrid: "#d3e1db",
    rollGrid2: "#a7c0b7", rollInk: "#41505c", pen: "#b0306a", sea: "#1f6fa6", all: "#8d979c",
  };

  const qs = new URLSearchParams(location.search);
  const THUMB = qs.has("thumb");
  if (THUMB) document.documentElement.classList.add("thumb");

  // ---------------------------------------------------------------- weather
  const W0 = Date.parse("2025-01-01T00:00:00Z");
  function decodeWeather(port) {
    const w = port.weather;
    const bin = atob(w.b64);
    const out = new Float32Array(bin.length);
    for (let i = 0; i < bin.length; i++) {
      let b = bin.charCodeAt(i);
      if (b > 127) b -= 256;
      out[i] = b === -128 ? NaN : b * w.step_m;
    }
    return out;
  }

  // ---------------------------------------------------------------- state
  const ports = DATA.ports;
  const S = {
    port: 0, machine: null, mask: null, k: 0, speed: 0, running: true,
    t: Date.now(), weather: null, fullHourly: null, scale: null, layout: null,
  };
  if (qs.get("port")) S.port = Math.max(0, ports.findIndex(p => p.name.toLowerCase().replace(/ /g, "") === qs.get("port")));
  if (qs.get("still")) { S.t = Date.parse(qs.get("still")); S.running = false; }
  const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reduce) S.running = false;

  const el = id => document.getElementById(id);
  const canvas = el("bank");
  const ctx = canvas.getContext("2d");

  function setPort(i) {
    S.port = i;
    const p = ports[i];
    S.machine = new Tide.Machine(DATA.table, p.consts);
    S.k = p.consts.length;
    S.mask = new Array(S.k).fill(true);
    if (qs.get("k") && i === S.port && !S.kApplied) {
      S.kApplied = true;
      S.mask = S.mask.map((_, j) => j < +qs.get("k"));
    }
    S.weather = decodeWeather(p);
    S.fullHourly = null;
    // vertical scale of the roll: the year's highest and lowest water, plus room for weather
    let lo = 0, hi = 0;
    const y0 = Date.UTC(2026, 0, 1);
    for (let h = 0; h < 8760; h += 1) {
      const v = S.machine.height(y0 + h * HOUR);
      if (v < lo) lo = v;
      if (v > hi) hi = v;
    }
    const pad = Math.max(0.12, 0.12 * (hi - lo));
    S.scale = { lo: lo - pad, hi: hi + pad };
    document.querySelectorAll(".ports button").forEach((b, j) => b.setAttribute("aria-pressed", j === i ? "true" : "false"));
    const r = el("engaged");
    r.max = S.k; r.value = S.mask.filter(Boolean).length;
    layout();
    updateStats();
    draw();
  }

  function fullAtHour(i) {
    if (!S.fullHourly) {
      const n = S.weather.length;
      const a = new Float32Array(n);
      for (let j = 0; j < n; j++) a[j] = S.machine.height(W0 + j * HOUR);
      S.fullHourly = a;
    }
    return S.fullHourly[i];
  }

  // ---------------------------------------------------------------- layout
  function layout() {
    const W = canvas.parentElement.clientWidth;
    const N = S.machine.names.length;
    const narrow = W < 560;
    let w = N > 60 ? (narrow ? 25 : 34) : (narrow ? 34 : 46);
    if (THUMB) w = N > 60 ? 30 : 44;
    const padX = 6;
    let perRow = Math.max(4, Math.floor((W - 2 * padX) / w - 1.6));
    const rows = Math.ceil(N / perRow);
    perRow = Math.ceil(N / rows);
    // then widen the units so the bank fills the frame
    w = Math.min(N > 60 ? 44 : 62, (W - 2 * padX) / (perRow + 1.6));
    const Rd = 0.42 * w, r = 0.25 * w, travel = 0.85 * Rd;
    const labelH = N > 60 ? 12 : 15;
    const rowH = labelH + 2 * Rd + 0.14 * w + r + travel + r + 2 + travel + r + 0.28 * w;
    const top = 6;
    const sizes = [];
    for (let i = 0; i < rows; i++) sizes.push(perRow);
    sizes[0] = N - perRow * (rows - 1);
    // the last row runs left to right and ends at the right; work upward from it
    const xL = padX + r + 2;
    const R = [];
    let E = xL + (perRow + 0.5) * w;
    let idx = N;
    for (let ri = rows - 1; ri >= 0; ri--) {
      const dir = ((rows - 1 - ri) % 2 === 0) ? 1 : -1;
      const n = sizes[ri];
      idx -= n;
      const G = E - dir * (n + 0.5) * w;
      const yTop = top + ri * rowH;
      const cy = yTop + labelH + Rd + 1;
      const yI = cy + Rd + 0.14 * w + r;
      const yP = yI + travel + 2 * r + 2;
      R[ri] = { dir, n, G, E, cy, yI, yP, first: idx, units: [] };
      for (let j = 0; j < n; j++) R[ri].units.push({ i: idx + j, x: G + dir * (j + 1) * w });
      E = G;
    }
    // order along a summing wire doesn't matter, so seat the pulleys in reading
    // order: largest at the top left
    let seat = 0;
    for (const row of R) [...row.units].sort((a, b) => a.x - b.x).forEach(u => { u.i = seat++; });
    const bankH = top + rows * rowH;
    const paperTop = bankH + 14;
    const paperH = THUMB ? 150 : (narrow ? 170 : 220);
    const H = paperTop + paperH + 6;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(W * dpr);
    canvas.height = Math.round(H * dpr);
    canvas.style.height = H + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const last = R[rows - 1];
    S.layout = { W, H, w, Rd, r, travel, labelH, rows: R, paperTop, paperH, padX,
                 xPen: last.E + r, maxAmp: Math.max(...S.machine.H) };
  }

  // ---------------------------------------------------------------- drawing
  function circle(x, y, rad, fill, stroke, lw) {
    ctx.beginPath(); ctx.arc(x, y, rad, 0, 2 * Math.PI);
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw || 1; ctx.stroke(); }
  }

  function draw() {
    const L = S.layout;
    if (!L) return;
    ctx.clearRect(0, 0, L.W, L.H);
    const cr = S.machine.cranks(S.t);
    const maxA = L.maxAmp;
    const disp = new Float64Array(cr.length);   // pulley rise in px
    const font = L.labelH > 12 ? 11 : 9.5;
    ctx.font = `${font}px "Old Standard TT", Georgia, serif`;
    ctx.textAlign = "center";

    for (const row of L.rows) {
      // frame rails: the axle line and the idler line
      ctx.strokeStyle = "rgba(255,255,255,0.06)"; ctx.lineWidth = 6;
      const xa = Math.min(row.G, row.E) - L.w * 0.3, xb = Math.max(row.G, row.E) + L.w * 0.3;
      ctx.beginPath(); ctx.moveTo(xa, row.cy); ctx.lineTo(xb, row.cy); ctx.stroke();
      ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(xa, row.yI); ctx.lineTo(xb, row.yI); ctx.stroke();

      for (const u of row.units) {
        const on = S.mask[u.i];
        const a = cr[u.i].a;
        const rr = on ? L.travel * cr[u.i].r / maxA : 0;
        const pinX = u.x + rr * Math.sin(a);
        const d = rr * Math.cos(a);
        disp[u.i] = d;
        const pinY = row.cy - d;
        // label, shrunk to fit its unit
        const name = S.machine.names[u.i];
        const tw = ctx.measureText(name).width;
        ctx.fillStyle = on ? COL.label : COL.labelOff;
        if (tw > L.w - 3) {
          ctx.save();
          ctx.translate(u.x, row.cy - L.Rd - 4);
          ctx.scale((L.w - 3) / tw, 1);
          ctx.fillText(name, 0, 0);
          ctx.restore();
        } else ctx.fillText(name, u.x, row.cy - L.Rd - 4);
        // crank disc
        circle(u.x, row.cy, L.Rd, on ? COL.brass : COL.steelDark, on ? COL.brassDark : "#3a454b", 1.2);
        circle(u.x, row.cy, L.Rd * 0.72, null, on ? "rgba(90,66,20,0.55)" : "rgba(0,0,0,0.25)", 0.8);
        // a notch on the rim so even a tiny crank shows it turning
        ctx.strokeStyle = on ? COL.brassDark : "#3a454b"; ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(u.x + L.Rd * 0.72 * Math.sin(a), row.cy - L.Rd * 0.72 * Math.cos(a));
        ctx.lineTo(u.x + L.Rd * Math.sin(a), row.cy - L.Rd * Math.cos(a));
        ctx.stroke();
        // spoke to the pin
        ctx.strokeStyle = on ? COL.brassDark : "#3a454b"; ctx.lineWidth = 1.4;
        ctx.beginPath(); ctx.moveTo(u.x, row.cy); ctx.lineTo(pinX, pinY); ctx.stroke();
        // slotted yoke riding on the pin, and its rod down to the pulley
        const yy = pinY;
        ctx.fillStyle = on ? COL.steel : "#556168";
        ctx.fillRect(u.x - L.Rd - 2, yy - 2.2, 2 * L.Rd + 4, 4.4);
        ctx.fillStyle = "#2a353b";
        ctx.fillRect(u.x - L.Rd + 1, yy - 0.7, 2 * L.Rd - 2, 1.4);
        circle(pinX, pinY, 2.1, "#1c2328");
        const py = row.yP - d;
        ctx.strokeStyle = on ? COL.steel : "#556168"; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(u.x, yy + 2); ctx.lineTo(u.x, py); ctx.stroke();
        circle(u.x, row.cy, 2, "#2a2a22");
        u.py = py;
      }
      // idlers sit between units, and one closes the row
      row.idlers = [];
      for (let j = 0; j <= row.n; j++) row.idlers.push(row.G + row.dir * (j + 0.5) * L.w);
    }

    // the wire: down from the anchor, under every moving pulley, over every idler
    ctx.strokeStyle = COL.wire; ctx.lineWidth = 1.3; ctx.lineJoin = "round";
    ctx.beginPath();
    const r0 = L.rows[0];
    ctx.moveTo(r0.G - r0.dir * L.r, r0.cy - L.Rd);
    let penX = 0;
    for (const row of L.rows) {
      const d = row.dir;
      // the guide pulley at the head of the row (fixed)
      if (d > 0) ctx.arc(row.G, row.yP, L.r, Math.PI, 0, true); else ctx.arc(row.G, row.yP, L.r, 0, Math.PI, false);
      for (let j = 0; j <= row.n; j++) {
        const xi = row.idlers[j];
        if (d > 0) ctx.arc(xi, row.yI, L.r, Math.PI, 2 * Math.PI, false); else ctx.arc(xi, row.yI, L.r, 2 * Math.PI, Math.PI, true);
        if (j < row.n) {
          const u = row.units[j];
          if (d > 0) ctx.arc(u.x, u.py, L.r, Math.PI, 0, true); else ctx.arc(u.x, u.py, L.r, 0, Math.PI, false);
        }
      }
      penX = row.idlers[row.n] + d * L.r;
    }
    // finally down to the pen
    const hNow = S.machine.height(S.t, S.mask);
    const yPen = paperY(hNow);
    ctx.lineTo(penX, yPen - 7);
    ctx.stroke();

    // pulleys and idlers over the wire
    for (const row of L.rows) {
      circle(row.G, row.yP, L.r, "#3b474e", "#59656c", 1);
      circle(row.G, row.yP, 1.8, "#1c2328");
      for (const xi of row.idlers) { circle(xi, row.yI, L.r, "#3b474e", "#59656c", 1); circle(xi, row.yI, 1.8, "#1c2328"); }
      for (const u of row.units) {
        const on = S.mask[u.i];
        circle(u.x, u.py, L.r, on ? COL.brassHi : "#5d686e", on ? COL.brassDark : "#3a454b", 1);
        circle(u.x, u.py, L.r * 0.35, on ? COL.brassDark : "#3a454b");
      }
      // anchor clamp for the first row
    }
    ctx.fillStyle = "#59656c";
    ctx.fillRect(r0.G - r0.dir * L.r - 5, r0.cy - L.Rd - 6, 10, 5);

    drawPaper(penX, yPen, hNow);
  }

  function paperY(h) {
    const L = S.layout;
    const top = L.paperTop + 22, bot = L.paperTop + L.paperH - 8;
    return bot - (h - S.scale.lo) / (S.scale.hi - S.scale.lo) * (bot - top);
  }

  function drawPaper(xNow, yPen, hNow) {
    const L = S.layout;
    const x0 = L.padX, x1 = L.W - L.padX;
    const top = L.paperTop, bot = L.paperTop + L.paperH;
    const sp = SPEEDS[S.speed];
    const pxPerHour = (xNow - x0) / sp.window;
    const tx = t => xNow - (S.t - t) / HOUR * pxPerHour;
    ctx.save();
    ctx.fillStyle = COL.roll;
    ctx.fillRect(x0, top, x1 - x0, bot - top);
    ctx.beginPath(); ctx.rect(x0, top, x1 - x0, bot - top); ctx.clip();

    // height grid
    const range = S.scale.hi - S.scale.lo;
    const pxPerM = (L.paperH - 30) / range;
    const stepM = [0.05, 0.1, 0.25, 0.5, 1, 2].find(st => st * pxPerM >= 24) || 2;
    ctx.font = '11px "Old Standard TT", Georgia, serif';
    ctx.textAlign = "left";
    for (let v = Math.ceil(S.scale.lo / stepM) * stepM; v <= S.scale.hi; v += stepM) {
      const y = Math.round(paperY(v)) + 0.5;
      ctx.strokeStyle = Math.abs(v) < 1e-9 ? COL.rollGrid2 : COL.rollGrid; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x1, y); ctx.stroke();
      if (y > top + 26 && y < bot - 4) {
        ctx.fillStyle = COL.rollInk;
        const lab = (v > 0 ? "+" : v < 0 ? "–" : "") + (Math.abs(v) < 1e-9 ? "0" : fmtM(Math.abs(v))) + " m";
        ctx.fillText(lab, x0 + 5, y - 3);
      }
    }
    // time grid: local midnights (and labels)
    const zone = ZONES[ports[S.port].id];
    const tStart = S.t - sp.window * HOUR - 24 * HOUR;
    const labelEvery = sp.window > 400 ? 7 : sp.window > 100 ? 2 : 1;
    let day = startOfLocalDay(tStart, zone);
    let n = 0;
    while (day < S.t + 48 * HOUR) {
      const x = Math.round(tx(day)) + 0.5;
      ctx.strokeStyle = COL.rollGrid2; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(x, top); ctx.lineTo(x, bot); ctx.stroke();
      const dd = localParts(day, zone);
      if (dd.dayOfYear % labelEvery === 0 && x + 4 < xNow - 30) {
        ctx.fillStyle = COL.rollInk;
        ctx.fillText(dd.label, x + 4, top + 14);
      }
      if (sp.window <= 100) {
        const noon = day + 12 * HOUR;
        const xn = Math.round(tx(noon)) + 0.5;
        ctx.strokeStyle = COL.rollGrid; ctx.beginPath(); ctx.moveTo(xn, top + 18); ctx.lineTo(xn, bot); ctx.stroke();
      }
      day = nextLocalDay(day, zone);
      if (++n > 60) break;
    }

    // every pulley, faintly, when some are lifted off
    const all = S.mask.every(Boolean);
    const step = 1.5;
    if (!all) {
      ctx.strokeStyle = COL.all; ctx.lineWidth = 1.4;
      ctx.beginPath();
      for (let x = x0; x <= xNow; x += step) {
        const t = S.t - (xNow - x) / pxPerHour * HOUR;
        const y = paperY(S.machine.height(t));
        x === x0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.stroke();
    }
    // the real sea, hourly, where NOAA's gauge has it
    const i0 = Math.max(0, Math.ceil((S.t - sp.window * HOUR - W0) / HOUR));
    const i1 = Math.min(S.weather.length - 1, Math.floor((S.t - W0) / HOUR));
    if (i1 >= i0) {
      ctx.strokeStyle = COL.sea; ctx.lineWidth = 1.5;
      ctx.beginPath();
      let pen = false;
      for (let i = i0; i <= i1; i++) {
        const wv = S.weather[i];
        if (Number.isNaN(wv)) { pen = false; continue; }
        const x = tx(W0 + i * HOUR);
        const y = paperY(fullAtHour(i) + wv);
        pen ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
        pen = true;
      }
      ctx.stroke();
    }
    // the machine's own line, ending at the pen
    ctx.strokeStyle = COL.pen; ctx.lineWidth = 2.2; ctx.lineJoin = "round";
    ctx.beginPath();
    for (let x = x0; x <= xNow; x += step) {
      const t = S.t - (xNow - x) / pxPerHour * HOUR;
      const y = paperY(S.machine.height(t, S.mask));
      x === x0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    }
    ctx.lineTo(xNow, yPen);
    ctx.stroke();
    ctx.restore();

    // the pen carriage
    ctx.fillStyle = "#c39a45";
    ctx.fillRect(xNow - 5, yPen - 13, 10, 8);
    ctx.fillStyle = "#7c5f22";
    ctx.fillRect(xNow - 5, yPen - 6, 10, 2);
    ctx.beginPath(); ctx.moveTo(xNow - 3, yPen - 4); ctx.lineTo(xNow + 3, yPen - 4); ctx.lineTo(xNow, yPen); ctx.closePath();
    ctx.fillStyle = COL.pen; ctx.fill();
  }

  function fmtM(v) { return v >= 1 ? v.toFixed(v % 1 === 0 ? 0 : 1) : v.toFixed(2).replace(/0$/, ""); }

  // -------------------------------------------------------------- local time
  const fmtCache = {};
  function partsFmt(zone) {
    if (!fmtCache[zone]) {
      fmtCache[zone] = new Intl.DateTimeFormat("en-GB", { timeZone: zone, year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric", hourCycle: "h23" });
    }
    return fmtCache[zone];
  }
  function localYMDH(ms, zone) {
    const o = {};
    for (const p of partsFmt(zone).formatToParts(new Date(ms))) o[p.type] = +p.value;
    return o;
  }
  function startOfLocalDay(ms, zone) {
    const o = localYMDH(ms, zone);
    return ms - ((o.hour * 60 + o.minute) * 60000) - (ms % 60000);
  }
  function nextLocalDay(dayStart, zone) {
    // step 26 hours then snap back to that day's local midnight (handles DST)
    return startOfLocalDay(dayStart + 26 * HOUR, zone);
  }
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  function localParts(ms, zone) {
    const o = localYMDH(ms + 3 * HOUR, zone);
    const d = new Date(Date.UTC(o.year, o.month - 1, o.day));
    const doy = Math.round((d - Date.UTC(o.year, 0, 1)) / 86400000);
    return { label: `${DAYS[d.getUTCDay()]} ${o.day} ${MONTHS[o.month - 1]}`, dayOfYear: doy };
  }

  // ---------------------------------------------------------------- readouts
  const whenFmt = {};
  function updateReadouts() {
    const p = ports[S.port];
    const zone = ZONES[p.id];
    if (!whenFmt[zone]) {
      whenFmt[zone] = new Intl.DateTimeFormat("en-GB", { timeZone: zone, weekday: "long", day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
    }
    const utc = new Date(S.t).toISOString().slice(11, 16);
    el("when").innerHTML = `${whenFmt[zone].format(new Date(S.t)).replace(" at ", ", ")}<small>local time in ${p.name}; ${utc} UTC</small>`;
    const h = S.machine.height(S.t, S.mask);
    el("penh").innerHTML = `${h >= 0 ? "+" : "–"}${Math.abs(h).toFixed(2)} m<small>pen, above mean sea level</small>`;
  }

  function updateStats() {
    const p = ports[S.port];
    const k = S.mask.filter(Boolean).length;
    el("engaged-out").textContent = `${k} of ${p.consts.length}`;
    // error against every pulley, from the left-out constituents (they are orthogonal over a year)
    const Y = S.machine.year(2026);
    let ss = 0;
    S.mask.forEach((on, i) => { if (!on) ss += Y.amp[i] * Y.amp[i] / 2; });
    const trunc = Math.sqrt(ss) * 100;
    // error against the real sea in 2025: the weather plus what the lifted pulleys would have drawn
    let sum = 0, sum2 = 0, n = 0;
    const off = [];
    S.mask.forEach((on, i) => { if (!on) off.push(i); });
    const Y5 = S.machine.year(2025);
    for (let j = 0; j < 8760; j++) {
      const wv = S.weather[j];
      if (Number.isNaN(wv)) continue;
      let miss = 0;
      if (off.length) {
        const hrs = j;   // 2025 starts at the weather record's start
        for (const i of off) miss += Y5.amp[i] * Math.cos(Y5.ph[i] + S.machine.speed[i] * hrs);
      }
      const e = wv + miss;
      sum += e; sum2 += e * e; n++;
    }
    const sea = Math.sqrt(sum2 / n - (sum / n) ** 2) * 100;
    const floor = p.weather_cm;
    const enough = k >= p.enough && S.mask.slice(0, p.enough).every(Boolean);
    el("stats").innerHTML =
      `Against the machine with every pulley: <b>${trunc < 0.05 ? "0" : trunc.toFixed(1)} cm</b> rms. ` +
      `Against the real sea in 2025: <b>${sea.toFixed(1)} cm</b> ` +
      `<span class="muted">(every pulley gets ${floor.toFixed(1)} cm; the rest is weather). ` +
      `${p.name} needs ${p.enough} pulleys${enough ? ", and has them." : "."}</span>`;
  }

  // ---------------------------------------------------------------- controls
  function buildControls() {
    const ul = el("ports");
    ports.forEach((p, i) => {
      const li = document.createElement("li");
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = p.name;
      b.setAttribute("aria-pressed", "false");
      b.addEventListener("click", () => setPort(i));
      li.appendChild(b); ul.appendChild(li);
    });
    const sp = el("speed");
    SPEEDS.forEach((s, i) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = s.label;
      b.setAttribute("aria-pressed", i === S.speed ? "true" : "false");
      b.addEventListener("click", () => {
        S.speed = i;
        sp.querySelectorAll("button").forEach((x, j) => x.setAttribute("aria-pressed", j === i ? "true" : "false"));
        draw();
      });
      sp.appendChild(b);
    });
    const run = el("run");
    const setRun = v => { S.running = v; run.textContent = v ? "Pause" : "Turn the handle"; if (v) kick(); };
    run.addEventListener("click", () => setRun(!S.running));
    setRun(S.running);
    el("now").addEventListener("click", () => { S.t = Date.now(); syncDate(); draw(); updateReadouts(); });
    const di = el("date");
    di.addEventListener("change", () => {
      if (!di.value) return;
      const p = di.value.split("-").map(Number);
      S.t = Date.UTC(p[0], p[1] - 1, p[2], 12);
      draw(); updateReadouts();
    });
    const r = el("engaged");
    r.addEventListener("input", () => {
      const k = +r.value;
      S.mask = S.mask.map((_, i) => i < k);
      updateStats(); draw(); updateReadouts();
    });
    canvas.addEventListener("click", ev => {
      const L = S.layout;
      const rect = canvas.getBoundingClientRect();
      const x = ev.clientX - rect.left, y = ev.clientY - rect.top;
      for (const row of L.rows) {
        if (y < row.cy - L.Rd - L.labelH || y > row.yP + L.travel + L.r) continue;
        for (const u of row.units) {
          if (Math.abs(x - u.x) <= L.w / 2) {
            S.mask[u.i] = !S.mask[u.i];
            r.value = S.mask.filter(Boolean).length;
            updateStats(); draw(); updateReadouts();
            return;
          }
        }
      }
    });
    window.addEventListener("resize", () => { layout(); draw(); });
  }
  function syncDate() {
    const d = new Date(S.t);
    el("date").value = d.toISOString().slice(0, 10);
  }

  // ---------------------------------------------------------------- loop
  let last = null, visible = true, rafId = null, lastRead = 0;
  function frame(ts) {
    rafId = null;
    if (!S.running || !visible) { last = null; return; }
    if (last !== null) {
      const dt = Math.min(0.1, (ts - last) / 1000);
      S.t += dt * SPEEDS[S.speed].hps * HOUR;
    }
    last = ts;
    draw();
    if (ts - lastRead > 120) { updateReadouts(); lastRead = ts; }
    if (ts - lastRead > 0 && Math.floor(ts / 1000) !== Math.floor((ts - 16) / 1000)) syncDate();
    rafId = requestAnimationFrame(frame);
  }
  function kick() { if (rafId === null) rafId = requestAnimationFrame(frame); }
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(es => { visible = es[0].isIntersecting; if (visible) kick(); }).observe(canvas);
  }

  buildControls();
  setPort(S.port);
  syncDate();
  updateReadouts();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { draw(); });
  kick();
  window.TideMachine = { state: S, draw, setPort, debug: () => ({ visible, rafId, last }) };
})();
