// Figures for the page: hand-built SVG, drawn from DATA and from the machine itself.
(function () {
  "use strict";
  const DATA = window.TIDE_DATA;
  const NS = "http://www.w3.org/2000/svg";
  const HOUR = 3600000;
  const byId = Object.fromEntries(DATA.ports.map(p => [p.name, p]));

  function svg(parent, w, h, label) {
    const s = document.createElementNS(NS, "svg");
    s.setAttribute("viewBox", `0 0 ${w} ${h}`);
    s.setAttribute("role", "img");
    if (label) s.setAttribute("aria-label", label);
    parent.appendChild(s);
    return s;
  }
  function el(tag, attrs, parent, text) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (text !== undefined) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }
  const lin = (d0, d1, r0, r1) => v => r0 + (v - d0) / (d1 - d0) * (r1 - r0);
  function path(pts) {
    let d = "", pen = false;
    for (const [x, y] of pts) {
      if (y === null || Number.isNaN(y)) { pen = false; continue; }
      d += (pen ? "L" : "M") + x.toFixed(1) + "," + y.toFixed(1);
      pen = true;
    }
    return d;
  }
  function tipFor(chart) {
    let t = chart.querySelector(".tip");
    if (!t) { t = document.createElement("div"); t.className = "tip"; chart.appendChild(t); }
    return t;
  }
  function showTip(chart, html, x, y) {
    const t = tipFor(chart);
    t.innerHTML = html;
    t.classList.add("on");
    const cw = chart.clientWidth;
    const tw = t.offsetWidth;
    t.style.left = Math.max(0, Math.min(cw - tw, x + 12)) + "px";
    t.style.top = (y - 10 - t.offsetHeight) + "px";
  }
  function hideTip(chart) { const t = chart.querySelector(".tip"); if (t) t.classList.remove("on"); }
  // map a pointer event to viewBox x
  function vbX(svgEl, ev, W) { const r = svgEl.getBoundingClientRect(); return (ev.clientX - r.left) / r.width * W; }

  // -------------------------------------------------- 1. pulleys needed, ranked
  function rank() {
    const host = document.getElementById("rank");
    const W = Math.max(320, host.clientWidth);
    const narrow = W < 600;
    const ports = [...DATA.ports].sort((a, b) => a.enough - b.enough || a.name.localeCompare(b.name));
    const rowH = 30, top = 44, left = narrow ? 104 : 132, right = 24;
    const H = top + ports.length * rowH + 30;
    const s = svg(host, W, H, "Pulleys each port needs, against Kelvin's ten and Old Brass Brains' thirty-seven");
    const x = lin(0, 120, left, W - right);
    for (const v of [0, 20, 40, 60, 80, 100, 120]) {
      el("line", { x1: x(v), x2: x(v), y1: top - 8, y2: H - 26, class: "grid" }, s);
      el("text", { x: x(v), y: H - 8, "text-anchor": "middle" }, s, v);
    }
    for (const [v, lab] of [[10, "Kelvin, 1876: 10"], [37, "Old Brass Brains, 1912: 37"]]) {
      el("line", { x1: x(v), x2: x(v), y1: top - 16, y2: H - 26, class: "ref" }, s);
      el("text", { x: x(v) + (v === 10 ? -4 : 4), y: top - 22, "text-anchor": v === 10 ? "end" : "start", class: "t-ink" }, s, lab);
    }
    ports.forEach((p, i) => {
      const y = top + i * rowH + rowH / 2;
      el("text", { x: left - 14, y: y + 5, "text-anchor": "end", class: "t-ink t-big", "font-style": "italic" }, s, p.name);
      el("line", { x1: x(0), x2: x(p.consts.length), y1: y, y2: y, class: "track" }, s);
      el("circle", { cx: x(p.enough), cy: y, r: 6, class: "dot" }, s);
      el("text", { x: x(p.enough) + 11, y: y + 5, class: "t-ink" }, s, p.enough);
      const hit = el("rect", { x: 0, y: y - rowH / 2, width: W, height: rowH, class: "hit", tabindex: 0 }, s);
      const html = `<b><i>${p.name}</i></b>: ${p.enough} pulleys of the ${p.consts.length} NOAA lists<br>weather: ${p.weather_cm.toFixed(1)} cm rms`;
      const on = ev => {
        const r = s.getBoundingClientRect();
        const hr = host.getBoundingClientRect();
        showTip(host, html, (x(p.enough) / W) * r.width + (r.left - hr.left), (y - 8) / H * r.height + (r.top - hr.top));
      };
      hit.addEventListener("mousemove", on); hit.addEventListener("focus", on);
      hit.addEventListener("mouseleave", () => hideTip(host)); hit.addEventListener("blur", () => hideTip(host));
    });
  }

  // -------------------------------------------------- 2. small multiples
  function multiples() {
    const host = document.getElementById("multiples");
    const order = [...DATA.ports].sort((a, b) => a.enough - b.enough || a.name.localeCompare(b.name));
    for (const p of order) {
      const wide = p.consts.length > 60;
      const cell = document.createElement("div");
      cell.className = "chart" + (wide ? " wide" : "");
      const h4 = document.createElement("h4");
      h4.innerHTML = `${p.name}<span>${p.enough} of ${p.consts.length} pulleys</span>`;
      cell.appendChild(h4);
      host.appendChild(cell);
      const W = wide ? 1000 : 320, H = wide ? 230 : 190;
      const m = { l: 34, r: 12, t: 10, b: 26 };
      const s = svg(cell, W, H, `${p.name}: error against the real sea as pulleys are added`);
      const nMax = wide ? 120 : 34;
      const yMax = Math.ceil(p.weather_cm * 3 / 5) * 5;
      const x = lin(0, nMax, m.l, W - m.r);
      const y = lin(0, yMax, H - m.b, m.t);
      const yTicks = yMax > 40 ? [0, 20, 40, 60] : yMax > 20 ? [0, 10, 20, 30] : [0, 5, 10, 15];
      for (const v of yTicks) {
        if (v > yMax) continue;
        el("line", { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), class: "grid" }, s);
        el("text", { x: m.l - 6, y: y(v) + 4, "text-anchor": "end" }, s, v);
      }
      const xt = wide ? [0, 20, 37, 60, 80, 100, 120] : [0, 10, 20, 30];
      for (const v of xt) el("text", { x: x(v), y: H - 6, "text-anchor": "middle" }, s, v);
      if (wide) {
        el("line", { x1: x(37), x2: x(37), y1: m.t, y2: H - m.b, class: "ref" }, s);
        el("text", { x: x(37) + 5, y: m.t + 12, class: "t-ink" }, s, "Old Brass Brains");
      }
      el("rect", { x: m.l, y: y(p.weather_cm), width: W - m.l - m.r, height: y(0) - y(p.weather_cm), class: "floor" }, s);
      const clipId = "c" + p.id;
      const cp = el("clipPath", { id: clipId }, s);
      el("rect", { x: m.l, y: m.t - 2, width: W - m.l - m.r, height: H - m.t - m.b + 2 }, cp);
      const g = el("g", { "clip-path": `url(#${clipId})` }, s);
      el("path", { d: path(p.trunc_cm.map((v, k) => [x(k), y(v)])), class: "l-grey" }, g);
      el("path", { d: path(p.obs_cm.map((v, k) => [x(k), y(v)])), class: "l-sea" }, g);
      const ke = p.enough;
      el("circle", { cx: x(ke), cy: y(p.obs_cm[ke]), r: 5, class: "dot" }, s);
      el("text", { x: x(ke), y: y(p.obs_cm[ke]) - 10, "text-anchor": "middle", class: "t-ink" }, s, ke);
      // crosshair + tooltip
      const cross = el("line", { y1: m.t, y2: H - m.b, class: "cross", visibility: "hidden" }, s);
      const hit = el("rect", { x: m.l, y: 0, width: W - m.l - m.r, height: H, class: "hit" }, s);
      const move = ev => {
        const k = Math.max(1, Math.min(p.consts.length, Math.round((vbX(s, ev, W) - m.l) / (W - m.l - m.r) * nMax)));
        cross.setAttribute("x1", x(k)); cross.setAttribute("x2", x(k)); cross.setAttribute("visibility", "visible");
        const r = s.getBoundingClientRect(), hr = cell.getBoundingClientRect();
        showTip(cell, `${k} pulleys (the last added: ${p.consts[k - 1][0]})<br>real sea ${p.obs_cm[k].toFixed(1)} cm, every pulley ${p.trunc_cm[k].toFixed(1)} cm`,
          x(k) / W * r.width + (r.left - hr.left), (r.top - hr.top) + 40);
      };
      hit.addEventListener("mousemove", move);
      hit.addEventListener("mouseleave", () => { cross.setAttribute("visibility", "hidden"); hideTip(cell); });
    }
  }

  // -------------------------------------------------- 3. three kinds of sea
  function seas() {
    const host = document.getElementById("seas");
    const t0 = Date.UTC(2026, 4, 4), days = 30;
    const panels = [
      ["Boston", "semidiurnal: two nearly equal tides a day"],
      ["Seattle", "mixed: two tides a day, one much bigger"],
      ["Pensacola", "diurnal: one tide a day, almost none at times"],
    ];
    for (const [name, sub] of panels) {
      const p = byId[name];
      const m = new Tide.Machine(DATA.table, p.consts);
      const cell = document.createElement("div");
      cell.className = "chart";
      cell.innerHTML = `<h4>${name}<span>${sub}</span></h4>`;
      host.appendChild(cell);
      const W = 1000, H = 190, ml = 50, mr = 10, mt = 20, mb = 24;
      const s = svg(cell, W, H, `${name}: predicted tide, 4 May to 3 June 2026`);
      const pts = [];
      let lo = 0, hi = 0;
      for (let i = 0; i <= days * 24 * 4; i++) {
        const t = t0 + i * HOUR / 4, h = m.height(t);
        pts.push([t, h]); lo = Math.min(lo, h); hi = Math.max(hi, h);
      }
      const lim = Math.max(-lo, hi) * 1.08;
      const x = lin(t0, t0 + days * 24 * HOUR, ml, W - mr);
      const y = lin(-lim, lim, H - mb, mt);
      const pxPerM = (H - mt - mb) / (2 * lim);
      const step = [0.1, 0.2, 0.5, 1, 2].find(st => st * pxPerM >= 30) || 2;
      for (let v = -Math.floor(lim / step) * step; v <= lim + 1e-9; v += step) {
        el("line", { x1: ml, x2: W - mr, y1: y(v), y2: y(v), class: "grid" }, s);
        el("text", { x: ml - 6, y: y(v) + 4, "text-anchor": "end" }, s, (v > 0 ? "+" : v < 0 ? "–" : "") + Math.abs(+v.toFixed(1)) + (Math.abs(v) < 1e-9 ? "" : " m"));
      }
      for (let d = 0; d <= days; d += 7) {
        const t = t0 + d * 24 * HOUR;
        el("text", { x: x(t), y: H - 4, "text-anchor": d === 0 ? "start" : "middle" }, s, new Date(t).getUTCDate() + " " + ["May", "Jun"][new Date(t).getUTCMonth() - 4]);
      }
      el("path", { d: path(pts.map(([t, h]) => [x(t), y(h)])), class: "l-pen", "stroke-width": 1.6 }, s);
      // annotate: daily ranges
      const daily = [];
      for (let d = 0; d < days; d++) {
        const seg = pts.slice(d * 96, d * 96 + 97).map(q => q[1]);
        daily.push(Math.max(...seg) - Math.min(...seg));
      }
      if (name === "Boston") {
        const d = daily.indexOf(Math.max(...daily));
        const t = t0 + (d + 0.5) * 24 * HOUR;
        el("text", { x: x(t) + 8, y: mt + 2, class: "t-ink" }, s, `${daily[d].toFixed(1)} m range, 18 May: moon at its nearest`);
      }
      if (name === "Pensacola") {
        daily.forEach((r, d) => {
          if (d > 0 && d < days - 1 && r < daily[d - 1] && r <= daily[d + 1] && r < 0.15) {
            const t = t0 + (d + 0.5) * 24 * HOUR;
            el("text", { x: x(t), y: mt + 2, "text-anchor": "middle", class: "t-ink" }, s, `${Math.round(r * 100)} cm range`);
          }
        });
      }
      if (name === "Seattle") {
        el("text", { x: W - mr, y: mt + 2, "text-anchor": "end", class: "t-ink" }, s, "K1 is 83 cm against M2's 106");
      }
    }
  }

  // -------------------------------------------------- 4. the New Year step
  function newyear() {
    const host = document.getElementById("newyear");
    const ny = DATA.newyear;
    const t = ny.t.map(s => Date.parse(s + "Z"));
    const W = 1000, H = 280, ml = 50, mr = 150, mt = 20, mb = 30;
    const s = svg(host, W, H, "NOAA's predictions at Anchorage around midnight on 1 January 2026, measured against the machine set for 2025 and for 2026");
    const a = ny.noaa.map((v, i) => (v - ny.old[i]) * 100);
    const b = ny.noaa.map((v, i) => (v - ny.new[i]) * 100);
    const lo = Math.min(...a, ...b), hi = Math.max(...a, ...b);
    const x = lin(t[0], t[t.length - 1], ml, W - mr);
    const y = lin(Math.floor(lo / 5) * 5 - 2, Math.ceil(hi / 5) * 5 + 2, H - mb, mt);
    for (let v = Math.floor(lo / 5) * 5; v <= hi + 5; v += 5) {
      el("line", { x1: ml, x2: W - mr, y1: y(v), y2: y(v), class: v === 0 ? "axis" : "grid" }, s);
      el("text", { x: ml - 6, y: y(v) + 4, "text-anchor": "end" }, s, (v > 0 ? "+" : v < 0 ? "–" : "") + Math.abs(v) + (v === 0 ? "" : " cm"));
    }
    for (let k = 0; k <= 12; k += 3) {
      const tt = t[0] + k * HOUR;
      el("text", { x: x(tt), y: H - 8, "text-anchor": "middle" }, s, new Date(tt).toISOString().slice(11, 16));
    }
    const mid = Date.UTC(2026, 0, 1);
    el("line", { x1: x(mid), x2: x(mid), y1: mt - 6, y2: H - mb, class: "ref" }, s);
    el("text", { x: x(mid) + 6, y: mt + 4, class: "t-ink" }, s, "00:00 UTC, 1 January 2026");
    el("path", { d: path(a.map((v, i) => [x(t[i]), y(v)])), class: "l-sea" }, s);
    el("path", { d: path(b.map((v, i) => [x(t[i]), y(v)])), class: "l-pen" }, s);
    const n = t.length - 1;
    el("text", { x: W - mr + 8, y: y(a[n]) + 4, class: "t-ink" }, s, "machine set for 2025");
    el("text", { x: W - mr + 8, y: y(b[n]) + 4, class: "t-ink" }, s, "machine set for 2026");
    const cross = el("line", { y1: mt, y2: H - mb, class: "cross", visibility: "hidden" }, s);
    const hit = el("rect", { x: ml, y: 0, width: W - ml - mr, height: H, class: "hit" }, s);
    hit.addEventListener("mousemove", ev => {
      const vx = vbX(s, ev, W);
      const i = Math.max(0, Math.min(n, Math.round((vx - ml) / (W - ml - mr) * n)));
      cross.setAttribute("x1", x(t[i])); cross.setAttribute("x2", x(t[i])); cross.setAttribute("visibility", "visible");
      const r = s.getBoundingClientRect(), hr = host.getBoundingClientRect();
      showTip(host, `${new Date(t[i]).toISOString().slice(11, 16)} UTC: NOAA ${ny.noaa[i].toFixed(3)} m<br>minus 2025's settings ${a[i] >= 0 ? "+" : "–"}${Math.abs(a[i]).toFixed(1)} cm, minus 2026's ${b[i] >= 0 ? "+" : "–"}${Math.abs(b[i]).toFixed(1)} cm`,
        x(t[i]) / W * r.width + (r.left - hr.left), (r.top - hr.top) + 30);
    });
    hit.addEventListener("mouseleave", () => { cross.setAttribute("visibility", "hidden"); hideTip(host); });
  }

  rank();
  multiples();
  seas();
  newyear();
  let rw = window.innerWidth;
  window.addEventListener("resize", () => {
    if (Math.abs(window.innerWidth - rw) < 40) return;
    rw = window.innerWidth;
    const r = document.getElementById("rank");
    r.querySelectorAll("svg").forEach(n => n.remove());
    rank();
  });
})();
