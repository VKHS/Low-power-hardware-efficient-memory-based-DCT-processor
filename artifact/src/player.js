/* The film of the memory as an instrument: play, step, seek, samples of your own.
   The picture is the animated SVG of scripts/figs/shelf.py (page_data); the browser moves it, this file sets the time.
   Values are computed here by model.js, so the numbers on the cards belong to the samples that you choose.
   The first part needs no document; artifact/tests/selfcheck.js checks it. */
const Player = ((Model) => {
  'use strict';
  const NB = 3, P = 8;                                    // blocks in the film, clocks per block
  const cfgOf = (w) => ({ bIn: 8, w, guard: 3, ss: w < 11 ? [1, 1, 1] : [0, 0, 0], mode: 'table1' });
  const stageOf = (D, name) => {                          // butterfly stages behind a word
    if (name[0] === 'x') return 0;
    const j = D.jobs.find((q) => q.outs.includes(name));
    return j.stage || 3;
  };
  const real = (D, name, raw, cfg) => raw / 2 ** (Model.fIn(cfg) - cfg.ss.slice(0, stageOf(D, name)).reduce((a, b) => a + b, 0));
  const model = Model.make();
  const values = (block, cfg) => model.nodes(block, cfg);

  /* cell -> [block, word] in clock t */
  function held(D, t) {
    const out = {};
    for (let b = 0; b < NB; b++) {
      for (const w of D.words) {
        if (!w.cell) continue;
        const a = w.born + P * b + (w.op ? 0 : 1), key = `${w.cell[0]}${w.cell[1]}`;
        if (t >= a && t <= w.used + P * b) {
          if (out[key]) throw new Error(`two words in ${key} in clock ${t}`);
          out[key] = [b, w.name];
        }
      }
    }
    return out;
  }
  /* what every unit does in clock t: unit -> [block, job]; MR2 is the second clock of a rotation */
  function doing(D, t) {
    const out = {};
    for (let b = 0; b < NB; b++) {
      for (const j of D.jobs) {
        if (j.clock + P * b === t) out[j.unit] = [b, j];
        if (j.unit === 'MR' && j.clock + P * b === t - 1) out.MR2 = [b, j];
      }
    }
    return out;
  }
  const inputAt = (t) => (t < NB * P ? [Math.floor(t / P), `x${t % P}`] : null);
  const outputAt = (D, t) => (t >= D.latency && t < D.latency + NB * P ? [Math.floor((t - D.latency) / P), `Y${(t - D.latency) % P}`] : null);

  /* clock (with fraction) <-> seconds of the film */
  function seconds(D, c) {
    const T = D.seconds, i = Math.min(Math.max(Math.floor(c), 0), D.clocks - 1);
    return c >= D.clocks ? T[D.clocks] : T[i] + (c - i) * (T[i + 1] - T[i]);
  }
  function clock(D, s) {
    const T = D.seconds;
    if (s <= T[0]) return 0;
    for (let i = 0; i < D.clocks; i++) if (s < T[i + 1]) return i + (s - T[i]) / (T[i + 1] - T[i]);
    return D.clocks;
  }

  const cosine = (k) => Array.from({ length: 8 }, (_, i) => Math.round(110 * Math.cos((2 * i + 1) * k * Math.PI / 16)));
  const PRESETS = [
    ['photo', 'pixels of a photograph', null],
    ['flat', 'all equal', () => Array(8).fill(64)],
    ['ramp', 'a ramp', () => [-105, -75, -45, -15, 15, 45, 75, 105]],
    ['edge', 'an edge', () => [-90, -90, -90, -90, -90, 90, 90, 90]],
    ['pixel', 'one bright pixel', () => [0, 0, 120, 0, 0, 0, 0, 0]],
    ...[1, 2, 3, 4, 5, 6, 7].map((k) => [`cos${k}`, `cosine ${k}`, () => cosine(k)]),
    ['random', 'random', () => Array.from({ length: 8 }, () => Math.floor(Math.random() * 256) - 128)],
  ];
  const BANKS = [['Input buffer', 'IB'], ['Butterfly buffers', 'BM'], ['Memory bank', 'MM'], ['Output buffer', 'OB']];

  function mount(D, svg, ui) {
    const { h, seg, tipShow, tipHide } = ui;
    const still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const st = { w: 14, preset: 'photo', blocks: D.golden.blocks.map((b) => [...b]), s: seconds(D, 12.52), play: false, stop: null, speed: 1, touched: false };
    let V = [];
    const num = (v, d = 0) => { const s = Math.abs(v).toFixed(d); return (v < 0 && Number(s) !== 0 ? '−' : '') + (d ? s.replace(/\.?0+$/, '') : s); };
    const val = (b, name) => real(D, name, V[b][name], cfgOf(st.w));
    svg.pauseAnimations();
    const all = (k) => [...svg.querySelectorAll(`[data-${k}]`)].map((e) => { const [b, n] = e.getAttribute(`data-${k}`).split(' '); return { e, b: +b, n }; });
    const cards = all('w'), docks = all('y'), tiles = all('x');
    const turns = all('r').map((o) => ({ ...o, rot: o.e.querySelector('animateTransform[type="rotate"]'), paths: o.e.querySelectorAll('path') }));
    const wedges = all('q');
    const wordOf = Object.fromEntries(D.words.map((w) => [w.name, w])), jobOf = Object.fromEntries(D.jobs.map((j) => [j.op, j]));
    for (const o of cards) {
      o.e.style.cursor = 'help';
      const over = (ev) => tipShow(ev.clientX, ev.clientY, `${o.n}, block ${o.b + 1}`, describe(o.b, o.n));
      o.e.addEventListener('pointermove', over); o.e.addEventListener('pointerdown', over); o.e.addEventListener('pointerleave', tipHide);
    }
    for (const o of turns) o.first = o.rot.getAttribute('values').split(';').map(Number);

    function describe(b, name) {
      const w = wordOf[name], rows = [{ name: 'value', value: num(val(b, name), 3) }];
      if (w.op) {
        const j = jobOf[w.op], [p, q] = w.from, i = j.outs.indexOf(name);
        rows.push({ name: 'made in ' + w.op, value: j.stage ? `${p} ${i ? '−' : '+'} ${q}` : `(${p}, ${q}) turned by ${D.angle[j.k]}, ${i ? 'second' : 'first'} coordinate` });
      }
      if (w.cell) rows.push({ name: 'place', value: `${w.cell[0]}[${w.cell[1]}], clocks ${w.born + (w.op ? 0 : 1) + P * b} to ${w.used + P * b}` });
      const t = w.recipe.map((r, n) => (Math.abs(r) < 5e-4 ? '' : `${r < 0 ? '−' : '+'} ${Math.abs(r) === 1 ? '' : `${Math.abs(r).toFixed(3).replace(/\.?0+$/, '')}·`}x${n}`)).filter(Boolean).join(' ');
      rows.push({ name: `= ${t.replace(/^\+ /, '')}` });
      return rows;
    }

    /* the numbers, vectors and pixels of the picture for the present samples */
    function compute() {
      const cfg = cfgOf(st.w);
      V = st.blocks.map((x) => values(x, cfg));
      for (const o of [...cards, ...docks]) o.e.querySelector('text').textContent = num(val(o.b, o.n));
      for (const o of tiles) { const g = st.blocks[o.b][+o.n] + 128; o.e.querySelector('rect').setAttribute('fill', `rgb(${g},${g},${g})`); }
      const R = D.dial, polar = (r, a) => [r * Math.cos(a * Math.PI / 180), r * Math.sin(a * Math.PI / 180)];
      const len = (b, j) => Math.hypot(val(b, j.ins[0]), val(b, j.ins[1]));
      for (const o of turns) {
        const j = jobOf[o.n], most = Math.max(1e-9, ...D.jobs.filter((q) => q.unit === 'MR').map((q) => len(o.b, q)));
        const L = (R - 9) * (0.42 + 0.58 * len(o.b, j) / most), a0 = -Math.atan2(val(o.b, j.ins[1]), val(o.b, j.ins[0])) * 180 / Math.PI;
        const turn = o.first[o.first.length - 1] - o.first[0];
        o.rot.setAttribute('values', o.first.map((v) => (a0 + v - o.first[0]).toFixed(2)).join(';'));
        o.rot.parentNode.setAttribute('transform', `rotate(${(a0 + turn).toFixed(2)})`);
        o.paths[0].setAttribute('d', `M0 0H${(L - 6).toFixed(1)}`); o.paths[1].setAttribute('d', `M${L.toFixed(1)} 0l-13 -6.5v13z`);
        const q = wedges.find((x) => x.b === o.b && x.n === o.n), [p0, p1] = [polar(R - 7, a0), polar(R - 7, a0 + turn)];
        q.e.querySelector('path').setAttribute('d', `M0 0L${p0.map((v) => v.toFixed(2)).join(' ')}A${R - 7} ${R - 7} 0 0 0 ${p1.map((v) => v.toFixed(2)).join(' ')}Z`);
      }
      inputs.forEach((q, i) => { q.r.value = String(st.blocks[0][i]); q.v.textContent = num(st.blocks[0][i]); });
      drawn = -1; draw();
    }

    /* what happens now, and the memory */
    const doRows = [['in', 'Input'], ['BF0', 'Butterfly 0'], ['BF1', 'Butterfly 1'], ['MR', 'CORDIC unit, turn'], ['MR2', 'CORDIC unit, scale'], ['out', 'Output']]
      .map(([k, t]) => { const b = h('span'); return { k, b, el: h('div', { class: 'pl-do' }, h('i', { text: t }), b) }; });
    const cells = Object.fromEntries(D.cells.map(([b, i]) => {
      const w = h('b'), v = h('span');
      return [`${b}${i}`, { el: h('div', { class: 'pl-r' }, h('i', { text: `${b}[${i}]` }), w, v), w, v }];
    }));
    let drawn = -1;
    const at = (name) => { const c = wordOf[name].cell; return c ? `${c[0]}[${c[1]}]` : 'the input'; };
    function panel(t) {
      const A = doing(D, t), N = held(D, t), say = (b, name) => `${name} = ${num(val(b, name), 3)}`;
      for (const { k, b: box, el } of doRows) {
        let now = null, lines = [];
        if (k === 'in' || k === 'out') {
          now = k === 'in' ? inputAt(t) : outputAt(D, t);
          if (now) lines = [say(...now), k === 'in' ? (+now[1][1] % 2 ? 'goes straight to butterfly 0' : 'goes to IB[0]') : ''];
        } else if (A[k]) {
          now = A[k];
          const [b, j] = now;
          lines = k === 'MR' ? [`${j.op}: ${j.ins.join(', ')}`, `by ${D.angle[j.k]}, from ${j.ins.map(at).join(', ')}`]
            : [k === 'MR2' ? `${j.op}: ${D.length[j.k]}` : `${j.op}: ${j.ins[0]} ± ${j.ins[1]}`, ...j.outs.map((o) => `${say(b, o)} → ${at(o)}`)];
        }
        box.replaceChildren(...(now ? [h('span', { style: `--fc:${D.color[now[0]]}` }, lines.filter(Boolean).map((l, i) => h(i ? 'em' : 'strong', { text: l })))] : []));
        el.classList.toggle('on', !!now);
      }
      for (const [key, o] of Object.entries(cells)) {
        const w = N[key], last = w && t === wordOf[w[1]].used + P * w[0];
        o.el.className = `pl-r${w ? '' : ' empty'}${last ? ' read' : ''}`;
        o.el.style.setProperty('--fc', w ? D.color[w[0]] : 'transparent');
        o.w.textContent = w ? w[1] : ''; o.v.textContent = w ? num(val(...w), 3) : '';
      }
    }

    /* time */
    const LAST = D.clocks;
    function draw() {
      svg.setCurrentTime(st.s);
      const c = clock(D, st.s), t = Math.min(Math.floor(c + 1e-6), LAST);
      seek.value = String(c);
      if (t !== drawn) { drawn = t; big.textContent = String(t); panel(t); }
    }
    const touch = (fn) => (...a) => { st.touched = true; fn(...a); };
    const playBtn = h('button', { class: 'btn pl-play', type: 'button' }, 'Play');
    const big = h('b', { class: 'pl-clock', text: '0' });
    const seek = h('input', { type: 'range', min: 0, max: LAST, step: 'any', value: 0, 'aria-label': 'Clock' });
    const pos = (a, b) => `left:${100 * a / LAST}%;width:${100 * (b - a) / LAST}%`;
    const track = h('div', { class: 'pl-track' },
      [0, 1, 2].map((b) => [h('i', { style: `${pos(P * b, P * b + P)};background:${D.color[b]}` }), h('i', { class: 'out', style: `${pos(D.latency + P * b, D.latency + P * b + P)};background:${D.color[b]}` })]), seek);
    let raf = 0, before = 0;
    function run(now) {
      raf = 0;
      if (!st.play) return;
      const dt = Math.min(now - before, 100) / 1000;
      before = now;
      st.s += dt * st.speed;
      if (st.stop !== null && st.s >= st.stop) { st.s = st.stop; set(false); }
      if (st.s >= D.duration) st.s = 0;
      draw();
      if (st.play) raf = requestAnimationFrame(run);
    }
    function set(on, stop = null) {
      st.play = on; st.stop = stop;
      const label = on && stop === null ? 'Pause' : 'Play';
      if (playBtn.textContent !== label) playBtn.textContent = label;
      if (on && !raf) { before = performance.now(); raf = requestAnimationFrame(run); }
    }
    function step(d) {
      const c = clock(D, st.s), t = d > 0 ? Math.floor(c + 1e-4) + 1 : Math.ceil(c - 1e-4) - 1;
      set(false);
      if (d > 0 && !still && t <= LAST) { set(true, seconds(D, t)); return; }
      st.s = seconds(D, Math.min(Math.max(t, 0), LAST)); draw();
    }
    playBtn.addEventListener('click', touch(() => { if (!st.play && st.s >= seconds(D, LAST)) st.s = 0; set(!(st.play && st.stop === null)); }));
    seek.addEventListener('input', touch(() => { set(false); st.s = seconds(D, Number(seek.value)); draw(); }));
    seek.addEventListener('change', () => { st.s = seconds(D, Math.round(clock(D, st.s))); draw(); });
    const keys = touch((ev) => {
      if (ev.key === ' ') set(!st.play); else if (ev.key === 'ArrowRight') step(1); else if (ev.key === 'ArrowLeft') step(-1); else return;
      ev.preventDefault();
    });
    seek.addEventListener('keydown', keys);
    svg.removeAttribute('width'); svg.removeAttribute('height');
    const screen = h('div', { class: 'pl-screen', tabindex: 0, 'aria-label': 'Picture of the processor. Space plays, the arrow keys step one clock.' }, svg);
    screen.addEventListener('keydown', keys);

    const pick = h('select', { 'aria-label': 'Samples' }, PRESETS.map(([k, t]) => h('option', { value: k }, t)), h('option', { value: 'own', hidden: true }, 'your own'));
    const inputs = Array.from({ length: 8 }, (_, i) => {
      const r = h('input', { type: 'range', min: -128, max: 127, step: 1, 'aria-label': `Sample x${i}` }), v = h('b');
      r.addEventListener('input', touch(() => {
        const x = st.blocks[0].map((q, k) => (k === i ? Number(r.value) : q));
        st.blocks = [x, [...x], [...x]]; pick.value = 'own'; compute();
      }));
      return { r, v, el: h('label', { class: 'pl-x' }, h('i', { text: `x${i}` }), r, v) };
    });
    pick.addEventListener('change', touch(() => {
      const p = PRESETS.find((q) => q[0] === pick.value);
      if (!p) return;
      const x = p[2] && p[2]();
      st.blocks = x ? [x, [...x], [...x]] : D.golden.blocks.map((q) => [...q]);
      compute();
    }));
    compute();
    if (!still && typeof IntersectionObserver !== 'undefined') {
      new IntersectionObserver((es) => {
        const on = es[es.length - 1].intersectionRatio > 0.45;
        if (on && !st.touched) { st.touched = true; st.s = 0; set(true); } else if (!on && st.play) set(false);
      }, { threshold: [0, 0.5] }).observe(screen);
    }
    return h('div', { class: 'pl' }, screen,
      h('div', { class: 'pl-bar' }, playBtn,
        h('span', { class: 'seg' }, h('button', { class: 'btn', type: 'button', 'aria-label': 'One clock back', onclick: touch(() => step(-1)) }, '−1'),
          h('button', { class: 'btn', type: 'button', 'aria-label': 'One clock forward', onclick: touch(() => step(1)) }, '+1')),
        h('span', { class: 'pl-now' }, 'clock ', big), track, seg('Speed', [[0.5, 'slow'], [1, 'normal'], [2.5, 'fast']], st.speed, (v) => { st.speed = v; })),
      h('div', { class: 'pl-doing' }, doRows.map((o) => o.el)),
      h('div', { class: 'pl-set' }, h('div', { class: 'ctl' }, h('label', {}, 'Samples ', pick),
        seg('Word length W', [8, 10, 14, 16].map((w) => [w, String(w)]), st.w, (v) => { st.w = v; compute(); })),
      h('div', { class: 'pl-xs' }, inputs.map((q) => q.el))),
      h('div', { class: 'pl-banks' }, BANKS.map(([t, b]) => h('div', { class: 'pl-bank' }, h('h4', { text: t }), h('div', {}, D.cells.filter((c) => c[0] === b).map(([, i]) => cells[`${b}${i}`].el))))));
  }

  return { NB, P, cfgOf, values, real, held, doing, inputAt, outputAt, seconds, clock, mount };
})(typeof Model !== 'undefined' ? Model : require('./model.js'));
if (typeof module !== 'undefined') module.exports = Player;
