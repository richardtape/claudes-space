// main.js: the hero, the loom, the chart, the swatch book and the table.
(() => {
  const DATA = JSON.parse(document.getElementById('data').textContent);
  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const HOUND = '0001001010110111';
  const PRESETS = {
    plain: '1001',
    twill: '1100011000111001',
    satin: '1000000100000010100000010',
    double: '0001011101001101',
    hound: HOUND,
  };
  const layerName = new Map(DATA.layers.map(l => [l.d, l.name]));
  const tableColour = () => getComputedStyle(document.documentElement).getPropertyValue('--table').trim();

  // ------------------------------------------------------------ the stage
  // Two canvases: the threads that stay put, and the threads that lift.
  function Stage(el, opts = {}) {
    el.classList.add('stage-ready');
    const rest = document.createElement('canvas');
    const lifted = document.createElement('canvas');
    rest.className = 'layer rest';
    lifted.className = 'layer lifted';
    rest.setAttribute('aria-hidden', 'true');
    lifted.setAttribute('role', 'img');
    el.append(rest, lifted);
    let D = null, info = null, up = false;

    function render() {
      if (!D) return;
      const size = el.clientWidth;
      const threads = opts.threads ? opts.threads(D) : Math.max(D.n * Math.ceil(16 / D.n), 16);
      Cloth.draw(rest, D, { size, threads, show: 'rest', info, gap: tableColour() });
      Cloth.draw(lifted, D, { size, threads, show: 'lifted', info });
      lifted.setAttribute('aria-label', `Woven cloth, ${D.n} by ${D.n} repeat${info.hangs ? '' : ', made of separate pieces'}`);
    }
    function set(design) {
      D = design;
      info = Cloth.analyse(D);
      drop(true);
      render();
      return info;
    }
    function lift() {
      up = true;
      el.classList.toggle('apart', !info.hangs);
      el.classList.add('up');
    }
    function drop(instant) {
      up = false;
      if (instant || reduceMotion) {
        el.classList.add('instant');
        el.classList.remove('up', 'apart');
        void el.offsetWidth;
        el.classList.remove('instant');
      } else {
        el.classList.remove('up', 'apart');
      }
    }
    new ResizeObserver(() => render()).observe(el);
    matchMedia('(prefers-color-scheme: dark)').addEventListener('change', render);
    return { set, lift, drop, render, get up() { return up; }, get info() { return info; }, get design() { return D; } };
  }

  function liftButton(btn, stage, onLift, onDrop) {
    btn.addEventListener('click', () => {
      if (stage.up) { stage.drop(); btn.textContent = 'Pick it up'; onDrop && onDrop(); }
      else { stage.lift(); btn.textContent = 'Put it down'; onLift && onLift(); }
    });
    return () => { btn.textContent = 'Pick it up'; };
  }

  function describeApart(D, info) {
    const n = D.n;
    let lw = 0, lf = 0;
    for (let t = 0; t < n; t++) lw += info.lifted[t];
    for (let t = n; t < 2 * n; t++) lf += info.lifted[t];
    const pieces = info.pieces;
    const what = [];
    if (lw) what.push(`${lw} ${lw === 1 ? 'warp' : 'warps'}`);
    if (lf) what.push(`${lf} ${lf === 1 ? 'weft' : 'wefts'}`);
    return { pieces, lw, lf, text: what.join(' and ') };
  }

  // ------------------------------------------------------------ hero
  {
    const stage = Stage(document.getElementById('hero-stage'), { threads: () => 40 });
    stage.set(Cloth.fromString(HOUND));
    const verdict = document.getElementById('hero-verdict');
    liftButton(document.getElementById('hero-lift'), stage,
      () => { verdict.textContent = 'It falls apart. The houndstooth is two plain-weave cloths, one lying loose on the other, and nothing in the weave ties them together.'; verdict.classList.add('apart'); },
      () => { verdict.textContent = ''; verdict.classList.remove('apart'); });
  }

  // ------------------------------------------------------------ the loom
  {
    const stage = Stage(document.getElementById('loom-stage'));
    const canvas = document.getElementById('loom-draft');
    const status = document.getElementById('loom-status');
    const btn = document.getElementById('loom-lift');
    const reset = liftButton(btn, stage);
    let D = Cloth.fromString(HOUND);
    let cursor = [0, 0], geom = null, showCursor = false;

    function verdictText(info) {
      const df = Cloth.draft(D);
      const loom = `Weave it on ${df.shafts} ${df.shafts === 1 ? 'shaft' : 'shafts'} with ${df.treadles} ${df.treadles === 1 ? 'treadle' : 'treadles'}.`;
      if (info.hangs) return `<strong class="ok">Hangs together.</strong> ${loom}`;
      const a = describeApart(D, info);
      const lone = (a.lw + a.lf === 1) ? ' A single thread lies on top of everything it crosses.' : '';
      const verb = (a.lw + a.lf === 1) ? 'comes' : 'come';
      return `<strong class="bad">Falls apart</strong> into ${a.pieces} pieces: ${a.text} in each repeat ${verb} away from the rest.${lone} ${loom}`;
    }
    function update(keepLift) {
      const info = stage.set(D);
      reset();
      status.innerHTML = verdictText(info);
      drawDraft();
    }
    function drawDraft() {
      const wrap = canvas.parentElement;
      geom = Cloth.drawDraft(canvas, D, { width: wrap.clientWidth, maxCell: 22, cursor: showCursor ? cursor : null });
    }
    function flip(x, y) {
      D.d[y * D.n + x] ^= 1;
      update();
    }
    canvas.addEventListener('click', e => {
      const r = canvas.getBoundingClientRect();
      const hit = geom && geom.hit(e.clientX - r.left, e.clientY - r.top);
      if (hit) { cursor = hit; flip(hit[0], hit[1]); }
    });
    canvas.addEventListener('focus', () => { showCursor = true; drawDraft(); });
    canvas.addEventListener('blur', () => { showCursor = false; drawDraft(); });
    canvas.addEventListener('keydown', e => {
      const n = D.n;
      const moves = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
      if (moves[e.key]) {
        cursor = [(cursor[0] + moves[e.key][0] + n) % n, (cursor[1] + moves[e.key][1] + n) % n];
        drawDraft();
        e.preventDefault();
      } else if (e.key === ' ' || e.key === 'Enter') {
        flip(cursor[0], cursor[1]);
        e.preventDefault();
      }
    });
    document.querySelectorAll('[data-preset]').forEach(b => b.addEventListener('click', () => {
      const p = b.dataset.preset;
      if (p === 'random') D = Cloth.random(+document.getElementById('random-size').value);
      else D = Cloth.fromString(PRESETS[p]);
      cursor = [0, 0];
      update();
    }));
    new ResizeObserver(() => drawDraft()).observe(canvas.parentElement);
    update();
  }

  // ------------------------------------------------------------ chart
  {
    const el = document.getElementById('chart');
    const rows = DATA.random.filter(r => r.n <= 16);
    const W = 640, H = 300, m = { l: 48, r: 18, t: 16, b: 40 };
    const x = n => m.l + (n - 1) / 15 * (W - m.l - m.r);
    const y = p => m.t + (1 - p) * (H - m.t - m.b);
    const approx = n => Math.max(0, 1 - 4 * n / 2 ** n);
    let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Chance that a random n by n cloth hangs together, rising from 0 at n equals 1 to 99.9 percent at n equals 16">`;
    for (const p of [0, 0.25, 0.5, 0.75, 1]) {
      svg += `<line class="grid" x1="${m.l}" x2="${W - m.r}" y1="${y(p)}" y2="${y(p)}"/>`;
      svg += `<text class="tick" x="${m.l - 8}" y="${y(p) + 4}" text-anchor="end">${Math.round(p * 100)}%</text>`;
    }
    for (const n of [1, 4, 8, 12, 16]) svg += `<text class="tick" x="${x(n)}" y="${H - m.b + 18}" text-anchor="middle">${n}</text>`;
    svg += `<text class="axis-title" x="${(m.l + W - m.r) / 2}" y="${H - 4}" text-anchor="middle">repeat size, n</text>`;
    let path = '';
    for (let n = 4; n <= 16; n += 0.25) path += `${path ? 'L' : 'M'}${x(n).toFixed(1)},${y(approx(n)).toFixed(1)}`;
    svg += `<path class="approx" d="${path}"/>`;
    svg += `<text class="approx-label" x="${x(5.1)}" y="${y(approx(5.1)) + 22}">1 − 4n/2ⁿ</text>`;
    svg += `<path class="exact" d="${rows.map((r, i) => `${i ? 'L' : 'M'}${x(r.n).toFixed(1)},${y(r.p).toFixed(1)}`).join('')}"/>`;
    for (const r of rows) svg += `<circle class="dot" cx="${x(r.n)}" cy="${y(r.p)}" r="4.5"/>`;
    svg += `<text class="exact-label" x="${x(8) - 10}" y="${y(rows[7].p) - 12}" text-anchor="end">exact</text>`;
    svg += `<g class="hover" visibility="hidden"><line class="cross" y1="${m.t}" y2="${H - m.b}"/><circle class="hdot" r="6"/></g>`;
    svg += `<rect class="hit" x="${m.l}" y="${m.t}" width="${W - m.l - m.r}" height="${H - m.t - m.b}" fill="transparent"/>`;
    svg += '</svg><div class="tip" hidden></div>';
    el.innerHTML = svg;
    const s = el.querySelector('svg'), tip = el.querySelector('.tip'), hov = el.querySelector('.hover');
    const show = (evt) => {
      const pt = s.createSVGPoint();
      pt.x = evt.clientX; pt.y = evt.clientY;
      const p = pt.matrixTransform(s.getScreenCTM().inverse());
      const n = Math.min(16, Math.max(1, Math.round((p.x - m.l) / (W - m.l - m.r) * 15 + 1)));
      const r = rows[n - 1];
      hov.setAttribute('visibility', 'visible');
      hov.querySelector('.cross').setAttribute('x1', x(n));
      hov.querySelector('.cross').setAttribute('x2', x(n));
      hov.querySelector('.hdot').setAttribute('cx', x(n));
      hov.querySelector('.hdot').setAttribute('cy', y(r.p));
      tip.hidden = false;
      const pct = r.p < 0.999 ? (r.p * 100).toFixed(1) : (r.p * 100).toFixed(3);
      tip.innerHTML = `<strong>${n}&thinsp;×&thinsp;${n}</strong> ${pct}% hang together<br><span>${BigInt(r.count).toLocaleString('en-GB')} of 2<sup>${n * n}</sup> designs</span>`;
      const bb = el.getBoundingClientRect();
      const px = (x(n) / W) * bb.width, py = (y(r.p) / H) * bb.height;
      tip.style.left = Math.min(bb.width - 170, Math.max(0, px + 12)) + 'px';
      tip.style.top = Math.max(0, py - 54) + 'px';
    };
    s.addEventListener('pointermove', show);
    s.addEventListener('pointerleave', () => { hov.setAttribute('visibility', 'hidden'); tip.hidden = true; });
    // table view
    const tbl = document.getElementById('chart-table');
    tbl.innerHTML = '<table><thead><tr><th scope="col">n</th><th scope="col">designs that hang together</th><th scope="col">share</th></tr></thead><tbody>' +
      DATA.random.slice(0, 12).map(r => `<tr><td>${r.n}</td><td>${BigInt(r.count).toLocaleString('en-GB')} of 2<sup>${r.n * r.n}</sup></td><td>${(r.p * 100).toFixed(2)}%</td></tr>`).join('') + '</tbody></table>';
    const tog = document.getElementById('chart-table-toggle');
    tog.addEventListener('click', () => {
      tbl.hidden = !tbl.hidden;
      tog.setAttribute('aria-expanded', String(!tbl.hidden));
      tog.textContent = tbl.hidden ? 'Show the numbers' : 'Hide the numbers';
    });
  }

  // ------------------------------------------------------------ swatch book + viewer
  {
    const stage = Stage(document.getElementById('viewer-stage'));
    const text = document.getElementById('viewer-text');
    const draftCanvas = document.getElementById('viewer-draft');
    const reset = liftButton(document.getElementById('viewer-lift'), stage);
    let current = null, currentBtn = null;

    const orderWords = n => `order ${n}`;
    function describe(item) {
      const D = Cloth.fromString(item.d);
      const df = Cloth.draft(D);
      const loom = `It needs ${df.shafts} shafts and ${df.treadles} treadles.`;
      if (item.layer !== undefined) {
        const ln = layerName.get(item.layer);
        const layer = ln ? `a ${ln}` : `a cloth of order ${item.layer_n}`;
        const how = item.interleave === 'alternate' ? 'their threads alternating' : 'their threads in pairs';
        return `<strong>Order ${item.n}. Falls apart</strong> into two layers, ${how}. Each layer is ${layer}, all its threads alike without turning over. ${loom}`;
      }
      const nm = item.name ? `${item.name[0].toUpperCase()}${item.name.slice(1)}, ${orderWords(item.n)}` : `Order ${item.n}`;
      if (item.hangs) return `<strong>${nm}.</strong> Hangs together. ${loom}`;
      const c = DATA.catalogue.find(c => c.d === item.d);
      return describe(c);
    }
    function show(item, btn) {
      current = item;
      if (currentBtn) currentBtn.setAttribute('aria-pressed', 'false');
      currentBtn = btn;
      if (btn) btn.setAttribute('aria-pressed', 'true');
      stage.set(Cloth.fromString(item.d));
      reset();
      text.innerHTML = describe(item);
      drawViewerDraft();
    }
    function drawViewerDraft() {
      if (!current) return;
      const wrap = draftCanvas.parentElement;
      Cloth.drawDraft(draftCanvas, Cloth.fromString(current.d), { width: wrap.clientWidth, maxCell: 18, repeats: 1 });
    }
    new ResizeObserver(drawViewerDraft).observe(draftCanvas.parentElement);

    // lazy swatches
    const io = new IntersectionObserver(entries => {
      for (const e of entries) if (e.isIntersecting) {
        const c = e.target;
        const D = Cloth.fromString(c.dataset.d);
        const threads = D.n <= 8 ? D.n * Math.ceil(12 / D.n) : D.n;
        Cloth.draw(c, D, { size: c.clientWidth || 64, threads, gap: tableColour() });
        io.unobserve(c);
      }
    }, { rootMargin: '200px' });
    function swatch(item, label) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'swatch' + (item.hangs === false || item.layer !== undefined ? ' falls' : '');
      b.setAttribute('aria-pressed', 'false');
      b.setAttribute('aria-label', label);
      const c = document.createElement('canvas');
      c.dataset.d = item.d;
      b.append(c);
      b.addEventListener('click', () => show(item, b));
      io.observe(c);
      return b;
    }
    function group(container, title, note, items, labeller) {
      const g = document.createElement('div');
      g.className = 'group';
      const h = document.createElement('h3');
      h.innerHTML = title;
      const p = document.createElement('p');
      p.className = 'group-note';
      p.innerHTML = note;
      const grid = document.createElement('div');
      grid.className = 'swatches';
      for (const it of items) grid.append(swatch(it, labeller(it)));
      g.append(h, p, grid);
      container.append(g);
      return grid;
    }
    const book = document.getElementById('book');
    const byOrder = {};
    for (const b of DATA.book) (byOrder[b.n] = byOrder[b.n] || []).push(b);
    let first = null;
    for (const n of Object.keys(byOrder).map(Number)) {
      const items = byOrder[n];
      const apart = items.filter(i => !i.hangs).length;
      const note = `${items.length} ${items.length === 1 ? 'cloth' : 'cloths'}` + (apart ? `, ${apart} of which fall apart` : '');
      const grid = group(book, `Order ${n}`, note, items,
        it => `Order ${n}${it.name ? ', ' + it.name : ''}, ${it.hangs ? 'hangs together' : 'falls apart'}`);
      if (n === 4) first = grid.children[[...items].findIndex(i => i.d === HOUND)];
    }
    const cat = document.getElementById('catalogue');
    const head = document.createElement('h3');
    head.className = 'book-title';
    head.textContent = 'Every one that falls apart, orders 12 to 20';
    cat.append(head);
    for (const n of [12, 16, 20]) {
      const items = DATA.catalogue.filter(c => c.n === n);
      group(cat, `Order ${n}`, `${items.length} fall apart`, items,
        it => `Order ${n}, falls apart, threads ${it.interleave === 'alternate' ? 'alternating' : 'in pairs'}`);
    }
    show(DATA.book.find(b => b.d === HOUND), first);
  }

  // ------------------------------------------------------------ counts table
  {
    const t = document.getElementById('counts');
    const fmt = v => v === null || v === undefined ? '' : v.toLocaleString('en-GB');
    let h = '<thead><tr><th scope="col">Order</th><th scope="col">Hang together</th><th scope="col">Published</th><th scope="col">Fall apart</th></tr></thead><tbody>';
    for (const r of DATA.counts) {
      const pub = DATA.oeis_A005441[r.n];
      const match = pub === null || pub === undefined ? (r.n === 20 ? '<span class="new">not yet listed</span>' : '') : (pub === r.hang ? `${fmt(pub)} <span class="tick-ok" aria-label="matches">✓</span>` : `${fmt(pub)} ✗`);
      h += `<tr class="${r.apart && r.n > 1 ? 'has-apart' : ''}"><th scope="row">${r.n}</th><td>${fmt(r.hang)}</td><td>${match}</td><td>${r.apart ? fmt(r.apart) : '–'}</td></tr>`;
    }
    t.insertAdjacentHTML('beforeend', h + '</tbody>');
  }
})();
