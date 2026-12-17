"""Section 4: the Lakebase development loop, drawn by the attendee with a slider (nothing plays on its own).

Agents each get a branch of production, every pull request gets its own branch for preview and QA, and the tested
migration is applied to production, where the loop starts again."""
from __future__ import annotations

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `
.dl .stage { background:#F5F6F7; border-radius:10px; padding:8px 12px 4px; }
.dl svg.loop { display:block; width:100%; height:auto; max-height:560px; }
.dl svg.loop text { font-family:var(--sans); }
.dl .arc { fill:none; stroke-linecap:round; stroke-linejoin:round; }
.dl .lab { fill:#FF3621; font-size:26px; font-weight:700; } .dl .legc { fill:#8A9499; font-size:24px; font-weight:600; }
.dl .cen { fill:#1B3139; font-size:36px; font-weight:700; letter-spacing:-.4px; }
.dl .hl { fill:#1B3139; font-size:31px; font-weight:700; letter-spacing:-.3px; } .dl .sn { fill:#6B7780; font-size:19px; }
.dl .ctl { display:flex; align-items:center; gap:16px; margin-top:14px; }
.dl .ctl input[type=range] { flex:1; accent-color:#FF3621; height:28px; cursor:pointer; }
.dl .cap { min-height:26px; margin-top:10px; font-size:15.5px; } .dl .cap b { color:#FF3621; }
.dl .ticks { position:relative; height:18px; font-family:var(--mono); font-size:12.5px; color:var(--txt3); margin-top:2px; }
.dl .ticks span { position:absolute; transform:translateX(-50%); white-space:nowrap; } .dl .ticks span:first-child { transform:none; }
.dl .ticks span:last-child { transform:translateX(-100%); }`;
const SVG = `<svg class="loop" viewBox="70 60 1120 760">
  <g id="legend"><circle cx="124" cy="202" r="8.3" fill="#FF3621"/><text x="150" y="213" class="lab">Main branch</text>
    <path d="M 115 243 H 133" class="arc" stroke="#8A9499" stroke-width="5"/><text x="150" y="254" class="legc">Child branch</text></g>
  <path id="loop" class="arc" stroke="#FF3621" stroke-width="6" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1" d="M 568 257 A 208 208 0 1 1 389.522 358.183"/>
  <g id="arrows" opacity="0" fill="#FF3621"><path d="M 396.40 346.73 L 391.33 371.68 L 386.88 362.59 L 376.76 362.92 Z"/>
    <path d="M 743.92 353.26 L 722.93 338.84 L 733.04 338.29 L 736.69 328.85 Z"/><path d="M 547.75 672.42 L 572.03 664.76 L 566.24 673.07 L 571.44 681.75 Z"/></g>
  <path id="brA" class="arc" stroke="#8A9499" stroke-width="5" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1" d="M 765.251 399.001 C 750 404 727.988 405 727.988 428.945 A 164 164 0 1 1 406.5 493.5"/>
  <path id="brB" class="arc" stroke="#8A9499" stroke-width="5" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1" d="M 741.448 579.803 C 750 603 767 623 749.274 640.054 A 252 252 0 0 1 317 443"/>
  <path id="conA" class="arc" stroke="#FF3621" stroke-width="4" stroke-dasharray="1 7" opacity="0" d="M 765.251 399.001 L 837.349 342.251"/>
  <path id="conB" class="arc" stroke="#FF3621" stroke-width="4" stroke-dasharray="1 7" opacity="0" d="M 741.448 579.803 L 786.238 591"/>
  <path id="agA" class="arc" stroke="#8A9499" stroke-width="5" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1" d="M 568 257 C 585 257 585 217 611.759 216.828 A 252 252 0 0 1 786.238 591"/>
  <path id="agB" class="arc" stroke="#8A9499" stroke-width="5" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1" d="M 611.759 216.828 C 632 216.828 634 183.487 659.469 183.487 A 296 296 0 0 1 837.349 342.251"/>
  <path id="agC" class="arc" stroke="#8A9499" stroke-width="5" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1" d="M 659.469 183.487 C 683 183.487 693 159.410 717.046 159.410"/>
  <path id="agF" class="arc" stroke="#8A9499" stroke-width="4.5" stroke-dasharray="7 7" opacity="0" d="M 717.046 159.410 A 340 340 0 0 1 907.172 441.283"/>
  <circle id="n1" cx="568" cy="257" r="10" fill="#FF3621" opacity="0"/><circle id="n2" cx="765.251" cy="399.001" r="10" fill="#FF3621" opacity="0"/>
  <circle id="n3" cx="741.448" cy="579.803" r="10" fill="#FF3621" opacity="0"/>
  <g id="cen"><text x="570" y="436" class="cen" text-anchor="middle">Lakebase</text><text x="570" y="476" class="cen" text-anchor="middle">Development</text>
    <text x="570" y="516" class="cen" text-anchor="middle">Loop</text></g>
  <text id="lpB" x="499" y="778" class="lab" opacity="0">pr-345</text><text id="lpA" x="595" y="553" class="lab" opacity="0">pr-123</text>
  <text id="laA" x="498" y="203" class="lab" opacity="0">agent-1</text><text id="laB" x="541" y="146" class="lab" opacity="0">agent-2</text>
  <text id="laC" x="639" y="99" class="lab" opacity="0">agent-n</text>
  <g id="hAg" opacity="0"><text x="880" y="120" class="hl">A branch per agent</text><text x="880" y="150" class="sn">(ephemeral database for</text>
    <text x="880" y="174" class="sn">safe agentic development)</text></g>
  <g id="hPr" opacity="0"><text x="766" y="724" class="hl">A branch per PR</text><text x="766" y="754" class="sn">(ephemeral database for</text>
    <text x="766" y="778" class="sn">preview environment, QA)</text></g>
  <circle id="pend" cx="317" cy="443" r="9" fill="#8A9499" opacity="0"/><circle id="prodN" cx="361" cy="443" r="12" fill="#FF3621" opacity="0"/>
  <g id="mig" opacity="0"><rect x="-142" y="-40" width="284" height="80" rx="16" fill="#FFFFFF" stroke="#E0E3E5" stroke-width="1.5"/>
    <path d="M -118 -18 h 18 l 9 9 v 25 a2 2 0 0 1 -2 2 h -25 a2 2 0 0 1 -2 -2 v -30 a2 2 0 0 1 2 -2 z" fill="none" stroke="#1B3139" stroke-width="2"/>
    <text x="-74" y="-3" fill="#1B3139" font-size="21" font-weight="600" style="font-family:var(--mono)">0001_add_col.sql</text>
    <text x="-74" y="22" fill="#FF3621" font-size="18" font-weight="700">Migration</text></g>
  <text id="applyLbl" x="190" y="398" text-anchor="middle" class="lab" style="font-size:23px" opacity="0">migration applied to production</text>
</svg>`;
const STEPS = [   // [scene time from which the caption applies, caption]
  [0, 'Drag the slider to build the loop. <b>production</b> is the main branch of your project.'],
  [0.6, '<b>A branch per agent:</b> each coding agent works on its own copy of the database, created in seconds.'],
  [7.0, '<b>A branch per pull request:</b> an ephemeral database for the preview environment and QA.'],
  [10.4, 'Tested in isolation, the change ships as a <b>migration</b>.'],
  [20.6, '<b>Migration applied to production</b>, which you just did in the SQL editor. The loop starts again.'],
];
// the slider skips the moments where nothing moves: [slider, scene time]
const MAP = [[0, 0], [0.38, 2.6], [0.40, 6.6], [0.80, 12.0], [0.82, 20.3], [1, 22.4]];
function sceneTime(u) { for (let i = 1; i < MAP.length; i++) if (u <= MAP[i][0]) {
  const [u0, t0] = MAP[i - 1], [u1, t1] = MAP[i]; return t0 + (t1 - t0) * (u - u0) / (u1 - u0); } return MAP[MAP.length - 1][1]; }
function render({ model, el }) {
  const root = setup(el, 'dl');
  root.innerHTML = `<div class="stage">${SVG}</div><div class="cap"></div>
    <div class="ctl"><input type="range" min="0" max="1000" value="0" aria-label="Lakebase development loop"></div>
    <div class="ticks"><span style="left:0">production</span><span style="left:20%">agents</span><span style="left:60%">pull requests</span><span style="left:100%">back to production</span></div>`;
  const $ = (id) => root.querySelector('#' + id), cap = root.querySelector('.cap'), slider = root.querySelector('input');
  const cl = (x) => Math.max(0, Math.min(1, x)), eio = (x) => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
  const seg = (a, b) => (t) => eio(cl((t - a) / (b - a))), fade = (tin, d = 0.4) => (t) => cl((t - tin) / d);
  const back = (x) => { if (x <= 0) return 0; const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };
  const pop = (tin) => (t) => back(cl((t - tin) / 0.45));
  const SPEED = 360, len = (id) => $(id).getTotalLength(), dseg = (id, s) => seg(s, s + len(id) / SPEED);
  function fracAt(id, px, py) { const e = $(id), L = e.getTotalLength(); let best = 0, bd = 1e18;
    for (let s = 0; s <= L; s += 4) { const p = e.getPointAtLength(s), d = (p.x - px) ** 2 + (p.y - py) ** 2; if (d < bd) { bd = d; best = s; } } return best / L; }
  const agAP = dseg('agA', 0.6), agBP = dseg('agB', 0.6), agCP = dseg('agC', 0.6), agFf = fade(1.8, 0.7), n1p = pop(0.6);
  const brAP = dseg('brA', 7.2), brBP = dseg('brB', 7.9), brBdone = 7.9 + len('brB') / SPEED;
  const f1 = fracAt('loop', 741.448, 579.803), agEnd = 0.6 + len('agA') / SPEED;
  const loopPh1 = seg(0.5, agEnd), loopPh2 = seg(7.2, 11.5), loopP = (t) => f1 * loopPh1(t) + (1 - f1) * loopPh2(t);
  const n2p = pop(7.2), n3p = pop(7.9), conAf = fade(7.9), conBf = fade(8.9), arrF = fade(11.5, 0.5);
  const hAgF = fade(0.8, 0.5), hPrF = fade(6.8, 0.5), pendP = pop(brBdone + 0.15), migF = fade(brBdone + 0.3, 0.5);
  const mv = seg(20.4, 21.2), migFade = (t) => t < 21.6 ? 1 : Math.max(0, 1 - (t - 21.6) / 0.5);
  const prodP = pop(21.4), applyF = fade(21.5), promo = fade(21.3, 0.6);
  const setDraw = (id, p) => { const e = $(id); e.setAttribute('stroke-dashoffset', (1 - p).toFixed(4)); e.setAttribute('opacity', p > 0.003 ? 1 : 0); };
  const setRise = (id, f) => { const e = $(id); e.setAttribute('opacity', f.toFixed(3)); e.setAttribute('transform', `translate(0,${((1 - f) * 9).toFixed(2)})`); };
  const setNode = (id, pv) => { const s = Math.max(0, Math.min(1.15, pv)), e = $(id), cx = e.getAttribute('cx'), cy = e.getAttribute('cy');
    e.setAttribute('opacity', Math.min(1, s * 3).toFixed(3)); e.setAttribute('transform', `translate(${cx},${cy}) scale(${s.toFixed(3)}) translate(${-cx},${-cy})`); };
  function draw(t) {
    setRise('hAg', hAgF(t)); setRise('hPr', hPrF(t));
    setDraw('loop', loopP(t)); const pr = promo(t); $('loop').setAttribute('stroke-width', (6 + 8 * pr * (1 - pr)).toFixed(2));
    setDraw('agA', agAP(t)); setDraw('agB', agBP(t)); setDraw('agC', agCP(t)); $('agF').setAttribute('opacity', (agFf(t) * 0.9).toFixed(3));
    setDraw('brA', brAP(t)); setDraw('brB', brBP(t));
    $('conA').setAttribute('opacity', conAf(t).toFixed(3)); $('conB').setAttribute('opacity', conBf(t).toFixed(3)); $('arrows').setAttribute('opacity', arrF(t).toFixed(3));
    setNode('n1', n1p(t)); setNode('n2', n2p(t)); setNode('n3', n3p(t));
    setRise('laA', fade(1.0)(t)); setRise('laB', fade(1.4)(t)); setRise('laC', fade(1.8)(t)); setRise('lpA', fade(7.5)(t)); setRise('lpB', fade(8.5)(t));
    setNode('pend', pendP(t));
    const m = mv(t); $('mig').setAttribute('opacity', (migF(t) * migFade(t)).toFixed(3));
    $('mig').setAttribute('transform', `translate(${(247 + 44 * m).toFixed(1)},${(520 - 77 * m).toFixed(1)})`);   // kept left of the title
    setNode('prodN', prodP(t)); setRise('applyLbl', applyF(t));
    cap.innerHTML = STEPS.filter(s => t >= s[0]).pop()[1];
  }
  slider.addEventListener('input', () => draw(sceneTime(slider.value / 1000)));
  draw(0);
}
export default { render };
"""


class DevLoopWidget(LBWidget):
    _esm = BASE_JS + _JS
