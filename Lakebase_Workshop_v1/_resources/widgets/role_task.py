"""Section 3 task: write the SQL that creates shop_app, run it, and see which needed rights are granted and which must go."""
from __future__ import annotations

import traitlets

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `
.rt .cols { display:grid; grid-template-columns:1fr; }
.rt .left { min-width:0; } .rt .right { padding:18px 0 0; min-width:0; overflow-x:auto; }
.rt .log:empty { display:none; }
.rt .log { padding:12px 0 0; font-family:var(--mono); font-size:13.5px; display:flex; flex-direction:column; gap:6px; }
.rt .log .l { display:grid; grid-template-columns:110px 1fr; gap:10px; padding:8px 12px; border:1px solid var(--line); border-radius:6px; }
.rt .log .s { font-weight:500; } .rt .log .q { min-width:0; white-space:pre-wrap; word-break:break-word; }
.rt .log .ok .s { color:var(--ok); } .rt .log .error { border-color:rgba(229,35,31,.35); } .rt .log .error .s { color:var(--err); }
.rt .log .rolled, .rt .log .notrun { color:var(--txt3); background:var(--oat-l); }
.rt .log .m { color:var(--err); padding:0 12px 4px 132px; white-space:pre-wrap; }
.rt .goal { font-size:16px; font-weight:500; margin-bottom:4px; }
.rt .sum { display:flex; flex-wrap:wrap; align-items:center; gap:10px 22px; margin:6px 0 14px; }
.rt .score { display:flex; gap:14px; white-space:nowrap; font-family:var(--mono); font-size:13.5px; color:var(--txt2); }
.rt .score b { font-size:18px; font-weight:500; color:var(--txt); }
.rt .score .bad b { color:var(--err); } .rt .score .okc b { color:var(--ok); }
.rt .basics { display:flex; flex-wrap:wrap; gap:8px 16px; }
.rt .basics div { font-size:14px; display:flex; gap:7px; align-items:center; white-space:nowrap; }
.rt .basics .c { min-width:30px; height:24px; }
.rt table.g { font-size:14px; } .rt table.g td, .rt table.g th { text-align:center; padding-left:4px; padding-right:4px; }
.rt table.g td { padding-top:8px; padding-bottom:8px; }
.rt table.g td:first-child, .rt table.g th:first-child { text-align:left; padding-left:14px; }
.rt table.g th { font-size:12.5px; white-space:normal; line-height:1.3; } .rt table.g th small { display:block; font-size:10.5px; color:var(--txt3); margin-top:2px; }
.rt .c { display:inline-flex; min-width:52px; height:28px; padding:0 7px; border-radius:5px; align-items:center; justify-content:center;
  font-family:var(--mono); font-size:13px; border:1.5px solid transparent; }
.rt .c.granted { background:rgba(0,169,114,.12); color:#00875B; }
.rt .c.needed { border:1.5px dashed var(--txt2); color:var(--txt2); background:var(--white); }
.rt .c.remove { background:var(--err); color:var(--white); }
.rt .c.none { color:var(--line); }
.rt .legend { font-size:13.5px; margin-top:12px; display:flex; gap:16px; flex-wrap:wrap; align-items:center; color:var(--txt2); }
.rt .legend .c { min-width:0; }
.rt .done { margin-top:12px; padding:12px 14px; border-radius:8px; background:rgba(0,169,114,.08); color:#00875B; font-weight:500; display:none; }
`;
function render({ model, el }) {
  const root = setup(el, 'rt'); const call = rpc(model);
  root.innerHTML = `<div class="card">${top('', `<button class="btn ghost reset">Reset role</button><button class="btn run">${ICONS.play}Run</button>`)}
    <div class="cols">
      <div class="left"><div class="ed"></div><div class="log"></div></div>
      <div class="right"><div class="goal">Goal: <span class="mono">${esc(model.get('role'))}</span> has every dashed right, and nothing else</div>
        <div class="sum"><div class="score"></div><div class="basics"></div></div><table class="t plain g"></table>
        <div class="legend"><span><span class="c granted">✓</span> granted</span>
          <span><span class="c needed">needed</span> grant it</span>
          <span><span class="c remove">remove</span> revoke it</span></div>
        <div class="done"></div></div>
    </div></div>`;
  const ed = sqlEditor(root.querySelector('.ed'), { boxed: true }); ed.value = model.get('starter');
  const log = root.querySelector('.log'), grid = root.querySelector('.g'), basics = root.querySelector('.basics'), score = root.querySelector('.score');
  const run = root.querySelector('.run'), reset = root.querySelector('.reset'), done = root.querySelector('.done');
  const PRIVS = [['SELECT', 'read'], ['INSERT', 'add rows'], ['UPDATE', 'change rows'], ['DELETE', 'delete rows'], ['TRUNCATE', 'empty table']];
  const cell = (st) => ({ granted: '<span class="c granted">✓</span>', needed: '<span class="c needed">needed</span>',
                          remove: '<span class="c remove">remove</span>', none: '<span class="c none">–</span>' }[st]);
  function draw(r) {
    const role = esc(r.role);
    const base = [[r.exists, `role <b class="mono">${role}</b> exists`],
                  [r.exists && !r.can_login, 'it can\'t log in <span class="mono faint">NOLOGIN</span>'],
                  [r.exists && r.schema_usage, 'it can enter schema shop <span class="mono faint">USAGE</span>']];
    if (r.exists && r.can_login) base[1][1] = 'it can log in: make it a group role <span class="mono faint">NOLOGIN</span>';
    basics.innerHTML = base.map(([ok, txt]) => `<div>${cell(ok ? 'granted' : 'needed')}<span>${txt}</span></div>`).join('');
    let needed = base.length, met = base.filter(b => b[0]).length, extra = 0;
    grid.innerHTML = '<thead><tr><th>table</th>' + PRIVS.map(([p, w]) => `<th>${w}<small>${p}</small></th>`).join('') + '</tr></thead><tbody>' +
      r.tables.map(t => '<tr><td class="mono">' + esc(t.table) + '</td>' + PRIVS.map(([p]) => {
        const c = t.privs[p];
        if (c.want) { needed++; if (c.have) met++; }
        if (c.have && !c.want) extra++;
        return '<td>' + cell(c.want ? (c.have ? 'granted' : 'needed') : (c.have ? 'remove' : 'none')) + '</td>';
      }).join('') + '</tr>').join('') + '</tbody>';
    score.innerHTML = `<span class="${met === needed ? 'okc' : ''}"><b>${met}/${needed}</b> needed rights granted</span>` +
      `<span class="${extra ? 'bad' : ''}"><b>${extra}</b> to remove</span>`;
    const ready = met === needed && !extra;   // every needed right granted, and nothing more: validate automatically
    if (!ready) validated = false;
    done.style.display = ready && validated ? 'block' : 'none';
    if (ready && !validated && !tried) validate();
  }
  let validated = false, tried = false;   // tried: one automatic validation per run, never a loop
  async function validate() {
    tried = true;
    try {
      const r = await call('validate');   // checks again on the server and refreshes the roadmap
      validated = r.passed;
      done.textContent = `✓ Step validated: continue with ${model.get('next_step')}`;
      draw(r.rights);
    } catch (e) { log.innerHTML = `<div class="err-box">${esc(e.message)}</div>`; }
  }
  function showLog(rows) {
    const cls = { 'ok': 'ok', 'error': 'error', 'rolled back': 'rolled', 'not run': 'notrun' };
    log.innerHTML = rows.length ? rows.map(x => `<div class="l ${cls[x.status]}"><span class="s">${esc(x.status)}</span>
      <span class="q">${esc(x.sql.split('\n')[0].slice(0, 110))}</span></div>` + (x.status === 'error' ? `<div class="m">${esc(x.message)}</div>` : '')).join('')
      : '<div class="faint">Nothing to run: write some SQL first.</div>';
    if (rows.some(x => x.status === 'error')) log.insertAdjacentHTML('beforeend', '<div class="faint" style="margin-top:6px">The transaction was rolled back: nothing from this run was applied.</div>');
  }
  async function go(cmd, data) {
    run.disabled = reset.disabled = true;
    try { const r = await call(cmd, data); if (r.log) showLog(r.log); tried = false; draw(r.rights); }
    catch (e) { log.innerHTML = `<div class="err-box">${esc(e.message)}</div>`; }
    run.disabled = reset.disabled = false;
  }
  run.onclick = () => go('run', { sql: ed.value });
  let armed = null;  // two clicks: confirm() can be blocked inside notebook output frames
  reset.onclick = () => {
    if (!armed) { reset.textContent = 'Click again to drop the role'; armed = setTimeout(() => { armed = null; reset.textContent = 'Reset role'; }, 4000); return; }
    clearTimeout(armed); armed = null; reset.textContent = 'Reset role';
    go('reset', {}).then(() => { log.innerHTML = '<div class="faint">Role dropped with every right it held: start again.</div>'; });
  };
  ed.el.addEventListener('keydown', (e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); run.click(); } });
  go('rights', {});
}
export default { render };
"""


class RoleTaskWidget(LBWidget):
    _esm = BASE_JS + _JS
    role = traitlets.Unicode().tag(sync=True)
    starter = traitlets.Unicode().tag(sync=True)
    next_step = traitlets.Unicode("4. Branch databases for coding agents").tag(sync=True)

    def __init__(self, roadmap=None, **kw):
        from app_role import STARTER
        from setup import APP_ROLE
        self._roadmap = roadmap   # refreshed when the step is validated
        super().__init__(role=APP_ROLE, starter=STARTER, **kw)

    def on_rights(self):
        from app_role import rights
        return {"rights": rights()}

    def on_run(self, sql):
        from app_role import rights, run_script
        return {"log": run_script(sql), "rights": rights()}

    def on_validate(self):
        from app_role import rights, role_checks
        passed = all(c[1] for c in role_checks())
        if passed and self._roadmap is not None:
            try:
                self._roadmap.on_refresh()
            except Exception:
                pass  # the roadmap's Refresh button does the same
        return {"passed": passed, "rights": rights()}

    def on_reset(self):
        from app_role import reset_role, rights
        reset_role()
        return {"rights": rights()}
