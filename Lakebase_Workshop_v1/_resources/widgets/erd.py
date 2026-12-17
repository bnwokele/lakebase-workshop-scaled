"""Schema explorer: the live `shop` schema as an entity-relationship diagram you can zoom, pan and click through.

Read from Postgres' catalog each time (tables, columns, keys, CHECK constraints, indexes, row counts), so it shows
what is really there: run it again after Section 4's merge and the new tables appear.

    from widgets import SchemaERDWidget
    display(SchemaERDWidget())                     # production
    display(SchemaERDWidget(branch="agent-a"))     # any branch of your project
"""
from __future__ import annotations

import traitlets

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `
.erd .tools { position:absolute; left:14px; top:14px; display:flex; gap:6px; z-index:2; }
.erd .tools .btn { min-height:34px; padding:4px 12px; font-size:14px; }
.erd .msg { position:absolute; left:14px; top:60px; z-index:2; color:var(--err); font-family:var(--mono); font-size:14px; }
.erd .canvas { position:relative; height:620px; background:var(--oat-l); overflow:hidden; cursor:grab; border:1px solid var(--line); border-radius:12px;
  background-image:radial-gradient(#DAD7D0 1px, transparent 1px); background-size:20px 20px; }
.erd .canvas.panning { cursor:grabbing; }
.erd .canvas > svg { width:100%; height:100%; display:block; user-select:none; }
.erd .panel .ph .ico svg { width:20px; height:20px; }
.erd .legend { position:absolute; left:14px; bottom:12px; z-index:2; font-family:var(--mono); font-size:12.5px; color:var(--txt2);
  background:var(--white); border:1px solid var(--line); border-radius:8px; padding:7px 12px; display:flex; gap:14px; align-items:center; }
.erd .zoom { position:absolute; right:14px; bottom:12px; z-index:2; font-family:var(--mono); font-size:13px; color:var(--txt2); }
.erd .panel { position:absolute; top:0; right:0; bottom:0; width:400px; background:var(--white); border-left:1px solid var(--line);
  z-index:3; overflow:auto; cursor:default; }
.erd .panel .ph { padding:14px 18px; border-bottom:1px solid var(--line); display:flex; align-items:center; gap:10px;
  position:sticky; top:0; background:var(--white); z-index:2; }
.erd .panel .ph h4 { margin:0; font-size:16px; font-weight:500; flex:1; font-family:var(--mono); display:flex; align-items:center; gap:8px; }
.erd .panel .x { background:none; border:none; color:var(--txt2); font-size:22px; cursor:pointer; line-height:1; }
.erd .panel section { padding:14px 18px; border-bottom:1px solid var(--line); }
.erd .panel .label { display:block; margin-bottom:8px; }
.erd .panel table.t { font-size:13.5px; } .erd .panel table.t td { padding:8px 10px; }
.erd .panel .def { font-family:var(--mono); font-size:13px; background:var(--oat-l); border:1px solid var(--line); border-radius:6px;
  padding:7px 10px; margin:6px 0; white-space:pre-wrap; word-break:break-word; }
.erd .panel .rel { font-family:var(--mono); font-size:14px; margin:4px 0; }
.erd .panel .link { color:var(--blue); cursor:pointer; text-decoration:underline; }
.erd .panel .sample { overflow:auto; max-height:300px; margin-top:8px; }
.erd .badge { display:inline-block; font-family:var(--mono); font-size:10.5px; padding:1px 5px; border-radius:3px; margin-right:4px; }
.erd .b-pk { background:#FFE7A3; color:#7A5800; } .erd .b-fk { background:var(--blue-l); color:var(--blue); } .erd .b-uq { background:#ECE6F8; color:#5B3FA8; }
/* SVG */
.erd .tbl rect.box { fill:#fff; stroke:var(--line); stroke-width:1; }
.erd .tbl rect.hd { fill:var(--white); }
.erd .tbl line.sep { stroke:var(--line); }
.erd .tbl text { font-family:"DM Mono",monospace; font-size:14px; fill:var(--txt); }
.erd .tbl text.tn { font-size:16px; fill:var(--txt); }
.erd .tbl text.rc { fill:var(--txt3); font-size:12.5px; }
.erd .tbl text.ty { fill:var(--txt2); font-size:13px; }
.erd .tbl text.pk { fill:var(--blue); }
.erd .tbl rect.row:hover { fill:var(--oat-l); }
.erd .tbl { cursor:pointer; } .erd .tbl .hd, .erd .tbl .tn, .erd .tbl .ti { cursor:move; }
.erd .tbl .ti { color:var(--lava); }
.erd .tbl.sel rect.box { stroke:var(--lava); stroke-width:2; }
.erd .tbl.dim { opacity:.3; } .erd path.edge.dim, .erd g.mk.dim { opacity:.15; }
.erd path.edge { fill:none; stroke:#8D9A9E; stroke-width:1.5; }
.erd path.edge.hl { stroke:var(--blue); stroke-width:2.4; }
.erd g.mk path { fill:none; stroke:#8D9A9E; stroke-width:1.5; } .erd g.mk.hl path { stroke:var(--blue); stroke-width:2.2; }
.erd text.edge-l { font-family:"DM Mono",monospace; font-size:12.5px; fill:var(--blue); paint-order:stroke; stroke:var(--oat-l); stroke-width:4px; }
`;
const W = 310, HD = 48, RH = 32, GAPX = 140, GAPY = 50;
function render({ model, el }) {
  const root = setup(el, 'erd');
  const call = rpc(model);
  const pos = {};                  // table -> {x, y}, kept across refreshes and redraws
  let view = { k: 1, x: 0, y: 0 }, sel = null, hoverT = null, fitted = false;
  root.innerHTML = `<div class="card">
    <div class="canvas"><div class="tools">
      <button class="btn ghost" data-a="in" title="Zoom in">+</button><button class="btn ghost" data-a="out" title="Zoom out">&minus;</button>
      <button class="btn ghost" data-a="fit">Fit</button><button class="btn ghost" data-a="layout">Tidy</button>
      <button class="btn ghost" data-a="refresh">Refresh</button></div><div class="msg" data-el="sub"></div>
      <svg><defs></defs><g data-el="vp"><g data-el="edges"></g><g data-el="tbls"></g></g></svg>
      <div class="legend"><span><span class="badge b-pk">PK</span>primary key</span><span><span class="badge b-fk">FK</span>foreign key</span>
        <span><span class="badge b-uq">UQ</span>unique</span><span>? nullable</span><span class="faint">scroll to zoom &middot; drag to pan &middot; click a table</span></div>
      <div class="zoom" data-el="zoom"></div></div></div>`;
  const canvas = root.querySelector('.canvas'), svg = root.querySelector('.canvas > svg');
  const vp = root.querySelector('[data-el=vp]'), gE = root.querySelector('[data-el=edges]'), gT = root.querySelector('[data-el=tbls]');
  const NS = 'http://www.w3.org/2000/svg';
  const s = (tag, attrs, parent) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; };
  const data = () => model.get('erd') || { tables: [] };
  const byName = () => Object.fromEntries(data().tables.map(t => [t.name, t]));
  const height = (t) => HD + t.columns.length * RH + 6;
  const fks = () => data().tables.flatMap(t => t.fks.map(f => ({ ...f, table: t.name })));

  function layout(force) {
    const T = byName(), rank = {};
    const r = (n, seen) => {
      if (rank[n] != null) return rank[n];
      if (seen.has(n)) return 0; seen.add(n);
      const parents = (T[n] ? T[n].fks : []).map(f => f.ref_table).filter(p => p !== n && T[p]);
      return rank[n] = parents.length ? 1 + Math.max(...parents.map(p => r(p, seen))) : 0;
    };
    Object.keys(T).forEach(n => r(n, new Set()));
    const cols = {};
    Object.keys(T).sort().forEach(n => (cols[rank[n]] = cols[rank[n]] || []).push(n));
    const ranks = Object.keys(cols).map(Number).sort((a, b) => a - b);
    const order = {};
    ranks.forEach(k => {
      if (k > 0) {   // children next to their parents
        const bc = n => { const ps = T[n].fks.map(f => order[f.ref_table]).filter(v => v != null); return ps.length ? ps.reduce((a, b) => a + b) / ps.length : 0; };
        cols[k].sort((a, b) => bc(a) - bc(b));
      }
      let y = 0;
      cols[k].forEach((n, i) => {
        order[n] = i;
        if (force || !pos[n]) pos[n] = { x: k * (W + GAPX), y };
        y += height(T[n]) + GAPY;
      });
    });
    const maxH = Math.max(...ranks.map(k => cols[k].reduce((a, n) => a + height(T[n]) + GAPY, -GAPY)));
    ranks.forEach(k => {  // center each column vertically
      const h = cols[k].reduce((a, n) => a + height(T[n]) + GAPY, -GAPY), off = (maxH - h) / 2;
      if (force || !fitted) cols[k].forEach(n => pos[n].y += off);
    });
  }

  function colY(t, col) { const i = t.columns.findIndex(c => c.name === col); return HD + Math.max(0, i) * RH + RH / 2; }
  function related(n) {
    const out = new Set([n]);
    fks().forEach(f => { if (f.table === n) out.add(f.ref_table); if (f.ref_table === n) out.add(f.table); });
    return out;
  }
  function drawEdges() {
    gE.innerHTML = '';
    const T = byName(), focus = sel || hoverT, rel = focus ? related(focus) : null;
    fks().forEach(f => {
      const c = T[f.table], p = T[f.ref_table]; if (!c || !p) return;
      const pc = pos[f.table], pp = pos[f.ref_table];
      const y1 = pc.y + colY(c, f.cols[0]), y2 = pp.y + colY(p, f.ref_cols[0]);
      let x1, x2, d1, d2;
      if (f.table === f.ref_table) { x1 = pc.x + W; x2 = pc.x + W; d1 = 1; d2 = 1; }
      else if (pp.x + W < pc.x) { x1 = pc.x; x2 = pp.x + W; d1 = -1; d2 = 1; }
      else if (pc.x + W < pp.x) { x1 = pc.x + W; x2 = pp.x; d1 = 1; d2 = -1; }
      else { x1 = pc.x + W; x2 = pp.x + W; d1 = 1; d2 = 1; }
      const on = focus && (f.table === focus || f.ref_table === focus), cls = focus ? (on ? 'hl' : 'dim') : '';
      const a1 = x1 + d1 * 14, a2 = x2 + d2 * 14;
      // tables standing between the two ends: go around them through a free horizontal channel
      const lo = Math.min(x1, x2), hi = Math.max(x1, x2);
      const between = data().tables.filter(o => o.name !== f.table && o.name !== f.ref_table &&
        pos[o.name].x > lo - 1 && pos[o.name].x + W < hi + 1);
      const hits = between.filter(o => { const top = pos[o.name].y - 12, bot = pos[o.name].y + height(o) + 12;
        return Math.max(y1, y2) > top && Math.min(y1, y2) < bot; });
      let d;
      if (hits.length && f.table !== f.ref_table) {
        const above = Math.min(...between.map(o => pos[o.name].y)) - 22, below = Math.max(...between.map(o => pos[o.name].y + height(o))) + 22;
        const mid = (y1 + y2) / 2, cy = Math.abs(above - mid) < Math.abs(below - mid) ? above : below;
        const g1 = x1 + d1 * GAPX / 2, g2 = x2 + d2 * GAPX / 2, R = 12;
        const sy1 = Math.sign(cy - y1) || 1, sy2 = Math.sign(y2 - cy) || 1, sx = Math.sign(g2 - g1) || 1;
        d = `M${x1},${y1} L${g1 - d1 * R},${y1} Q${g1},${y1} ${g1},${y1 + sy1 * R} L${g1},${cy - sy1 * R} Q${g1},${cy} ${g1 + sx * R},${cy}` +
            ` L${g2 - sx * R},${cy} Q${g2},${cy} ${g2},${cy + sy2 * R} L${g2},${y2 - sy2 * R} Q${g2},${y2} ${g2 - d2 * R},${y2} L${x2},${y2}`;
      } else {
        const bend = Math.max(50, Math.abs(x2 - x1) / 2);
        d = `M${x1},${y1} L${a1},${y1} C${a1 + d1 * bend},${y1} ${a2 + d2 * bend},${y2} ${a2},${y2} L${x2},${y2}`;
      }
      const path = s('path', { class: 'edge ' + cls, d }, gE);
      const m1 = s('g', { class: 'mk ' + cls }, gE);   // crow's foot on the many (child) side
      s('path', { d: `M${x1 + d1 * 12},${y1} L${x1},${y1 - 6} M${x1 + d1 * 12},${y1} L${x1},${y1 + 6} M${x1 + d1 * 12},${y1 - 6} L${x1 + d1 * 12},${y1 + 6}` }, m1);
      const m2 = s('g', { class: 'mk ' + cls }, gE);   // two bars on the one (parent) side
      s('path', { d: `M${x2 + d2 * 6},${y2 - 6} L${x2 + d2 * 6},${y2 + 6} M${x2 + d2 * 10},${y2 - 6} L${x2 + d2 * 10},${y2 + 6}` }, m2);
      if (on) { const L = path.getTotalLength(), mp = path.getPointAtLength(L / 2);
        const t = s('text', { class: 'edge-l', x: mp.x, y: mp.y - 7, 'text-anchor': 'middle' }, gE);
        t.textContent = `${f.cols.join(',')} → ${f.ref_table}.${f.ref_cols.join(',')}`; }
    });
  }
  function drawTables() {
    gT.innerHTML = '';
    const focus = sel || hoverT, rel = focus ? related(focus) : null;
    data().tables.forEach(t => {
      const p = pos[t.name], h = height(t);
      const g = s('g', { class: 'tbl' + (sel === t.name ? ' sel' : '') + (rel && !rel.has(t.name) ? ' dim' : ''), transform: `translate(${p.x},${p.y})` }, gT);
      g.dataset.t = t.name;
      s('rect', { class: 'box', width: W, height: h, rx: 9 }, g);
      s('rect', { class: 'hd', x: 1, y: 1, width: W - 2, height: HD - 1, rx: 8 }, g);
      s('line', { class: 'sep', x1: 0, x2: W, y1: HD, y2: HD }, g);
      const ti = s('g', { class: 'ti', transform: 'translate(14,14)' }, g);
      ti.innerHTML = '<rect x="1" y="2" width="18" height="16" rx="2" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M1 7h18M7 7v11" stroke="currentColor" stroke-width="1.6" fill="none"/>';
      const tn = s('text', { class: 'tn', x: 42, y: 30 }, g); tn.textContent = t.name;
      const rc = s('text', { class: 'rc', x: W - 14, y: 30, 'text-anchor': 'end' }, g); rc.textContent = `${Number(t.rows).toLocaleString()} rows`;
      const fkc = new Set(t.fks.flatMap(f => f.cols)), uq = new Set(t.uniques.flat());
      t.columns.forEach((c, i) => {
        const y = HD + i * RH;
        const row = s('rect', { class: 'row', x: 1, y, width: W - 2, height: RH, fill: 'transparent' }, g); row.dataset.c = c.name;
        let x = 12;
        const badge = (txt, fill, color) => { s('rect', { x, y: y + 8, width: 24, height: 16, rx: 3, fill }, g);
          const b = s('text', { x: x + 12, y: y + 20, 'text-anchor': 'middle', style: `font-size:10.5px;fill:${color}` }, g); b.textContent = txt; x += 28; };
        if (c.pk) badge('PK', '#FFE7A3', '#7A5800');
        if (fkc.has(c.name)) badge('FK', '#DCE9FC', '#1B4F9C');
        if (!c.pk && uq.has(c.name)) badge('UQ', '#E6E2F6', '#4B3A8C');
        const nm = s('text', { class: c.pk ? 'pk' : '', x: Math.max(x + 4, 72), y: y + 21 }, g); nm.textContent = c.name;
        const ty = s('text', { class: 'ty', x: W - 14, y: y + 21, 'text-anchor': 'end' }, g); ty.textContent = c.type + (c.nullable ? ' ?' : '');
      });
    });
  }
  const applyView = () => { vp.setAttribute('transform', `translate(${view.x},${view.y}) scale(${view.k})`);
    root.querySelector('[data-el=zoom]').textContent = Math.round(view.k * 100) + '%'; };
  function fit() {
    const ts = data().tables; if (!ts.length) return;
    const xs = ts.map(t => pos[t.name].x), ys = ts.map(t => pos[t.name].y);
    const x0 = Math.min(...xs) - 40, y0 = Math.min(...ys) - 40, x1 = Math.max(...xs) + W + 40, y1 = Math.max(...ts.map(t => pos[t.name].y + height(t))) + 80;
    const r = canvas.getBoundingClientRect(), cw = r.width - (sel ? 400 : 0), ch = r.height - 40;
    if (cw <= 0 || ch <= 0) return;
    view.k = Math.min(1.3, cw / (x1 - x0), ch / (y1 - y0));
    view.x = (cw - (x1 - x0) * view.k) / 2 - x0 * view.k; view.y = (ch - (y1 - y0) * view.k) / 2 - y0 * view.k + 30;
    applyView();
  }
  function zoomAt(f, cx, cy) {
    const k = Math.min(3, Math.max(0.25, view.k * f)); f = k / view.k;
    view.x = cx - (cx - view.x) * f; view.y = cy - (cy - view.y) * f; view.k = k; applyView();
  }
  function redraw() { drawEdges(); drawTables(); }

  // ── side panel ────────────────────────────────────────────────
  function closePanel() { const p = canvas.querySelector('.panel'); if (p) p.remove(); }
  function openPanel(n) {
    closePanel();
    const t = byName()[n]; if (!t) return;
    const fkc = new Set(t.fks.flatMap(f => f.cols)), uq = new Set(t.uniques.flat());
    const incoming = fks().filter(f => f.ref_table === n && f.table !== n);
    const p = h('div', { className: 'panel' }, `<div class="ph"><h4>${icon('table')}${esc(n)}</h4>
        <span class="pill">${Number(t.rows).toLocaleString()} rows</span><button class="x" title="Close">&times;</button></div>
      <section><span class="label">columns</span><table class="t plain"><tbody>${t.columns.map(c => `<tr><td>${c.pk ? '<span class="badge b-pk">PK</span>' : ''}${
          fkc.has(c.name) ? '<span class="badge b-fk">FK</span>' : ''}${!c.pk && uq.has(c.name) ? '<span class="badge b-uq">UQ</span>' : ''}${esc(c.name)}</td>
          <td class="muted">${esc(c.type)}${c.nullable ? '' : ' not null'}${c.identity ? ' identity' : ''}${c.default && !c.identity ? `<br><span class="faint">default ${esc(c.default)}</span>` : ''}</td></tr>`).join('')}</tbody></table></section>
      ${t.fks.length ? `<section><span class="label">references</span>${t.fks.map(f => `<div class="rel">${esc(f.cols.join(', '))} &rarr; <span class="link" data-go="${esc(f.ref_table)}">${esc(f.ref_table)}</span>.${esc(f.ref_cols.join(', '))}</div>`).join('')}</section>` : ''}
      ${incoming.length ? `<section><span class="label">referenced by</span>${incoming.map(f => `<div class="rel"><span class="link" data-go="${esc(f.table)}">${esc(f.table)}</span>.${esc(f.cols.join(', '))}</div>`).join('')}</section>` : ''}
      ${t.checks.length ? `<section><span class="label">rules the database enforces</span>${t.checks.map(c => `<div class="def">${esc(c.def)}</div>`).join('')}</section>` : ''}
      ${t.indexes.length ? `<section><span class="label">indexes</span>${t.indexes.map(i => `<div class="def">${esc(i)}</div>`).join('')}</section>` : ''}
      <section><span class="label">sample rows</span><button class="btn ghost" data-el="sample">Show 10 rows</button>
        <div class="sample"></div></section>`);
    canvas.appendChild(p);
    p.querySelector('.x').onclick = () => { sel = null; closePanel(); redraw(); };
    p.querySelectorAll('[data-go]').forEach(a => a.onclick = () => select(a.dataset.go, true));
    const sb = p.querySelector('[data-el=sample]'), out = p.querySelector('.sample');
    sb.onclick = async () => {
      sb.disabled = true; out.innerHTML = '<span class="spin"></span>';
      try {
        const r = await call('sample', { table: n });
        out.innerHTML = '<table class="t"><thead><tr>' + r.columns.map(c => `<th>${esc(c)}</th>`).join('') + '</tr></thead><tbody>' +
          r.rows.map(row => '<tr>' + row.map(v => `<td class="mono">${esc(v)}</td>`).join('') + '</tr>').join('') + '</tbody></table>';
      } catch (e) { out.innerHTML = `<div class="err-box">${esc(e.message)}</div>`; }
      sb.disabled = false;
    };
  }
  function select(n, center) {
    sel = n; redraw(); openPanel(n);
    const cr = canvas.getBoundingClientRect(), sx = pos[n].x * view.k + view.x;
    if (sx + W * view.k > cr.width - 410 || sx < 0) center = true;   // keep it out from under the panel
    if (center) { const r = canvas.getBoundingClientRect(), t = byName()[n], p = pos[n];
      view.x = (r.width - 400) / 2 - (p.x + W / 2) * view.k; view.y = r.height / 2 - (p.y + height(t) / 2) * view.k; applyView(); }
  }

  // ── interactions ──────────────────────────────────────────────
  let drag = null;
  svg.addEventListener('pointerdown', (e) => {
    const g = e.target.closest('g.tbl'), pt = { x: e.clientX, y: e.clientY };
    if (g && (e.target.classList.contains('hd') || e.target.classList.contains('tn'))) {
      drag = { kind: 'table', n: g.dataset.t, start: pt, orig: { ...pos[g.dataset.t] }, moved: false };
    } else { drag = { kind: 'pan', start: pt, orig: { x: view.x, y: view.y }, moved: false, target: g ? g.dataset.t : null }; canvas.classList.add('panning'); }
    svg.setPointerCapture(e.pointerId);
  });
  svg.addEventListener('pointermove', (e) => {
    if (!drag) {
      const g = e.target.closest('g.tbl'), n = g ? g.dataset.t : null;
      if (n !== hoverT && !sel) { hoverT = n; redraw(); }
      return;
    }
    const dx = e.clientX - drag.start.x, dy = e.clientY - drag.start.y;
    if (Math.abs(dx) + Math.abs(dy) > 3) drag.moved = true;
    if (drag.kind === 'table') { pos[drag.n] = { x: drag.orig.x + dx / view.k, y: drag.orig.y + dy / view.k }; redraw(); }
    else { view.x = drag.orig.x + dx; view.y = drag.orig.y + dy; applyView(); }
  });
  svg.addEventListener('pointerup', (e) => {
    const d = drag; drag = null; canvas.classList.remove('panning');
    if (!d || d.moved) return;
    const n = d.kind === 'table' ? d.n : d.target;
    if (n) select(n, false); else if (sel) { sel = null; closePanel(); redraw(); }
  });
  svg.addEventListener('pointerleave', () => { if (!drag && hoverT && !sel) { hoverT = null; redraw(); } });
  svg.addEventListener('wheel', (e) => { e.preventDefault(); const r = svg.getBoundingClientRect();
    zoomAt(Math.exp(-e.deltaY * 0.0015), e.clientX - r.left, e.clientY - r.top); }, { passive: false });
  root.querySelector('.tools').addEventListener('click', async (e) => {
    const a = e.target.closest('[data-a]'); if (!a) return;
    const r = svg.getBoundingClientRect();
    if (a.dataset.a === 'in') zoomAt(1.25, r.width / 2, r.height / 2);
    if (a.dataset.a === 'out') zoomAt(0.8, r.width / 2, r.height / 2);
    if (a.dataset.a === 'fit') fit();
    if (a.dataset.a === 'layout') { layout(true); redraw(); fit(); }
    if (a.dataset.a === 'refresh') { a.disabled = true; try { await call('refresh'); } catch (err) { console.error(err); } a.disabled = false; }
  });

  function update() {
    const d = data();
    root.querySelector('[data-el=sub]').textContent = d.error || '';
    layout(false); redraw();
    if (!fitted && d.tables.length) { requestAnimationFrame(() => { fit(); fitted = true; }); }
    if (sel && byName()[sel]) openPanel(sel); else if (sel) { sel = null; closePanel(); }
  }
  model.on('change:erd', update); update();
  const ro = new ResizeObserver(() => { if (!fitted && data().tables.length) { fit(); fitted = canvas.getBoundingClientRect().width > 0; } });
  ro.observe(canvas);
  return () => ro.disconnect();
}
export default { render };
"""

_TYPES = {"int2": "smallint", "int4": "int", "int8": "bigint", "float4": "real", "float8": "double", "bool": "boolean",
          "varchar": "varchar", "bpchar": "char", "timestamptz": "timestamptz", "timestamp": "timestamp"}


def _type(r) -> str:
    t = _TYPES.get(r.udt_name, r.udt_name)
    if r.udt_name == "numeric" and r.numeric_precision:
        return f"numeric({int(r.numeric_precision)},{int(r.numeric_scale or 0)})"
    if r.udt_name in ("varchar", "bpchar") and r.character_maximum_length:
        return f"{t}({int(r.character_maximum_length)})"
    return t


def schema_model(branch: str = "production") -> dict:
    """Tables, columns, keys, CHECKs, indexes and row counts of schema `shop` on a branch, read from the catalog."""
    from setup import PG_SCHEMA as S, sql
    try:
        cols = sql("""SELECT c.table_name, c.column_name, c.udt_name, c.is_nullable, c.column_default, c.is_identity,
                             c.character_maximum_length, c.numeric_precision, c.numeric_scale
                      FROM information_schema.columns c
                      JOIN information_schema.tables t ON t.table_schema = c.table_schema AND t.table_name = c.table_name
                      WHERE c.table_schema = %s AND t.table_type = 'BASE TABLE'
                      ORDER BY c.table_name, c.ordinal_position""", (S,), branch=branch)
        cons = sql("""SELECT cl.relname AS table_name, c.conname, c.contype::text AS contype, pg_get_constraintdef(c.oid) AS definition,
                             ARRAY(SELECT a.attname::text FROM unnest(c.conkey) WITH ORDINALITY k(n, o)
                                   JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = k.n ORDER BY k.o) AS cols,
                             rc.relname AS ref_table,
                             ARRAY(SELECT a.attname::text FROM unnest(c.confkey) WITH ORDINALITY k(n, o)
                                   JOIN pg_attribute a ON a.attrelid = c.confrelid AND a.attnum = k.n ORDER BY k.o) AS ref_cols
                      FROM pg_constraint c
                      JOIN pg_class cl ON cl.oid = c.conrelid
                      JOIN pg_namespace n ON n.oid = cl.relnamespace
                      LEFT JOIN pg_class rc ON rc.oid = c.confrelid
                      WHERE n.nspname = %s AND c.contype IN ('p', 'f', 'u', 'c')
                      ORDER BY 1, 2""", (S,), branch=branch)
        idx = sql("""SELECT i.tablename, i.indexdef FROM pg_indexes i
                     WHERE i.schemaname = %s
                       AND NOT EXISTS (SELECT 1 FROM pg_constraint c WHERE c.conname = i.indexname
                                       AND c.connamespace = (SELECT oid FROM pg_namespace WHERE nspname = %s))
                     ORDER BY 1, 2""", (S, S), branch=branch)
    except Exception as e:
        return {"schema": S, "branch": branch, "tables": [], "error": f"Can't read the schema: {str(e).splitlines()[0][:200]}"}
    names = list(dict.fromkeys(cols.table_name))
    counts = {}
    if names:
        q = " UNION ALL ".join(f"SELECT '{t}' AS t, count(*) AS n FROM {S}.\"{t}\"" for t in names)
        counts = dict(sql(q, branch=branch).values.tolist())
    tables = []
    for t in names:
        tc = cons[cons.table_name == t]
        pk = set(next(iter(tc[tc.contype == "p"].cols), []) or [])
        tables.append({
            "name": t, "rows": int(counts.get(t, 0)),
            "columns": [{"name": r.column_name, "type": _type(r), "nullable": r.is_nullable == "YES", "pk": r.column_name in pk,
                         "identity": r.is_identity == "YES", "default": r.column_default}
                        for r in cols[cols.table_name == t].itertuples()],
            "fks": [{"name": r.conname, "cols": list(r.cols), "ref_table": r.ref_table, "ref_cols": list(r.ref_cols)}
                    for r in tc[tc.contype == "f"].itertuples()],
            "uniques": [list(r.cols) for r in tc[tc.contype == "u"].itertuples()],
            "checks": [{"name": r.conname, "def": r.definition} for r in tc[tc.contype == "c"].itertuples()],
            "indexes": list(idx[idx.tablename == t].indexdef),
        })
    return {"schema": S, "branch": branch, "tables": tables}


class SchemaERDWidget(LBWidget):
    _esm = BASE_JS + _JS
    erd = traitlets.Dict().tag(sync=True)

    def __init__(self, branch: str = "production", **kw):
        super().__init__(**kw)
        self.branch = branch
        self.erd = schema_model(branch)

    def on_refresh(self):
        self.erd = schema_model(self.branch)
        return {"tables": len(self.erd.get("tables", []))}

    def on_sample(self, table):
        from setup import PG_SCHEMA as S, sql
        if table not in {t["name"] for t in self.erd.get("tables", [])}:
            raise ValueError(f"unknown table {table}")
        df = sql(f'SELECT * FROM {S}."{table}" LIMIT 10', branch=self.branch)
        return {"columns": list(df.columns), "rows": df.values.tolist()}
