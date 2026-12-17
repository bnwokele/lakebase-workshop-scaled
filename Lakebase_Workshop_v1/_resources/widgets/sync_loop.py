"""Section 6, closing diagram: the full loop between the app and the lakehouse. The app writes to Postgres, Lakebase CDF
tracks every change into Unity Catalog, a pipeline turns the changes into results, and a synced table brings the
results back into Lakebase, where the app reads them. Drawn by the attendee with a slider."""
from __future__ import annotations

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `
.sl .stage { background:#FFFFFF; border:1px solid var(--line); border-radius:10px; padding:6px 10px; }
.sl svg.dg { display:block; width:100%; height:auto; max-height:600px; } .sl svg.dg text { font-family:var(--sans); }
.sl .zl { fill:#16242A; font-size:40px; font-weight:700; } .sl .hd { fill:#16242A; font-size:34px; font-weight:700; }
.sl .hm { fill:#16242A; font-size:28px; font-weight:600; font-family:var(--mono); } .sl .sb { fill:#6B7A80; font-size:25px; font-weight:600; }
.sl .cp { fill:#16242A; font-size:24px; font-weight:600; } .sl .chx { fill:#16242A; font-size:24px; font-weight:600; }
.sl .chm { font-family:var(--mono); font-weight:500; } .sl .tg { fill:#16242A; font-size:26px; font-weight:600; }
.sl .tsub { fill:#6B7A80; font-size:23px; font-weight:600; } .sl .el { fill:#FF3621; font-size:28px; font-weight:500; font-family:var(--mono); }
.sl .bd { fill:#FF3621; font-size:21px; font-weight:600; } .sl .ci { fill:#00875B; font-size:38px; font-weight:700; }
.sl .ctl { display:flex; align-items:center; margin-top:14px; } .sl .ctl input[type=range] { flex:1; accent-color:#FF3621; height:28px; cursor:pointer; }
.sl .cap { min-height:26px; margin-top:10px; font-size:15.5px; } .sl .cap b { color:#FF3621; }
.sl .ticks { position:relative; height:18px; font-family:var(--mono); font-size:12.5px; color:var(--txt3); margin-top:2px; }
.sl .ticks span { position:absolute; transform:translateX(-50%); white-space:nowrap; } .sl .ticks span:first-child { transform:none; }
.sl .ticks span:last-child { transform:translateX(-100%); }`;
const NAVY = '#16242A', GREY = '#6B7A80', LINE = '#CBD4D8', CARD = '#F5F7F9', LAVA = '#FF3621';
const LOGO = (x, y, s) => `<svg x="${x}" y="${y}" width="${s}" height="${s}" viewBox="148 46 262 262"><path d="M148 116.336C148 77.4903 179.49 46 218.336 46H339.664C378.51 46 410 77.4903 410 116.336V237.664C410 276.51 378.51 308 339.664 308H218.336C179.49 308 148 276.51 148 237.664V116.336Z" fill="#FF3621"/><path d="M279.001 194.562C268.989 191.049 257.501 189.041 245.251 189.041C233.002 189.041 221.526 191.049 211.501 194.562V158.679H346.501V194.562C336.476 197.933 325.001 199.859 312.751 199.859C300.884 199.859 289.733 198.051 279.945 194.873L279.001 194.562Z" fill="#FABFBA"/><path d="M245.41 202.237C257.221 202.237 268.321 203.953 278.063 206.969L279.94 207.561C289.682 210.576 300.782 212.291 312.593 212.291C324.785 212.291 336.206 210.463 346.184 207.265H346.501V244.5H211.501V207.265H211.819C221.797 204.066 233.217 202.237 245.41 202.237Z" fill="#FFFFFF"/><rect x="211.501" y="109.5" width="135" height="37.2355" fill="#FABFBA"/></svg>`;
const LHLOGO = (x, y, s) => `<svg x="${x}" y="${y}" width="${s}" height="${s}" viewBox="147 45 262 262"><path d="M147.285 115.654C147.285 76.8092 178.775 45.3189 217.621 45.3189H338.95C377.795 45.3189 409.285 76.8092 409.285 115.654V236.983C409.285 275.829 377.795 307.319 338.95 307.319H217.621C178.775 307.319 147.285 275.829 147.285 236.983V115.654Z" fill="#FF3621"/><path d="M345.67 159.562V197.324H345.673L345.67 197.325V197.341H345.635C335.629 201.949 324.178 204.582 311.955 204.582C299.732 204.582 288.269 201.949 278.275 197.341H278.282C268.287 192.722 256.819 190.083 244.591 190.083C232.362 190.083 220.907 192.722 210.9 197.341H210.898V160.077H210.906V159.562L277.982 106.902L345.67 159.562Z" fill="#FABFBA"/><path d="M244.616 204.583C256.84 204.583 268.303 207.216 278.298 211.825H278.289C288.284 216.444 299.752 219.083 311.98 219.083C323.827 219.083 334.947 216.606 344.729 212.252L345.671 211.825V244.616H345.674C345.673 244.617 345.672 244.617 345.671 244.618V244.633H345.638C335.631 249.241 324.179 251.874 311.955 251.874C299.732 251.874 288.269 249.241 278.274 244.633H278.282C268.287 240.014 256.82 237.375 244.591 237.375C232.745 237.375 221.624 239.852 211.843 244.206L210.9 244.633H210.899L210.9 211.841V211.825H210.935C220.942 207.217 232.393 204.583 244.616 204.583Z" fill="#FFFFFF"/></svg>`;
const STROKE = (x, y, s, paths, c = LAVA, w = 2.4) => `<svg x="${x}" y="${y}" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round">${paths.map(d => `<path d="${d}"/>`).join('')}</svg>`;
const IC = {
  table: ['M3 5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z', 'M3 9h18', 'M3 15h18', 'M9 3v18'],
  sync: ['M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8', 'M3 3v5h5', 'M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16', 'M16 16h5v5'],
  flow: ['M4 6h6v6H4z', 'M14 12h6v6h-6z', 'M10 9h2a2 2 0 0 1 2 2v4'], lock: ['M5 11h14v10H5z', 'M8 11V7a4 4 0 0 1 8 0v4'],
  stream: ['M3 7c3 0 3-3 6-3s3 3 6 3 3-3 6-3', 'M3 13c3 0 3-3 6-3s3 3 6 3 3-3 6-3', 'M3 19c3 0 3-3 6-3s3 3 6 3 3-3 6-3'],
  wand: ['M15 4V2', 'M15 16v-2', 'M8 9h2', 'M20 9h2', 'M17.8 11.8 19 13', 'M15 9h0', 'M17.8 6.2 19 5', 'M3 21l9-9', 'M12.2 6.2 11 5'],
  app: ['M3 5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z', 'M3 9h18', 'M7 6h0', 'M10 6h0', 'M7 13h6', 'M7 17h10'],
  check: ['M5 12.5l4.5 4.5L19 7.5'],
};
// [id, appears at (slider 0..1)]: the stages of the loop
const AT = { zones: 0, app: 0.02, n0: 0.04, ev: 0.09, eW: 0.08, wL: 0.09, eC: 0.15, cdf: 0.16, h1: 0.19, trig: 0.27, eT: 0.28, sdp: 0.29,
  s1: 0.35, eS1: 0.36, na: 0.38, s2: 0.47, eS2: 0.48, nc: 0.50, syn: 0.59, eSy: 0.60, n5: 0.63, ro: 0.65, eR: 0.71, rL: 0.72 };
const STEPS = [
  [0, 'Drag the slider. On the left, <b>Lakebase</b>: the Postgres database your app runs on. On the right, the <b>lakehouse</b>.'],
  [0.08, 'Your app <b>writes</b> to its Postgres tables: inserts, updates, deletes.'],
  [0.15, '<b>Lakebase CDF</b> tracks every change into Unity Catalog, as a Delta history table: what you turned on in this section.'],
  [0.27, 'A <b>table update trigger</b> runs a Spark Declarative Pipeline as soon as new changes land.'],
  [0.35, 'Stage 1, <b>AUTO CDC</b>: rebuilds the current state of each row, as a streaming table.'],
  [0.47, 'Stage 2: <b>transforms the changes</b>, with your own SQL or Python (aggregates, joins, scores), into a materialized view.'],
  [0.59, 'A <b>synced table</b> brings the results back into Lakebase: a read-only Postgres table, kept up to date.'],
  [0.71, 'Your app <b>reads</b> them like any other Postgres table: no pipeline to call, no export to schedule.'],
  [0.80, 'The loop runs on its own: <b>every change flows through and comes back</b> to the app.'],
];
const C = { app: [-835, 22], n0: [-390, -315], cd: [100, -370], h1: [610, -370], tg: [610, -251], box: [610, -210], na: [610, 25], nc: [610, 300], sy: [100, 300], n5: [-390, 300] };
const LOOP = ['app', 'n0', 'cd', 'h1', 'tg', 'box', 'na', 'nc', 'sy', 'n5', 'app'];
const EDGES = [['eW', 'M -752 -18 C -700 -18 -705 -315 -654 -315'], ['eC', 'M -126 -370 L 316 -370'], ['eT', 'M 610 -290 L 610 -216'],
  ['eS1', 'M 610 -150 L 610 -62'], ['eS2', 'M 610 108 L 610 196'], ['eSy', 'M 326 300 L -126 300'], ['eR', 'M -654 300 C -705 300 -700 62 -752 62']];
function card(id, x, y, w, h, inner) { return `<g id="${id}" opacity="0"><rect x="${x}" y="${y}" width="${w}" height="${h}" rx="22" fill="#FFFFFF" stroke="${LINE}" stroke-width="2"/>${inner}</g>`; }
function chip(id, x, y, w, label, mono) { return `<g id="${id}" opacity="0"><rect class="cbg" x="${x}" y="${y}" width="${w}" height="46" rx="23" fill="${CARD}" stroke="${LINE}" stroke-width="1.5"/>
  <text class="chx${mono ? ' chm' : ''}" x="${x + w / 2}" y="${y + 31}" text-anchor="middle">${label}</text></g>`; }
function tag(id, cx, cy, w, icon, label, extra = '') { return `<g id="${id}" opacity="0"><rect x="${cx - w / 2}" y="${cy - 28}" width="${w}" height="56" rx="28" fill="#FFFFFF" stroke="${LINE}" stroke-width="2"/>
  ${STROKE(cx - w / 2 + 18, cy - 13, 26, IC[icon])}<text class="tg" x="${cx - w / 2 + 54}" y="${cy + 9}">${label}${extra}</text></g>`; }
function badge(x, y, w, icon, label) { return `<rect x="${x}" y="${y}" width="${w}" height="38" rx="19" fill="#FFFFFF" stroke="${LAVA}" stroke-width="1.5"/>
  ${STROKE(x + 14, y + 9, 20, IC[icon])}<text class="bd" x="${x + 42}" y="${y + 26}">${label}</text>`; }
function svg() {
  return `<svg class="dg" viewBox="-1010 -560 1980 1120">
    <g id="zones" opacity="0">
      <rect x="-700" y="-535" width="620" height="1080" rx="30" fill="#F9FAFB" stroke="${LINE}" stroke-width="2"/>${LOGO(-672, -517, 48)}<text class="zl" x="-610" y="-477">Lakebase</text>
      <rect x="280" y="-535" width="660" height="1080" rx="30" fill="#F9FAFB" stroke="${LINE}" stroke-width="2"/>${LHLOGO(308, -517, 48)}<text class="zl" x="370" y="-477">Lakehouse</text></g>
    <g id="sdp" opacity="0"><rect id="sdpR" x="300" y="-210" width="620" height="700" rx="24" fill="#FFFFFF" stroke="#9AA7AD" stroke-width="2" stroke-dasharray="8 8"/>
      ${STROKE(322, -196, 30, IC.flow)}<text class="cp" x="364" y="-171" style="font-size:28px;font-weight:700">Spark Declarative Pipeline</text></g>
    <g id="edges">${EDGES.map(([id, d]) => `<path id="${id}" d="${d}" fill="none" stroke="#9AA7AD" stroke-width="5" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>
      <path id="${id}h" fill="none" stroke="#9AA7AD" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" opacity="0"/>`).join('')}</g>
    <text id="wL" class="el" x="-712" y="-210" text-anchor="end" opacity="0">writes</text>
    <g id="rL" opacity="0"><text class="el" x="-712" y="190" text-anchor="end">reads</text></g>
    <g id="app" opacity="0"><rect x="-920" y="-73" width="170" height="190" rx="26" fill="${CARD}" stroke="${LINE}" stroke-width="2"/>
      ${STROKE(-868, -50, 66, IC.app, NAVY, 1.8)}<text class="hd" x="-835" y="64" text-anchor="middle" style="font-size:28px">Your</text><text class="hd" x="-835" y="98" text-anchor="middle" style="font-size:28px">app</text></g>
    ${card('n0', -650, -440, 520, 250, `${STROKE(-622, -410, 32, IC.table, NAVY, 2)}<text class="hd" x="-578" y="-383">Your tables</text><text class="sb" x="-622" y="-340">Postgres tables</text>`)}
    ${chip('ev0', -622, -300, 120, 'insert', 1)}${chip('ev1', -490, -300, 124, 'update', 1)}${chip('ev2', -354, -300, 118, 'delete', 1)}
    ${card('n5', -650, 175, 520, 250, `${STROKE(-622, 205, 32, IC.sync, NAVY, 2)}<text class="hd" x="-578" y="232">Results</text><text class="sb" x="-622" y="275">Postgres table · synced from Delta</text>`)}
    <g id="ro" opacity="0"><rect x="-622" y="300" width="170" height="46" rx="23" fill="${CARD}" stroke="${LINE}" stroke-width="1.5"/>${STROKE(-604, 311, 22, IC.lock, NAVY, 2.4)}<text class="chx" x="-574" y="331">read-only</text></g>
    ${tag('cdf', 100, -370, 268, 'sync', 'Lakebase CDF')}
    ${card('h1', 320, -450, 580, 160, `${STROKE(346, -428, 30, IC.table, NAVY, 2)}<text class="hm" x="388" y="-404">lb_&lt;table&gt;_history</text>
      <text class="sb" x="346" y="-362">Unity Catalog · Delta table</text><text class="cp" x="346" y="-322">every change tracked</text>`)}
    <g id="trig" opacity="0"><text class="tsub" x="628" y="-256">table update trigger</text><text class="tsub" x="628" y="-228">→ runs the pipeline</text></g>
    ${tag('s1', 610, -104, 320, 'stream', 'Stage 1 · AUTO CDC')}
    ${card('na', 330, -58, 560, 166, `${STROKE(356, -36, 30, IC.table, NAVY, 2)}<text class="hm" x="398" y="-12">&lt;table&gt;_current</text>
      <text class="sb" x="356" y="30">Unity Catalog · Delta table</text><text class="cp" x="356" y="72">current state of each row</text>${badge(640, -44, 230, 'stream', 'Streaming table')}`)}
    ${tag('s2', 610, 154, 440, 'wand', 'Stage 2 · transform the changes')}
    ${card('nc', 330, 204, 560, 200, `${STROKE(356, 228, 30, IC.table, NAVY, 2)}<text class="hm" x="398" y="252">&lt;table&gt;_results</text>
      <text class="sb" x="356" y="294">Unity Catalog · Delta table</text><text class="cp" x="356" y="336">aggregates, joins, scores:</text>
      <text class="cp" x="356" y="372">your SQL or Python</text>${badge(620, 218, 250, 'table', 'Materialized view')}`)}
    ${tag('syn', 100, 300, 410, 'sync', 'Synced table', '<tspan fill="#6B7A80"> (Snapshot)</tspan>')}
    <circle id="trav" r="15" fill="${LAVA}" opacity="0"/></svg>`;
}
function render({ model, el }) {
  const root = setup(el, 'sl');
  root.innerHTML = `<div class="stage">${svg()}</div><div class="cap"></div>
    <div class="ctl"><input type="range" min="0" max="1000" value="0" aria-label="The loop between Lakebase and the lakehouse"></div>
    <div class="ticks"><span style="left:0">Lakebase</span><span style="left:15%">CDF</span><span style="left:41%">pipeline</span>
      <span style="left:63%">synced table</span><span style="left:100%">the loop</span></div>`;
  const $ = (id) => root.querySelector('#' + id), cap = root.querySelector('.cap'), slider = root.querySelector('input');
  const cl = (x) => Math.max(0, Math.min(1, x)), eio = (x) => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
  const show = (id, f, dy = 6) => { const e = $(id); e.setAttribute('opacity', f.toFixed(3)); e.setAttribute('transform', `translate(0,${((1 - f) * dy).toFixed(2)})`); };
  EDGES.forEach(([id]) => {   // arrowheads at the end of each edge
    const p = $(id), L = p.getTotalLength(), end = p.getPointAtLength(L), pre = p.getPointAtLength(L - 12), ux = (end.x - pre.x) / 12, uy = (end.y - pre.y) / 12;
    $(id + 'h').setAttribute('d', `M ${end.x - ux * 15 - uy * 12} ${end.y - uy * 15 + ux * 12} L ${end.x} ${end.y} L ${end.x - ux * 15 + uy * 12} ${end.y - uy * 15 - ux * 12}`);
  });
  function draw(u) {
    const f = (k, d = 0.035) => eio(cl((u - AT[k]) / d));
    ['zones', 'app', 'n0', 'cdf', 'h1', 'trig', 'sdp', 's1', 'na', 's2', 'nc', 'syn', 'n5', 'ro', 'wL', 'rL'].forEach(k => show(k, f(k), k === 'zones' || k === 'sdp' ? 0 : 6));
    ['ev0', 'ev1', 'ev2'].forEach((k, i) => show(k, eio(cl((u - AT.ev - i * 0.012) / 0.03))));
    EDGES.forEach(([id]) => { const d = eio(cl((u - AT[id]) / 0.05)); $(id).setAttribute('stroke-dashoffset', (1 - d).toFixed(4)); $(id).setAttribute('opacity', d > 0.003 ? 1 : 0);
      $(id + 'h').setAttribute('opacity', cl((d - 0.75) / 0.25).toFixed(3)); });
    // the loop: in the last part of the slider, a dot travels app -> ... -> app, lighting up what it passes
    const lp = cl((u - 0.83) / 0.17), tv = $('trav');
    if (lp > 0 && lp < 1) {
      const pos = lp * (LOOP.length - 1), i = Math.min(LOOP.length - 2, Math.floor(pos)), w = eio(pos - i), p = C[LOOP[i]], q = C[LOOP[i + 1]];
      tv.setAttribute('cx', (p[0] + (q[0] - p[0]) * w).toFixed(1)); tv.setAttribute('cy', (p[1] + (q[1] - p[1]) * w).toFixed(1)); tv.setAttribute('opacity', 1);
    } else tv.setAttribute('opacity', 0);
    const hot = lp > 0 && lp < 1 ? LOOP[Math.min(LOOP.length - 1, Math.round(lp * (LOOP.length - 1)))] : null;
    ['ev0', 'ev1', 'ev2'].forEach(k => $(k).querySelector('.cbg').setAttribute('fill', hot === 'n0' ? 'rgba(255,54,33,.18)' : CARD));
    $('sdpR').setAttribute('stroke', hot === 'box' || hot === 'na' || hot === 'nc' ? LAVA : '#9AA7AD');
    cap.innerHTML = STEPS.filter(s => u >= s[0]).pop()[1];
  }
  slider.addEventListener('input', () => draw(slider.value / 1000));
  draw(0);
}
export default { render };
"""


class SyncLoopWidget(LBWidget):
    _esm = BASE_JS + _JS
