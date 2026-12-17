"""Section 4: how coding agents get their own database. One repository, a Git worktree per feature, a coding agent in
each, and a hook that creates a matching Lakebase branch from the main database: code and data isolated together.
Drawn by the attendee with a slider (nothing plays on its own)."""
from __future__ import annotations

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `
.ab .stage { background:#FFFFFF; border:1px solid var(--line); border-radius:10px; padding:6px 10px; }
.ab svg.dg { display:block; width:100%; height:auto; max-height:560px; } .ab svg.dg text { font-family:var(--sans); }
.ab .tt { fill:#6B7A80; font-size:22px; font-weight:600; } .ab .rl { fill:#16242A; font-size:25px; font-weight:700; }
.ab .an { fill:#16242A; font-size:23px; font-weight:600; } .ab .wn { fill:#16242A; font-size:24px; font-weight:700; }
.ab .wb { fill:#6B7A80; font-size:20px; font-weight:500; font-family:var(--mono); } .ab .dn { fill:#FFFFFF; font-size:22px; font-weight:700; }
.ab .hkt { fill:#fff; font-size:19px; font-weight:700; } .ab .isl { fill:#6B7A80; font-size:23px; font-weight:600; }
.ab .ctl { display:flex; align-items:center; margin-top:14px; } .ab .ctl input[type=range] { flex:1; accent-color:#FF3621; height:28px; cursor:pointer; }
.ab .cap { min-height:26px; margin-top:10px; font-size:15.5px; } .ab .cap b { color:#FF3621; }
.ab .ticks { position:relative; height:18px; font-family:var(--mono); font-size:12.5px; color:var(--txt3); margin-top:2px; }
.ab .ticks span { position:absolute; transform:translateX(-50%); white-space:nowrap; } .ab .ticks span:first-child { transform:none; }
.ab .ticks span:last-child { transform:translateX(-100%); }`;
const HOOK = '#FF3621';
function cyl(cx, topY, rx, h, label) {
  const ry = (rx * 0.28).toFixed(1);
  return `<path d="M ${cx - rx} ${topY} V ${topY + h} A ${rx} ${ry} 0 0 0 ${cx + rx} ${topY + h} V ${topY} Z" fill="#FF7A66"/>
    <ellipse cx="${cx}" cy="${topY + h * 0.5}" rx="${rx}" ry="${ry}" fill="#FF3621"/><ellipse cx="${cx}" cy="${topY}" rx="${rx}" ry="${ry}" fill="#FF3621"/>
    ${label ? `<text class="dn" x="${cx}" y="${topY + h * 0.72}" text-anchor="middle">${label}</text>` : ''}`;
}
const COL = [-280, 150, 580], NM = ['feature-1', 'feature-2', 'hotfix-1'], BR = ['feat/login', 'feat/checkout', 'hotfix/api'];
function svg() {
  let cols = '';
  for (let i = 0; i < 3; i++) { const cx = COL[i];
    const ISO = `M ${cx} -352 H ${cx + 152} Q ${cx + 180} -352 ${cx + 180} -324 V 300 Q ${cx + 180} 328 ${cx + 152} 328 H ${cx - 152} Q ${cx - 180} 328 ${cx - 180} 300 V -324 Q ${cx - 180} -352 ${cx - 152} -352 H ${cx} Z`;
    cols += `<g>
      <mask id="abMask${i}" maskUnits="userSpaceOnUse" x="-830" y="-400" width="1660" height="800"><path id="isoRev${i}" d="${ISO}" fill="none" stroke="#fff" stroke-width="10" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/></mask>
      <path id="iso${i}" d="${ISO}" fill="none" stroke="#9AA7AD" stroke-width="2" stroke-dasharray="6 8" stroke-linecap="round" opacity="0" mask="url(#abMask${i})"/>
      <g id="isl${i}" opacity="0"><use href="#abShield" x="${cx - 142}" y="-385" width="27" height="27"/><text class="isl" x="${cx + 20}" y="-364" text-anchor="middle">Isolated environment</text></g>
      <path id="stem${i}" d="M ${cx} -266 V -218" fill="none" stroke="#9AA7AD" stroke-width="3" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>
      <path id="drop${i}" d="M ${cx - 16} -218 Q ${cx} -218 ${cx} -202 V -178" fill="none" stroke="#CBD4D8" stroke-width="4" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>
      <path id="hook${i}" d="M ${cx} -46 V 152" fill="none" stroke="${HOOK}" stroke-width="3.4" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1" opacity="0"/>
      <path id="arr${i}" d="M ${cx - 8} 148 L ${cx + 8} 148 L ${cx} 162 Z" fill="${HOOK}" opacity="0"/>
      <g id="agent${i}" opacity="0"><rect x="${cx - 118}" y="-330" width="236" height="64" rx="16" fill="#F5F7F9" stroke="#CBD4D8" stroke-width="1.5"/>
        <use href="#abBot" x="${cx - 104}" y="-322" width="46" height="46"/><text class="an" x="${cx + 26}" y="-291" text-anchor="middle">Coding agent</text></g>
      <g id="wt${i}" opacity="0"><rect x="${cx - 118}" y="-178" width="236" height="130" rx="20" fill="#F5F7F9" stroke="#CBD4D8" stroke-width="1.5"/>
        <use href="#abFold" x="${cx - 24}" y="-168" width="48" height="48"/><text class="wn" x="${cx}" y="-92" text-anchor="middle">${NM[i]}</text>
        <use href="#abGbr" x="${cx - 70}" y="-80" width="20" height="20"/><text class="wb" x="${cx - 46}" y="-64" text-anchor="start">${BR[i]}</text></g>
      <g id="hk${i}" opacity="0"><rect x="${cx - 46}" y="36" width="92" height="32" rx="16" fill="${HOOK}"/>
        <path d="M ${cx - 26} 44 L ${cx - 33} 55 L ${cx - 28.5} 55 L ${cx - 31} 62 L ${cx - 22} 50 L ${cx - 26.5} 50 Z" fill="#fff"/><text class="hkt" x="${cx + 8}" y="57" text-anchor="middle">hook</text></g>
      <g id="db${i}" opacity="0">${cyl(cx, 176, 62, 116, NM[i])}</g></g>`;
  }
  return `<svg class="dg" viewBox="-830 -400 1660 800"><defs>
    <symbol id="abBot" viewBox="0 0 48 48"><line x1="24" y1="5" x2="24" y2="11" stroke="#FF3621" stroke-width="2.6" stroke-linecap="round"/><circle cx="24" cy="4" r="2.7" fill="#FF3621"/><rect x="5" y="19" width="4.5" height="11" rx="2.25" fill="#9AA7AD"/><rect x="38.5" y="19" width="4.5" height="11" rx="2.25" fill="#9AA7AD"/><rect x="9" y="11" width="30" height="27" rx="9" fill="#16242A"/><circle cx="18" cy="24" r="3.4" fill="#F5F7F9"/><circle cx="30" cy="24" r="3.4" fill="#F5F7F9"/><rect x="18" y="31" width="12" height="3" rx="1.5" fill="#F5F7F9" opacity="0.55"/></symbol>
    <symbol id="abGicon" viewBox="0 0 24 24"><g fill="none" stroke="#16242A" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="6" r="2.6"/><circle cx="6" cy="18" r="2.6"/><circle cx="18" cy="8" r="2.6"/><path d="M6 8.6 v6.8"/><path d="M18 10.6 c0 4-4 3.4-8 5.2"/></g></symbol>
    <symbol id="abFold" viewBox="0 0 24 24"><path d="M3 7 a2 2 0 0 1 2 -2 h4 l2.2 2.2 h9.8 a2 2 0 0 1 2 2 v7.8 a2 2 0 0 1 -2 2 H5 a2 2 0 0 1 -2 -2 Z" fill="none" stroke="#16242A" stroke-width="1.9" stroke-linejoin="round"/></symbol>
    <symbol id="abGbr" viewBox="0 0 24 24"><g fill="none" stroke="#6B7A80" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="6" r="2.4"/><circle cx="6" cy="18" r="2.4"/><circle cx="18" cy="8" r="2.4"/><path d="M6 8.4v7.2"/><path d="M18 10.4c0 4-4 3.4-8 5.2"/></g></symbol>
    <symbol id="abLogo" viewBox="148 46 262 262"><path d="M148 116.336C148 77.4903 179.49 46 218.336 46H339.664C378.51 46 410 77.4903 410 116.336V237.664C410 276.51 378.51 308 339.664 308H218.336C179.49 308 148 276.51 148 237.664V116.336Z" fill="#fff"/><path d="M279.001 194.562C268.989 191.049 257.501 189.041 245.251 189.041C233.002 189.041 221.526 191.049 211.501 194.562V158.679H346.501V194.562C336.476 197.933 325.001 199.859 312.751 199.859C300.884 199.859 289.733 198.051 279.945 194.873L279.001 194.562Z" fill="#FABFBA"/><path d="M245.41 202.237C257.221 202.237 268.321 203.953 278.063 206.969L279.94 207.561C289.682 210.576 300.782 212.291 312.593 212.291C324.785 212.291 336.206 210.463 346.184 207.265H346.501V244.5H211.501V207.265H211.819C221.797 204.066 233.217 202.237 245.41 202.237Z" fill="#FF5F46"/><rect x="211.501" y="109.5" width="135" height="37.2355" fill="#FABFBA"/></symbol>
    <symbol id="abShield" viewBox="0 0 24 24"><path d="M12 2.2 L19 5.2 V10.5 C19 15 16.1 18.2 12 19.8 C7.9 18.2 5 15 5 10.5 V5.2 Z" fill="none" stroke="#00A972" stroke-width="2" stroke-linejoin="round"/><path d="M8.7 11.4 l2.4 2.4 l4.3 -5" fill="none" stroke="#00A972" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></symbol></defs>
    <path id="trunk" d="M -590 -218 H 580" fill="none" stroke="#CBD4D8" stroke-width="4" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>
    <path id="bus" d="M -620 170 H 580" fill="none" stroke="#CBD4D8" stroke-width="4" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>
    <text id="wtt" class="tt" x="-525" y="-228" text-anchor="middle" opacity="0">Worktrees</text>
    <text id="brt" class="tt" x="-525" y="150" text-anchor="middle" opacity="0">Branches</text>
    <g id="repo" opacity="0"><rect x="-778" y="-266" width="188" height="112" rx="22" fill="#F5F7F9" stroke="#CBD4D8" stroke-width="1.5"/>
      <use href="#abGicon" x="-706" y="-250" width="44" height="44"/><text class="rl" x="-684" y="-178" text-anchor="middle">Repository</text></g>
    <g id="main" opacity="0">${cyl(-684, 144, 68, 140, '')}<use href="#abLogo" x="-716" y="164" width="64" height="64"/>
      <text class="dn" x="-684" y="262" text-anchor="middle">Lakebase</text></g>${cols}</svg>`;
}
const STEPS = [   // [scene time from which the caption applies, caption]
  [0, 'Drag the slider. It starts with your app\'s <b>Git repository</b>.'],
  [0.5, 'Each feature gets its own <b>Git worktree</b>: a separate copy of the files, on its own Git branch.'],
  [3.2, 'A <b>coding agent</b> works in each worktree, in parallel, without touching the others\' files.'],
  [9.5, 'The app\'s database is <b>Lakebase</b>: production, on its main branch.'],
  [11.4, 'When a worktree is created, a <b>hook</b> creates a matching Lakebase branch from production.'],
  [17.1, 'Each agent now has <b>its own database branch</b>: all the data, copy-on-write, ready in seconds.'],
  [21.8, 'Code and data are <b>isolated together</b>: each agent builds and tests its migration without touching production.'],
];
const MAP = [[0, 0], [0.24, 4.8], [0.26, 9.3], [0.48, 12.6], [0.50, 17.0], [0.66, 20.4], [0.68, 21.7], [0.88, 24.4], [0.90, 26.4], [1, 28.2]];
function sceneTime(u) { for (let i = 1; i < MAP.length; i++) if (u <= MAP[i][0]) {
  const [u0, t0] = MAP[i - 1], [u1, t1] = MAP[i]; return t0 + (t1 - t0) * (u - u0) / (u1 - u0); } return MAP[MAP.length - 1][1]; }
function render({ model, el }) {
  const root = setup(el, 'ab');
  root.innerHTML = `<div class="stage">${svg()}</div><div class="cap"></div>
    <div class="ctl"><input type="range" min="0" max="1000" value="0" aria-label="Coding agents with Lakebase branches"></div>
    <div class="ticks"><span style="left:0">repository</span><span style="left:13%">worktrees</span><span style="left:37%">Lakebase</span>
      <span style="left:58%">branches</span><span style="left:100%">isolated</span></div>`;
  const $ = (id) => root.querySelector('#' + id), cap = root.querySelector('.cap'), slider = root.querySelector('input');
  const cl = (x) => Math.max(0, Math.min(1, x)), eio = (x) => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
  const seg = (a, d = 0.8) => (t) => eio(cl((t - a) / d)), fade = (a) => (t) => cl((t - a) / 0.3);
  const back = (x) => { if (x <= 0) return 0; const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };
  const pop = (a) => (t) => back(cl((t - a) / 0.45));
  const draw1 = (id, p) => $(id).setAttribute('stroke-dashoffset', (1 - p).toFixed(4));
  const rise = (id, f, dy = 8) => { const e = $(id); e.setAttribute('opacity', f.toFixed(3)); e.setAttribute('transform', `translate(0,${((1 - f) * dy).toFixed(2)})`); };
  const repoV = fade(0.4), trunkP = seg(0.5), wttV = fade(0.6), mainV = fade(9.5), busP = seg(9.7), brtV = fade(9.8), pulse = fade(19.9);
  const dropP = [1.0, 1.5, 2.0].map(x => seg(x)), wtV = [1.2, 1.7, 2.2].map(fade), agentV = [3.2, 3.7, 4.2].map(fade), stemP = [3.3, 3.8, 4.3].map(x => seg(x));
  const hkPop = [11.4, 11.7, 12.0].map(pop), hkLine = [11.4, 11.7, 12.0].map(x => seg(x)), arrV = [17.1, 17.6, 18.1].map(fade);
  const dbV = [17.2, 17.7, 18.2].map(fade), dbPop = [17.2, 17.7, 18.2].map(pop), isoP = [21.8, 22.3, 22.8].map(x => seg(x, 1.5)), islV = [26.5, 27.0, 27.5].map(fade);
  function draw(t) {
    draw1('trunk', trunkP(t)); draw1('bus', busP(t)); rise('repo', repoV(t)); rise('wtt', wttV(t), 0); rise('brt', brtV(t), 0);
    const mp = pulse(t); $('main').setAttribute('opacity', mainV(t).toFixed(3));
    $('main').setAttribute('transform', `translate(-684,214) scale(${(1 + 0.2 * mp * (1 - mp)).toFixed(4)}) translate(684,-214)`);
    for (let i = 0; i < 3; i++) {
      draw1('drop' + i, dropP[i](t)); draw1('stem' + i, stemP[i](t)); rise('wt' + i, wtV[i](t), 10); rise('agent' + i, agentV[i](t), 10);
      const hp = Math.max(0, Math.min(1.2, hkPop[i](t))), hk = $('hk' + i);
      hk.setAttribute('opacity', Math.min(1, hp).toFixed(3));
      hk.setAttribute('transform', `translate(${COL[i]},52) scale(${(0.5 + 0.5 * Math.min(1, hp)).toFixed(4)}) translate(${-COL[i]},-52)`);
      $('hook' + i).setAttribute('opacity', Math.min(1, hp).toFixed(3)); draw1('hook' + i, hkLine[i](t));
      $('arr' + i).setAttribute('opacity', arrV[i](t).toFixed(3));
      const dp = Math.max(0, Math.min(1.2, dbPop[i](t))), db = $('db' + i);
      db.setAttribute('opacity', dbV[i](t).toFixed(3));
      db.setAttribute('transform', `translate(${COL[i]},230) scale(${(0.8 + 0.2 * Math.min(1, dp)).toFixed(4)}) translate(${-COL[i]},-230)`);
      const ip = isoP[i](t); $('isoRev' + i).setAttribute('stroke-dashoffset', (1 - ip).toFixed(4)); $('iso' + i).setAttribute('opacity', ip > 0.002 ? 1 : 0);
      rise('isl' + i, islV[i](t), 0);
    }
    cap.innerHTML = STEPS.filter(s => t >= s[0]).pop()[1];
  }
  slider.addEventListener('input', () => draw(sceneTime(slider.value / 1000)));
  draw(0);
}
export default { render };
"""


class AgentBranchesWidget(LBWidget):
    _esm = BASE_JS + _JS
