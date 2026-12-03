// cloth.js: the model (who lies on whom, what lifts off) and the renderer.
// A design is {n, d} with d a Uint8Array of n*n, d[y*n + x] = 1 where warp x
// (a column) lies on top of weft y (a row). Threads: warps 0..n-1, wefts n..2n-1.

const Cloth = (() => {
  function fromString(s) {
    const n = Math.round(Math.sqrt(s.length));
    const d = new Uint8Array(n * n);
    for (let i = 0; i < n * n; i++) d[i] = s.charCodeAt(i) === 49 ? 1 : 0;
    return { n, d };
  }

  function toString(D) {
    return Array.from(D.d).join('');
  }

  // over[a] = list of threads that thread a lies on top of.
  function arrows(D) {
    const { n, d } = D;
    const out = Array.from({ length: 2 * n }, () => []);
    for (let y = 0; y < n; y++)
      for (let x = 0; x < n; x++) {
        if (d[y * n + x]) out[x].push(n + y);
        else out[n + y].push(x);
      }
    return out;
  }

  // Strongly connected components by mutual reachability (2n <= 64 here).
  function analyse(D) {
    const n = D.n, N = 2 * n;
    const adj = arrows(D);
    const reach = [];
    for (let s = 0; s < N; s++) {
      const seen = new Uint8Array(N);
      seen[s] = 1;
      const stack = [s];
      while (stack.length) {
        const v = stack.pop();
        for (const w of adj[v]) if (!seen[w]) { seen[w] = 1; stack.push(w); }
      }
      reach.push(seen);
    }
    const comp = new Int32Array(N).fill(-1);
    let k = 0;
    for (let a = 0; a < N; a++) {
      if (comp[a] >= 0) continue;
      for (let b = a; b < N; b++) if (reach[a][b] && reach[b][a]) comp[b] = k;
      k++;
    }
    // A component is on top (a source) if nothing outside it lies on it.
    const hasAbove = new Uint8Array(k);
    for (let a = 0; a < N; a++)
      for (const b of adj[a]) if (comp[a] !== comp[b]) hasAbove[comp[b]] = 1;
    const lifted = new Uint8Array(N);
    for (let a = 0; a < N; a++) if (!hasAbove[comp[a]]) lifted[a] = 1;
    return { pieces: k, comp, lifted, hangs: k === 1 };
  }

  // The weaver's draft: shafts are distinct warp columns, treadles distinct
  // weft rows, numbered in order of first appearance.
  function draft(D) {
    const { n, d } = D;
    const colKey = x => { let s = ''; for (let y = 0; y < n; y++) s += d[y * n + x]; return s; };
    const rowKey = y => { let s = ''; for (let x = 0; x < n; x++) s += d[y * n + x]; return s; };
    const shaftOf = new Map(), treadleOf = new Map();
    const threading = [], treadling = [], shaftCol = [], treadleRow = [];
    for (let x = 0; x < n; x++) {
      const k = colKey(x);
      if (!shaftOf.has(k)) { shaftOf.set(k, shaftOf.size); shaftCol.push(x); }
      threading.push(shaftOf.get(k));
    }
    for (let y = 0; y < n; y++) {
      const k = rowKey(y);
      if (!treadleOf.has(k)) { treadleOf.set(k, treadleOf.size); treadleRow.push(y); }
      treadling.push(treadleOf.get(k));
    }
    const S = shaftOf.size, T = treadleOf.size;
    const tieup = [];
    for (let s = 0; s < S; s++) {
      const row = [];
      for (let t = 0; t < T; t++) row.push(d[treadleRow[t] * n + shaftCol[s]]);
      tieup.push(row);
    }
    return { threading, treadling, tieup, shafts: S, treadles: T };
  }

  function random(n, rng = Math.random) {
    const d = new Uint8Array(n * n);
    for (let i = 0; i < n * n; i++) d[i] = rng() < 0.5 ? 1 : 0;
    return { n, d };
  }

  // ---------------------------------------------------------------- render
  const THREAD = {
    warp: { edge: '#26325e', mid: '#2f3f74', hi: '#3b4e88', under: '#121937' },   // indigo
    weft: { edge: '#c9bb9e', mid: '#ddd2b7', hi: '#ebe2cd', under: '#857a62' },   // undyed
  };

  // Draw a cloth. opts: {size, threads, show: 'all'|'lifted'|'rest', info, gap}
  // 'lifted' draws only the threads in info.lifted, 'rest' only the others.
  // Each float (a run of crossings where a thread stays on top) is drawn as
  // one stretch of yarn, darkened where it dives under at either end.
  function draw(canvas, D, opts = {}) {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const size = opts.size || canvas.clientWidth || 480;
    const threads = opts.threads || Math.max(D.n * Math.ceil(16 / D.n), 16);
    canvas.width = Math.round(size * dpr);
    canvas.height = Math.round(size * dpr);
    const ctx = canvas.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, size, size);
    const s = size / threads;
    const g = Math.max(0.35, s * 0.045);     // half-gap between threads
    const { n, d } = D;
    const show = opts.show || 'all';
    const info = opts.info;
    const keep = t => show === 'all' || (show === 'lifted' ? info.lifted[t] : !info.lifted[t]);
    const mod = (a) => ((a % n) + n) % n;
    // 1: warp shows here, 2: weft shows, 0: nothing drawn
    const E = (i, j) => {
      const x = mod(i), y = mod(j);
      const wi = keep(x), fi = keep(n + y);
      if (!wi && !fi) return 0;
      if (!fi) return 1;
      if (!wi) return 2;
      return d[y * n + x] ? 1 : 2;
    };
    if (opts.gap) {
      ctx.fillStyle = opts.gap;
      ctx.fillRect(0, 0, size, size);
    }
    // the thread's body where it runs underneath, seen only in the gaps
    for (let i = 0; i < threads; i++) if (keep(mod(i))) {
      ctx.fillStyle = THREAD.warp.under;
      ctx.fillRect(i * s + g, 0, s - 2 * g, size);
    }
    for (let j = 0; j < threads; j++) if (keep(n + mod(j))) {
      ctx.fillStyle = THREAD.weft.under;
      ctx.fillRect(0, j * s + g, size, s - 2 * g);
    }

    function float(kind, k, a, b, dipA, dipB) {
      const c = THREAD[kind];
      const warp = kind === 'warp';
      const rx = warp ? k * s + g : a * s, ry = warp ? a * s : k * s + g;
      const rw = warp ? s - 2 * g : (b - a) * s, rh = warp ? (b - a) * s : s - 2 * g;
      const grad = warp ? ctx.createLinearGradient(rx, 0, rx + rw, 0) : ctx.createLinearGradient(0, ry, 0, ry + rh);
      grad.addColorStop(0, c.edge);
      grad.addColorStop(0.4, c.hi);
      grad.addColorStop(0.62, c.mid);
      grad.addColorStop(1, c.edge);
      ctx.fillStyle = grad;
      ctx.fillRect(rx, ry, rw, rh);
      ctx.save();
      ctx.beginPath();
      ctx.rect(rx, ry, rw, rh);
      ctx.clip();
      if (s >= 6) {   // the twist of the yarn
        ctx.strokeStyle = warp ? 'rgba(255,255,255,0.06)' : 'rgba(60,45,20,0.10)';
        ctx.lineWidth = Math.max(0.5, s * 0.06);
        const step = s / 3.2;
        ctx.beginPath();
        const len = (b - a) * s;
        for (let t = -s; t <= len + s; t += step) {
          if (warp) { ctx.moveTo(rx, ry + t); ctx.lineTo(rx + rw, ry + t - s * 0.5); }
          else { ctx.moveTo(rx + t, ry); ctx.lineTo(rx + t - s * 0.5, ry + rh); }
        }
        ctx.stroke();
      }
      const L = Math.min(s * 0.42, (b - a) * s / 2);
      const dip = (x0, y0, x1, y1, fx, fy, fw, fh) => {
        const gr = ctx.createLinearGradient(x0, y0, x1, y1);
        gr.addColorStop(0, 'rgba(0,0,0,0)');
        gr.addColorStop(1, 'rgba(0,0,0,0.28)');
        ctx.fillStyle = gr;
        ctx.fillRect(fx, fy, fw, fh);
      };
      if (warp) {
        if (dipA) dip(0, ry + L, 0, ry, rx, ry, rw, L);
        if (dipB) dip(0, ry + rh - L, 0, ry + rh, rx, ry + rh - L, rw, L);
      } else {
        if (dipA) dip(rx + L, 0, rx, 0, rx, ry, L, rh);
        if (dipB) dip(rx + rw - L, 0, rx + rw, 0, rx + rw - L, ry, L, rh);
      }
      ctx.restore();
    }

    for (let i = 0; i < threads; i++) {
      if (!keep(mod(i))) continue;
      let j = 0;
      while (j < threads) {
        if (E(i, j) !== 1) { j++; continue; }
        const a = j;
        while (j < threads && E(i, j) === 1) j++;
        float('warp', i, a, j, E(i, a - 1) === 2, E(i, j) === 2);
      }
    }
    for (let j = 0; j < threads; j++) {
      if (!keep(n + mod(j))) continue;
      let i = 0;
      while (i < threads) {
        if (E(i, j) !== 2) { i++; continue; }
        const a = i;
        while (i < threads && E(i, j) === 2) i++;
        float('weft', j, a, i, E(a - 1, j) === 1, E(i, j) === 1);
      }
    }
  }

  // Point-paper drawing of the weaver's draft. Returns geometry for hit-testing.
  function drawDraft(canvas, D, opts = {}) {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const { n, d } = D;
    const reps = opts.repeats || Math.max(1, Math.min(Math.ceil(8 / n), Math.floor(24 / n)));
    const N = n * reps;
    const df = draft(D);
    const S = df.shafts, T = df.treadles;
    const cols = N + 1 + T, rows = S + 1 + N;
    const maxW = opts.width || canvas.parentElement.clientWidth || 400;
    const c = Math.max(6, Math.min(opts.maxCell || 16, Math.floor((maxW - 2) / cols)));
    const W = cols * c + 1, H = rows * c + 1;
    canvas.width = Math.round(W * dpr);
    canvas.height = Math.round(H * dpr);
    canvas.style.width = W + 'px';
    canvas.style.height = H + 'px';
    const ctx = canvas.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const css = getComputedStyle(canvas);
    const ink = css.getPropertyValue('--draft-ink').trim() || '#1d2233';
    const rule = css.getPropertyValue('--draft-rule').trim() || '#c9d1c7';
    const bold = css.getPropertyValue('--draft-bold').trim() || '#8f9a8d';
    const paper = css.getPropertyValue('--draft-paper').trim() || '#f7f8f4';
    const cursorCol = css.getPropertyValue('--draft-cursor').trim() || '#2f6650';
    ctx.clearRect(0, 0, W, H);

    function grid(gx, gy, gw, gh) {
      ctx.fillStyle = paper;
      ctx.fillRect(gx * c, gy * c, gw * c, gh * c);
      for (let i = 0; i <= gw; i++) {
        ctx.strokeStyle = i % 4 === 0 ? bold : rule;
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(gx * c + i * c + 0.5, gy * c);
        ctx.lineTo(gx * c + i * c + 0.5, (gy + gh) * c);
        ctx.stroke();
      }
      for (let j = 0; j <= gh; j++) {
        ctx.strokeStyle = j % 4 === 0 ? bold : rule;
        ctx.beginPath();
        ctx.moveTo(gx * c, gy * c + j * c + 0.5);
        ctx.lineTo((gx + gw) * c, gy * c + j * c + 0.5);
        ctx.stroke();
      }
    }
    function fill(gx, gy, mark) {
      ctx.fillStyle = mark || ink;
      const inset = Math.max(1, c * 0.12);
      ctx.fillRect(gx * c + inset + 0.5, gy * c + inset + 0.5, c - 2 * inset, c - 2 * inset);
    }

    // threading (top left): shaft 1 on the bottom row, next to the drawdown
    grid(0, 0, N, S);
    for (let i = 0; i < N; i++) fill(i, S - 1 - df.threading[i % n]);
    // tie-up (top right)
    grid(N + 1, 0, T, S);
    for (let s = 0; s < S; s++) for (let t = 0; t < T; t++) if (df.tieup[s][t]) fill(N + 1 + t, S - 1 - s);
    // drawdown (bottom left)
    grid(0, S + 1, N, N);
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) if (d[(j % n) * n + (i % n)]) fill(i, S + 1 + j);
    // treadling (bottom right)
    grid(N + 1, S + 1, T, N);
    for (let j = 0; j < N; j++) fill(N + 1 + df.treadling[j % n], S + 1 + j);
    // repeat boundary
    if (reps > 1) {
      ctx.strokeStyle = cursorCol;
      ctx.lineWidth = 1.5;
      ctx.setLineDash([3, 3]);
      ctx.strokeRect(0.75, (S + 1) * c + 0.75, n * c, n * c);
      ctx.setLineDash([]);
    }
    if (opts.cursor) {
      const [cx, cy] = opts.cursor;
      ctx.strokeStyle = cursorCol;
      ctx.lineWidth = 2;
      ctx.strokeRect(cx * c + 1, (S + 1 + cy) * c + 1, c - 1, c - 1);
    }
    return { cell: c, S, T, N, reps, df, hit(px, py) {
      const i = Math.floor(px / c), j = Math.floor(py / c) - (S + 1);
      if (i < 0 || i >= N || j < 0 || j >= N) return null;
      return [i % n, j % n];
    } };
  }

  return { fromString, toString, arrows, analyse, draft, random, draw, drawDraft, THREAD };
})();

if (typeof module !== 'undefined') module.exports = Cloth;
