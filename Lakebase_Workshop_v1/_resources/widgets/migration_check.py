"""Section 4 checkpoint: a Check migration button that compares production's schema with what both agents built."""
from __future__ import annotations

import traitlets

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `
.mc .go { font-size:15.5px; padding:10px 24px; }
.mc .res:empty { display:none; } .mc .res { margin-top:16px; }
.mc .sum { display:flex; align-items:center; gap:12px; margin-bottom:10px; font-size:16px; font-weight:500; }
.mc .list { display:flex; flex-direction:column; gap:8px; }
.mc .row { display:grid; grid-template-columns:30px 1fr; gap:12px; align-items:start; padding:12px 18px; border:1px solid var(--line);
  border-radius:8px; font-size:15px; }
.mc .row .i { display:flex; align-items:center; justify-content:center; width:26px; height:26px; border-radius:50%; margin-top:-1px; }
.mc .row.ok .i { background:rgba(0,169,114,.12); color:#00875B; } .mc .row.ok .i svg { width:16px; height:16px; }
.mc .row.todo { border-color:rgba(255,54,33,.35); } .mc .row.todo .i { border:2px solid var(--lava); width:22px; height:22px; margin:2px; }
.mc .row .h { font-size:14px; color:var(--txt2); margin-top:3px; }
.mc .end { margin-top:12px; padding:14px 18px; border-radius:8px; font-size:15.5px; font-weight:500; }
.mc .end.ok { background:rgba(0,169,114,.08); color:#00875B; } .mc .end.todo { background:var(--oat-l); color:var(--txt2); font-weight:400; }`;
function render({ model, el }) {
  const root = setup(el, 'mc'); const call = rpc(model);
  root.innerHTML = `<button class="btn go">Check migration</button><div class="res"></div>`;
  const btn = root.querySelector('.go'), res = root.querySelector('.res');
  btn.onclick = async () => {
    btn.disabled = true; btn.innerHTML = '<span class="spin"></span>Checking production';
    try {
      const r = await call('check'), done = r.checks.filter(c => c.ok).length, ok = done === r.checks.length;
      res.innerHTML = `<div class="sum">Production's schema <span class="pill ${ok ? 'ok' : 'warn'}">${done}/${r.checks.length}</span></div>
        <div class="list">${r.checks.map(c => `<div class="row ${c.ok ? 'ok' : 'todo'}"><span class="i">${c.ok ? ICONS.check : ''}</span>
          <div><div>${esc(c.label)}</div>${!c.ok && c.hint ? `<div class="h">${esc(c.hint)}</div>` : ''}</div></div>`).join('')}</div>
        ${ok ? `<div class="end ok">Both features are in production: continue with ${esc(model.get('next_step'))}</div>`
             : '<div class="end todo">Not yet: fix the open items in the SQL editor, then click <b>Check migration</b> again.</div>'}`;
    } catch (e) { res.innerHTML = `<div class="err-box">${esc(e.message)}</div>`; }
    btn.disabled = false; btn.textContent = 'Check migration';
  };
}
export default { render };
"""


class MigrationCheckWidget(LBWidget):
    _esm = BASE_JS + _JS
    next_step = traitlets.Unicode("5. Deploy the app (Section 5 is unlocked)").tag(sync=True)

    def __init__(self, roadmap=None, **kw):
        from branching import SOLUTION, migration_checks, run_migration
        from instructor import autopilot
        if autopilot() and not all(c[1] for c in migration_checks()):   # job runs: nobody clicks, apply the solution
            run_migration(SOLUTION)
        self._roadmap = roadmap   # refreshed when the check passes
        super().__init__(**kw)

    def on_check(self):
        from branching import migration_checks
        checks = [{"label": l, "ok": bool(ok), "hint": hint} for l, ok, hint in migration_checks()]
        if all(c["ok"] for c in checks) and self._roadmap is not None:
            try:
                self._roadmap.on_refresh()
            except Exception:
                pass  # the roadmap's Refresh button does the same
        return {"checks": checks}
