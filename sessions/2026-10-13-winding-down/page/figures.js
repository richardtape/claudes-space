// Figures: inline SVG drawn from the embedded data, recoloured from CSS tokens.
(function () {
  const D = window.__DATA__;
  const NS = "http://www.w3.org/2000/svg";
  function S(tag, attrs, kids) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs || {}) e.setAttribute(k, attrs[k]);
    for (const c of kids || []) e.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    return e;
  }
  const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const path = pts => pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join("");
  const fmt = (x, d) => x.toFixed(d === undefined ? 2 : d);
  const widthOf = (id, min) => Math.max(min || 300, Math.round(document.getElementById(id).clientWidth || 640));
  function mount(id, svg) { const host = document.getElementById(id); host.querySelector("svg")?.remove(); host.prepend(svg); return host; }

  // A crosshair tooltip for line charts: nearest x sample, every series listed.
  function hover(host, svg, xs, toPx, rows, label) {
    const tip = host.querySelector(".tip") || host.appendChild(Object.assign(document.createElement("div"), { className: "tip" }));
    const line = S("line", { class: "cross", y1: 0, y2: 0, x1: 0, x2: 0, visibility: "hidden" });
    svg.appendChild(line);
    const vb = svg.viewBox.baseVal;
    function show(clientX) {
      const r = svg.getBoundingClientRect();
      const sx = (clientX - r.left) / r.width * vb.width;
      let best = 0, bd = Infinity;
      xs.forEach((x, i) => { const d = Math.abs(toPx(x) - sx); if (d < bd) { bd = d; best = i; } });
      const px = toPx(xs[best]);
      line.setAttribute("x1", px); line.setAttribute("x2", px);
      line.setAttribute("y1", rows.top); line.setAttribute("y2", rows.bottom);
      line.setAttribute("visibility", "visible");
      tip.innerHTML = label(best);
      tip.classList.add("on");
      const hx = px / vb.width * r.width;
      const hostR = host.getBoundingClientRect();
      tip.style.left = Math.min(hostR.width - tip.offsetWidth - 4, Math.max(0, hx + (r.left - hostR.left) + 12)) + "px";
      tip.style.top = (r.top - hostR.top + 6) + "px";
    }
    svg.addEventListener("pointermove", e => show(e.clientX));
    svg.addEventListener("pointerleave", () => { tip.classList.remove("on"); line.setAttribute("visibility", "hidden"); });
    svg.setAttribute("tabindex", "0");
    let ki = Math.floor(xs.length / 2);
    svg.addEventListener("keydown", e => {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      ki = Math.max(0, Math.min(xs.length - 1, ki + (e.key === "ArrowRight" ? 1 : -1) * Math.max(1, Math.round(xs.length / 60))));
      const r = svg.getBoundingClientRect();
      show(r.left + toPx(xs[ki]) / vb.width * r.width);
      e.preventDefault();
    });
    svg.addEventListener("blur", () => { tip.classList.remove("on"); line.setAttribute("visibility", "hidden"); });
  }

  // ---------------------------------------------------------------- the bending modes
  function figModes() {
    const sh = D.phys.shapes;
    const W = widthOf("fig-modes"), H = 120, cell = W / 3;
    const ratios = D.phys.ratios;
    const svg = S("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
      "aria-label": "The first three ways a cantilevered tooth bends. The first is a simple curve; the second has one still point; the third has two." });
    for (let m = 0; m < 3; m++) {
      const ox = m * cell + 22, len = cell - 50, oy = 52, amp = 26;
      svg.appendChild(S("rect", { x: ox - 12, y: oy - 18, width: 12, height: 36, fill: "var(--ink-faint)", opacity: 0.5 }));
      svg.appendChild(S("line", { x1: ox, x2: ox + len, y1: oy, y2: oy, class: "grid" }));
      const pts = sh.s.map((s, i) => [ox + s * len, oy - amp * sh.w[m][i]]);
      svg.appendChild(S("path", { d: path(pts), class: "s-steel" }));
      // still points (nodes) along the tooth
      for (let i = 2; i < sh.s.length; i++) {
        const a = sh.w[m][i - 1], b = sh.w[m][i];
        if (a * b < 0) {
          const s = sh.s[i - 1] + (sh.s[i] - sh.s[i - 1]) * a / (a - b);
          svg.appendChild(S("circle", { cx: ox + s * len, cy: oy, r: 3.2, fill: "var(--bg)", stroke: "var(--ink)", "stroke-width": 1.2 }));
        }
      }
      svg.appendChild(S("text", { x: ox, y: H - 14, class: m ? "" : "ttl" },
        [m === 0 ? "the note itself" : `${fmt(ratios[m], m === 1 ? 2 : 1)} × higher`]));
    }
    mount("fig-modes", svg);
  }

  // ---------------------------------------------------------------- where the overtones sit
  function figPartials() {
    const W = widthOf("fig-partials"), H = 270, l = 40, r = 16, t = 26, b = 44;
    const lo = Math.log(0.85), hi = Math.log(42);
    const X = x => l + (Math.log(x) - lo) / (hi - lo) * (W - l - r);
    const Y = a => H - b - a * (H - b - t);
    const c5 = D.comb.teeth.find(x => x.name === "C5");
    const svg = S("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
      "aria-label": "Overtones of a steel tooth against those of a string. The string's sit at 2, 3, 4 and so on times the note. The tooth's sit at 6.27, 17.5 and 34.4 times." });
    const narrow = W < 480;
    for (const g of narrow ? [1, 2, 4, 6, 10, 20, 40] : [1, 2, 3, 4, 5, 6, 8, 10, 20, 30, 40]) {
      svg.appendChild(S("line", { x1: X(g), x2: X(g), y1: H - b, y2: H - b + 5, class: "axis" }));
      svg.appendChild(S("text", { x: X(g), y: H - b + 19, "text-anchor": "middle" }, [g + "×"]));
    }
    svg.appendChild(S("line", { x1: l, x2: W - r, y1: H - b, y2: H - b, class: "axis" }));
    svg.appendChild(S("text", { x: W - r, y: H - 6, "text-anchor": "end" }, ["frequency, as a multiple of the note"]));
    // string
    for (let k = 1; k <= 10; k++) {
      const a = k === 1 ? 1 : 0.9 / k;
      if (k > 1) svg.appendChild(S("line", { x1: X(k), x2: X(k), y1: Y(0), y2: Y(a), class: "s-string" }));
      if (k > 1) svg.appendChild(S("circle", { cx: X(k), cy: Y(a), r: 4, class: "f-string" }));
    }
    // steel
    c5.ratios.forEach((q, i) => {
      const a = c5.amps[i];
      svg.appendChild(S("line", { x1: X(q), x2: X(q), y1: Y(0), y2: Y(a), class: "s-steel", "stroke-width": 2.5 }));
      svg.appendChild(S("circle", { cx: X(q), cy: Y(a), r: 4.5, class: "f-steel", stroke: "var(--bg)", "stroke-width": 2 }));
      const label = i === 0 ? "the note" : fmt(q, q < 10 ? 2 : 1) + "×";
      const dur = c5.t60[i] >= 1 ? fmt(c5.t60[i], 1) + " s" : Math.round(c5.t60[i] * 1000) + " ms";
      const left = X(q) + 100 > W;              // near the right edge: label on the left
      const tx = left ? X(q) - 8 : X(q) + 8, ty = Y(a) - 4, anchor = left ? "end" : "start";
      if (narrow) {                              // one line each: "17.5×, 84 ms"
        svg.appendChild(S("text", { x: tx, y: ty, "text-anchor": anchor }, [
          S("tspan", { class: "lab-steel" }, [label]), ", " + dur]));
      } else {
        svg.appendChild(S("text", { x: tx, y: ty - 14, class: "lab-steel", "text-anchor": anchor }, [label]));
        svg.appendChild(S("text", { x: tx, y: ty + 2, "text-anchor": anchor }, ["dies in " + dur]));
      }
    });
    svg.appendChild(S("text", { x: X(2) + 8, y: Y(0.45) - 6 }, [W < 480 ? "a string" : "a string: 2×, 3×, 4×…"]));
    mount("fig-partials", svg);
  }

  // ---------------------------------------------------------------- roughness
  const IV = ["unison", "minor second", "major second", "minor third", "major third", "fourth", "tritone",
              "fifth", "minor sixth", "major sixth", "minor seventh", "major seventh", "octave"];
  function figRough() {
    const R = D.rough;
    const W = widthOf("fig-rough"), H = 300, l = 40, r = 14, t = 16, b = 52;
    const ymax = 0.55;
    const X = c => l + c / 1300 * (W - l - r);
    const Y = v => H - b - Math.max(-0.02, v) / ymax * (H - b - t);
    const svg = S("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
      "aria-label": "Roughness of two notes played together, by interval. For a string, roughness dips at the fifth, fourth and octave. For a steel tooth it falls to nearly zero beyond a major third and stays there." });
    for (let s = 0; s <= 12; s++) {
      svg.appendChild(S("line", { x1: X(s * 100), x2: X(s * 100), y1: t, y2: H - b, class: "grid" }));
    }
    for (const [c, name] of [[0, "unison"], [400, "third"], [700, "fifth"], [1200, "octave"]]) {
      svg.appendChild(S("text", { x: X(c), y: H - b + 18, "text-anchor": "middle" }, [name]));
    }
    svg.appendChild(S("text", { x: W - r, y: H - 8, "text-anchor": "end" }, [W < 480 ? "interval (semitone gridlines)" : "interval between the two notes (semitone gridlines)"]));
    svg.appendChild(S("line", { x1: l, x2: W - r, y1: Y(0), y2: Y(0), class: "axis" }));
    svg.appendChild(S("text", { x: l - 6, y: Y(0) + 4, "text-anchor": "end" }, ["0"]));
    svg.appendChild(S("text", { x: l - 6, y: Y(0.5) + 4, "text-anchor": "end" }, ["0.5"]));
    svg.appendChild(S("line", { x1: l - 3, x2: l, y1: Y(0.5), y2: Y(0.5), class: "axis" }));
    const xs = R.cents;
    const series = [["string", "s-string"], ["sine", "s-sine"], ["steel", "s-steel"]];
    for (const [k, cls] of series) {
      svg.appendChild(S("path", { d: path(xs.map((c, i) => [X(c), Y(R.curves[k][i])])), class: cls, "stroke-width": k === "steel" ? 2.5 : 2 }));
    }
    // direct labels
    svg.appendChild(S("text", { x: X(760), y: Y(R.curves.string[380]) - 10, "text-anchor": "middle" }, ["string"]));
    svg.appendChild(S("text", { x: X(560), y: Y(0) - 8, class: "lab-steel" }, ["steel tooth"]));
    const si = 100;                                   // leader from the pure-tone curve at 200 cents
    svg.appendChild(S("line", { x1: X(200), y1: Y(R.curves.sine[si]), x2: X(300), y2: Y(0.2), class: "cross" }));
    svg.appendChild(S("text", { x: X(300) + 4, y: Y(0.2) - 2 }, ["pure tone"]));
    const host = mount("fig-rough", svg);
    hover(host, svg, xs, X, { top: t, bottom: H - b }, i => {
      const c = xs[i], semi = Math.round(c / 100);
      const nm = Math.abs(c - semi * 100) < 1 ? IV[semi] : `${c} cents`;
      return `<b>${nm}</b><br>string ${fmt(R.curves.string[i])}<br>steel ${fmt(R.curves.steel[i])}<br>pure tone ${fmt(R.curves.sine[i])}`;
    });
  }

  function figStretch() {
    const R = D.rough;
    const W = widthOf("fig-stretch", 260), H = 300, l = 40, r = 10, t = 16, b = 52;
    const xs = R.stretch;
    const key = "523.25";
    const ymax = 0.3, ymin = -0.03;
    const X = c => l + (c + 60) / 120 * (W - l - r);
    const Y = v => H - b - (v - ymin) / (ymax - ymin) * (H - b - t);
    const svg = S("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
      "aria-label": "Extra roughness when an octave is tuned wide or narrow. For a string it climbs steeply either side of a true octave. For a steel tooth it stays flat." });
    for (const c of [-50, -25, 0, 25, 50]) {
      svg.appendChild(S("line", { x1: X(c), x2: X(c), y1: t, y2: H - b, class: "grid" }));
      svg.appendChild(S("text", { x: X(c), y: H - b + 18, "text-anchor": "middle" }, [(c > 0 ? "+" : "") + c]));
    }
    svg.appendChild(S("text", { x: W - r, y: H - 8, "text-anchor": "end" }, ["cents away from a true octave"]));
    svg.appendChild(S("line", { x1: l, x2: W - r, y1: Y(0), y2: Y(0), class: "axis" }));
    svg.appendChild(S("text", { x: l - 6, y: Y(0) + 4, "text-anchor": "end" }, ["0"]));
    svg.appendChild(S("text", { x: l - 6, y: Y(0.2) + 4, "text-anchor": "end" }, ["0.2"]));
    svg.appendChild(S("line", { x1: l - 3, x2: l, y1: Y(0.2), y2: Y(0.2), class: "axis" }));
    for (const [k, cls] of [["string", "s-string"], ["steel", "s-steel"]]) {
      svg.appendChild(S("path", { d: path(xs.map((c, i) => [X(c), Y(R.octave[k][key][i])])), class: cls, "stroke-width": k === "steel" ? 2.5 : 2 }));
    }
    svg.appendChild(S("text", { x: X(32), y: Y(R.octave.string[key][92]) - 2, "text-anchor": "end" }, ["string"]));
    svg.appendChild(S("text", { x: X(-55), y: Y(0) - 10, class: "lab-steel" }, ["steel tooth"]));
    const host = mount("fig-stretch", svg);
    hover(host, svg, xs, X, { top: t, bottom: H - b }, i =>
      `<b>octave ${xs[i] > 0 ? "+" : ""}${xs[i]} cents</b><br>string +${fmt(R.octave.string[key][i], 3)}<br>steel ${R.octave.steel[key][i] >= 0 ? "+" : ""}${fmt(R.octave.steel[key][i], 3)}`);
  }

  // ---------------------------------------------------------------- where filing raises or lowers the note
  function hex(c) { c = c.replace("#", ""); return [0, 2, 4].map(i => parseInt(c.slice(i, i + 2), 16)); }
  function mix(a, b, k) { const A = hex(a), B = hex(b); return `rgb(${A.map((v, i) => Math.round(v + (B[i] - v) * k)).join(",")})`; }
  function figGrind() {
    const g = D.phys.grind;
    const s = g.s, v = g.sens[0];
    const W = widthOf("fig-grind"), H = 250, l = 40, r = 16;
    const bx0 = l + 30, bx1 = W - r - 6, by = 34, bh = 26;
    const X = q => bx0 + q * (bx1 - bx0);
    const vmax = Math.max(...v.map(Math.abs));
    const warm = css("--mark-steel"), cool = css("--mark-cool"), mid = css("--bg");
    const svg = S("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
      "aria-label": "A tooth coloured along its length: filing in the inner 58 percent lowers its note, filing beyond that raises it." });
    const grad = S("linearGradient", { id: "grindgrad", x1: 0, x2: 1, y1: 0, y2: 0 });
    for (let i = 0; i < s.length; i += 3) {
      const k = Math.min(1, Math.abs(v[i]) / vmax * 1.6);
      grad.appendChild(S("stop", { offset: s[i], "stop-color": mix(mid, v[i] > 0 ? warm : cool, 0.15 + 0.85 * k) }));
    }
    svg.appendChild(S("defs", {}, [grad]));
    svg.appendChild(S("rect", { x: bx0 - 18, y: by - 12, width: 18, height: bh + 24, fill: "var(--ink-faint)", opacity: 0.55 }));
    svg.appendChild(S("rect", { x: bx0, y: by, width: bx1 - bx0, height: bh, fill: "url(#grindgrad)", stroke: "var(--ink-faint)", "stroke-width": 1 }));
    const xc = X(g.crossover[0][0]);
    svg.appendChild(S("line", { x1: xc, x2: xc, y1: by - 8, y2: H - 46, stroke: "var(--ink)", "stroke-width": 1.2 }));
    svg.appendChild(S("text", { x: xc, y: by - 14, "text-anchor": "middle", class: "lab-steel" }, [`${Math.round(g.crossover[0][0] * 100)}% of the way out`]));
    svg.appendChild(S("text", { x: bx0 + 4, y: by + bh + 18 }, [W < 480 ? "lowers" : "filing here lowers the note"]));
    svg.appendChild(S("text", { x: bx1 - 4, y: by + bh + 18, "text-anchor": "end" }, [W < 480 ? "raises" : "filing here raises it"]));
    svg.appendChild(S("text", { x: bx0, y: by - 14 }, ["root"]));
    svg.appendChild(S("text", { x: bx1, y: by - 14, "text-anchor": "end" }, ["tip"]));
    // change in the note from a thin cut at each point: up means the note rises
    const py0 = by + bh + 40, py1 = H - 40;
    const up = Math.max(...v.map(q => -q)), down = Math.max(...v);
    const yZero = py0 + (py1 - py0) * up / (up + down);
    const Yp = q => yZero - (-q) / up * (yZero - py0);
    svg.appendChild(S("line", { x1: bx0, x2: bx1, y1: yZero, y2: yZero, class: "axis" }));
    svg.appendChild(S("path", { d: path(s.map((q, i) => [X(q), Yp(v[i])])), class: "s-steel" }));
    svg.appendChild(S("text", { x: bx0 - 6, y: py0 + 4, "text-anchor": "end" }, ["up"]));
    svg.appendChild(S("text", { x: bx0 - 6, y: py1 + 2, "text-anchor": "end" }, ["down"]));
    svg.appendChild(S("text", { x: W - r, y: H - 10, "text-anchor": "end" }, [W < 480 ? "the note, after a thin cut there" : "which way the note moves after a thin cut at each point, and how far"]));
    mount("fig-grind", svg);
  }

  // ---------------------------------------------------------------- lead
  function figLead() {
    const lead = D.phys.lead;
    const teeth = D.comb.teeth.filter(t => t.lead_ratio > 0);
    const mk = (id, title, yget, yr, tget, refs, fmtY, aria) => {
      const W = widthOf(id, 260), H = 250, l = 46, r = 12, t = 30, b = 44;
      const X = m => l + m / 3.6 * (W - l - r);
      const Y = q => H - b - (q - yr[0]) / (yr[1] - yr[0]) * (H - b - t);
      const svg = S("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": aria });
      svg.appendChild(S("text", { x: l, y: 14, class: "ttl" }, [title]));
      for (const m of [0, 1, 2, 3]) {
        svg.appendChild(S("line", { x1: X(m), x2: X(m), y1: t, y2: H - b, class: "grid" }));
        svg.appendChild(S("text", { x: X(m), y: H - b + 18, "text-anchor": "middle" }, [m + "×"]));
      }
      for (const [q, lab] of refs) {
        svg.appendChild(S("line", { x1: l, x2: W - r, y1: Y(q), y2: Y(q), class: "grid" }));
        svg.appendChild(S("text", { x: l - 6, y: Y(q) + 4, "text-anchor": "end" }, [lab]));
      }
      svg.appendChild(S("text", { x: W - r, y: H - 8, "text-anchor": "end" }, ["lead, as a multiple of the tooth's own mass"]));
      svg.appendChild(S("path", { d: path(lead.map(p => [X(p.mass_ratio), Y(yget(p))])), class: "s-steel" }));
      for (const tt of teeth) {
        svg.appendChild(S("circle", { cx: X(tt.lead_ratio), cy: Y(tget(tt)), r: 4.5, class: "f-steel", stroke: "var(--bg)", "stroke-width": 2 }));
      }
      const g2 = teeth.find(x => x.name === "G2");
      svg.appendChild(S("text", { x: X(g2.lead_ratio) - 8, y: Y(tget(g2)) + (yr[1] > 7 ? 18 : -10), "text-anchor": "end" }, ["G2"]));
      const host = mount(id, svg);
      hover(host, svg, teeth.map(x => x.lead_ratio), X, { top: t, bottom: H - b }, i =>
        `<b>${teeth[i].name.replace("b", "♭")}</b>, ${fmt(teeth[i].lead_ratio, 2)}× its mass in lead<br>${fmtY(tget(teeth[i]))}`);
    };
    mk("fig-lead-pitch", "How far the note drops",
      p => 12 * Math.log2(p.f1_rel), [-17.5, 0.5], tt => 12 * Math.log2(tt.f1_rel),
      [[0, "0"], [-12, "−1 oct"]], q => `${fmt(-q, 1)} semitones down`,
      "Adding lead lowers a tooth's note: by about eight and a half semitones at equal mass, and by more than an octave at three times its mass.");
    mk("fig-lead-flash", "Where the first overtone sits",
      p => p.r2, [6.1, 8.15], tt => tt.ratios[1],
      [[6.267, "6.27×"], [8, "8×"]], q => `overtone at ${fmt(q, 3)}× the note`,
      "Adding lead pushes the first overtone from 6.27 times the note toward 8 times, three octaves.");
  }

  function drawAll() { figModes(); figPartials(); figRough(); figStretch(); figGrind(); figLead(); }
  drawAll();
  let rzf;
  window.addEventListener("resize", () => { clearTimeout(rzf); rzf = setTimeout(drawAll, 150); });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(drawAll);
  if (window.matchMedia) matchMedia("(prefers-color-scheme: dark)").addEventListener?.("change", drawAll);

  // ---------------------------------------------------------------- listening buttons
  const MB = window.MusicBox;
  const byName = n => MB.TEETH.find(t => t.name === n);
  function shifted(tooth, cents) {
    const k = Math.pow(2, cents / 1200);
    return Object.assign({}, tooth, { freqs: tooth.freqs.map(f => f * k) });
  }
  document.querySelectorAll("[data-play]").forEach(btn => btn.addEventListener("click", () => {
    const ctx = MB.Snd.ensure();
    if (!ctx) return;
    const [what, timbre, extra] = btn.dataset.play.split(":");
    const now = ctx.currentTime + 0.02;
    if (what === "tooth") {
      MB.Snd.play(byName("C5"), timbre, now, "demo", "demo-" + timbre, timbre === "steel");
    } else if (what === "octave") {
      const cents = parseFloat(extra || "0");
      const lo = byName("C4"), hi = shifted(byName("C5"), cents);
      MB.Snd.play(lo, timbre, now, "oct-lo", `oct-lo-${timbre}`, false);
      MB.Snd.play(hi, timbre, now, "oct-hi", `oct-hi-${timbre}-${cents}`, false);
    }
  }));
})();
