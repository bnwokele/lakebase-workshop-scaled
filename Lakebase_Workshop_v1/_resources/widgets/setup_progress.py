"""Setup progress: one bar for everything the workshop creates before the exercises, explained step by step.

Driven from Python (setup_flow.run_setup): the cell runs the steps and updates the traits, the bar follows live.
Click a step to read what it does; by default the panel follows the running step.
"""
from __future__ import annotations

import traitlets

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `
.sp .track-wrap { position:relative; padding:8px 30px 4px; }
.sp .track { position:absolute; left:58px; right:58px; top:34px; height:4px; background:var(--oat); border-radius:2px; }
.sp .fill { height:100%; background:var(--ok); border-radius:2px; transition:width .5s ease; }
.sp .nodes { position:relative; display:flex; justify-content:space-between; }
.sp .node { width:150px; margin:0 -47px; display:flex; flex-direction:column; align-items:center; gap:10px; cursor:pointer;
  background:none; border:none; font:inherit; color:inherit; padding:0; }
.sp .dot { width:56px; height:56px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-family:var(--mono);
  font-size:19px; background:var(--white); border:2px solid var(--line); color:var(--txt3); transition:all .2s; position:relative; z-index:1; }
.sp .node:hover .dot { border-color:var(--txt2); }
.sp .dot svg { width:24px; height:24px; }
.sp .node.ok .dot { background:var(--ok); border-color:var(--ok); color:#fff; }
.sp .node.run .dot { border-color:var(--lava); color:var(--lava); }
.sp .node.run .dot::after { content:''; position:absolute; inset:-8px; border-radius:50%; border:2.5px solid transparent;
  border-top-color:var(--lava); animation:lbw-spin .9s linear infinite; }
.sp .node.err .dot { background:var(--err); border-color:var(--err); color:#fff; }
.sp .node.sel .dot { box-shadow:0 0 0 5px var(--blue-l); }
.sp .nt { font-size:15px; text-align:center; line-height:1.3; }
.sp .node.todo .nt { color:var(--txt3); }
.sp .ns { font-size:13px; color:var(--txt3); font-family:var(--mono); min-height:17px; margin-top:-6px; }
.sp .panel { margin-top:18px; border:1px solid var(--line); border-radius:10px; padding:18px 20px; display:flex; flex-direction:column; gap:14px; }
.sp .ph { display:flex; align-items:center; gap:12px; } .sp .ph h4 { margin:0; font-size:18px; font-weight:500; flex:1; }
.sp .txt { font-size:15px; line-height:1.65; color:var(--txt); } .sp .txt.why { color:var(--txt2); }
.sp .txt code { font-family:var(--mono); font-size:14px; background:var(--oat-l); padding:1px 5px; border-radius:4px; }
.sp .kv { display:grid; grid-template-columns:120px 1fr; gap:6px 14px; font-family:var(--mono); font-size:14.5px; }
.sp .kv .k { color:var(--txt2); } .sp .kv .param { color:var(--blue); }
.sp .log { background:var(--oat-l); border-radius:8px; font-family:var(--mono); font-size:14px; line-height:1.7;
  padding:12px 16px; white-space:pre-wrap; max-height:220px; overflow:auto; }
.sp .log .e { color:var(--err); }
.sp .kpis { grid-template-columns:repeat(4,1fr); }
.sp a.btn { text-decoration:none; align-self:flex-start; }
@media(max-width:900px){ .sp .node{width:96px;margin:0 -20px;} .sp .nt{font-size:12.5px;} .sp .dot{width:44px;height:44px;} }`;
const fmt = (ms) => { const s = Math.max(0, Math.round(ms / 1000)); return s < 60 ? s + 's' : Math.floor(s / 60) + 'm ' + (s % 60) + 's'; };
function render({ model, el }) {
  const root = setup(el, 'sp');
  let open = null;   // the step whose details are shown (null: none)
  const dur = (s) => s.started ? fmt((s.ended || Date.now()) - s.started) : '';
  const draw = () => {
    const steps = model.get('steps') || [], cfg = model.get('config') || {}, state = model.get('state');
    const sum = model.get('summary') || {};
    const ok = steps.filter(s => s.status === 'ok').length, run = steps.some(s => s.status === 'run');
    const iErr = steps.findIndex(s => s.status === 'err');
    const sel = open != null ? open : iErr >= 0 ? iErr : null;   // an error opens its step by itself
    root.innerHTML = `<div class="card"><div class="track-wrap"><div class="track"><div class="fill" style="width:${
        100 * Math.min(1, (ok + (run ? 0.5 : 0)) / Math.max(1, steps.length - 1))}%"></div></div><div class="nodes"></div></div>
      <div data-el="panel"></div></div>`;
    const nodes = root.querySelector('.nodes');
    steps.forEach((st, i) => {
      const b = h('button', { className: `node ${st.status} ${i === sel ? 'sel' : ''}`, title: 'Show the details of this step' },
        `<span class="dot">${st.status === 'ok' ? ICONS.check : st.status === 'err' ? '!' : i + 1}</span>
         <span class="nt">${esc(st.title)}</span><span class="ns" data-i="${i}">${st.status === 'todo' ? '' : dur(st)}</span>`);
      b.onclick = () => { open = sel === i ? -1 : i; if (open === -1) open = (iErr >= 0 && i !== iErr) ? null : -1; draw(); };
      nodes.appendChild(b);
    });
    if (sel == null || sel < 0) return;
    const s = steps[sel]; if (!s) return;
    const status = { ok: '<span class="pill ok">done</span>', err: '<span class="pill err">failed</span>', run: '<span class="pill warn">running</span>',
                     todo: `<span class="pill">${esc(s.eta || 'to do')}</span>` }[s.status] || '';
    let extra = '';
    if (s.id === 'config') extra = `<div class="kv">${(cfg.items || []).map(c => `<span class="k">${esc(c.label.toLowerCase())}</span>
        <span class="${c.param ? 'param' : ''}" title="${esc(c.hint || '')}">${esc(c.value)}${c.param ? '  (parameter)' : ''}</span>`).join('')}</div>`;
    if (s.id === 'check' && state === 'done') extra = `<div class="kpis">${(sum.kpis || []).map(k =>
        `<div class="kpi pass"><div class="v">${esc(k.v)}</div><div class="l">${esc(k.l)}</div></div>`).join('')}</div>
      ${sum.url ? `<a class="btn" href="${esc(sum.url)}" target="_blank">Open in Lakebase &#8599;</a>` : ''}`;
    const lines = (s.id === 'config' ? [] : (s.log || []).map(l => esc(l)));
    if (s.error) lines.push(`<span class="e">${esc(s.error)}</span>`, '<span class="e">Fix it, then re-run the cell: finished steps are skipped.</span>');
    root.querySelector('[data-el=panel]').innerHTML = `<div class="panel">
      <div class="ph"><h4>${esc(s.title)}</h4>${status}<span class="mono faint" data-el="dur">${s.status === 'todo' ? '' : dur(s)}</span></div>
      <div class="txt">${s.what || ''}</div><div class="txt why">${s.why || ''}</div>${extra}
      ${lines.length ? `<div class="log">${lines.join('\n')}</div>` : ''}</div>`;
    const log = root.querySelector('.log'); if (log) log.scrollTop = log.scrollHeight;
  };
  const tick = setInterval(() => {  // live timers without redrawing
    (model.get('steps') || []).forEach((st, i) => { if (st.status === 'run') {
      const n = root.querySelector(`.ns[data-i="${i}"]`); if (n) n.textContent = dur(st);
      const sel = root.querySelector('.node.sel.run'), d = root.querySelector('[data-el="dur"]'); if (sel && d) d.textContent = dur(st); } });
  }, 500);
  ['steps', 'state', 'config', 'summary'].forEach(t => model.on('change:' + t, draw));
  draw();
  return () => clearInterval(tick);
}
export default { render };
"""


class SetupProgressWidget(LBWidget):
    _esm = BASE_JS + _JS
    steps = traitlets.List().tag(sync=True)
    config = traitlets.Dict().tag(sync=True)
    summary = traitlets.Dict().tag(sync=True)
    state = traitlets.Unicode("running").tag(sync=True)
    started = traitlets.Float(0).tag(sync=True)
    ended = traitlets.Float(0).tag(sync=True)
