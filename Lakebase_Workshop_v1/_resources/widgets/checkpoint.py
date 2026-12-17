"""Checkpoint: the checks of a section as a list, with a hint on each open item and a Check again button."""
from __future__ import annotations

import re

import traitlets

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `
.cp .ttl { font-size:17px; font-weight:500; } .cp .ttl .n { font-family:var(--mono); color:var(--blue); margin-right:8px; }
.cp .list { display:flex; flex-direction:column; gap:8px; }
.cp .row { display:grid; grid-template-columns:30px 1fr; gap:12px; align-items:start; padding:12px 18px; border:1px solid var(--line);
  border-radius:8px; font-size:15px; }
.cp .row .i { display:flex; align-items:center; justify-content:center; width:26px; height:26px; border-radius:50%; margin-top:-1px; }
.cp .row.ok .i { background:rgba(0,169,114,.12); color:#00875B; } .cp .row.ok .i svg { width:16px; height:16px; }
.cp .row.todo { border-color:rgba(255,54,33,.35); } .cp .row.todo .i { border:2px solid var(--lava); width:22px; height:22px; margin:2px; }
.cp .row .h { font-size:14px; color:var(--txt2); margin-top:3px; }
.cp .row .h code { font-family:var(--mono); font-size:13.5px; background:var(--oat-l); padding:1px 5px; border-radius:4px; }
.cp .end { margin-top:12px; padding:14px 18px; border-radius:8px; font-size:15.5px; font-weight:500; }
.cp .end.ok { background:rgba(0,169,114,.08); color:#00875B; } .cp .end.todo { background:var(--oat-l); color:var(--txt2); font-weight:400; }`;
function render({ model, el }) {
  const root = setup(el, 'cp'); const call = rpc(model);
  const draw = () => {
    const checks = model.get('checks') || [], done = checks.filter(c => c.ok).length, ok = done === checks.length;
    const t = model.get('title_parts') || {};
    root.innerHTML = `<div class="card">${top(`<div class="ttl"><span class="n">checkpoint ${esc(t.num || '')}</span>${esc(t.name || '')}</div>`,
        `<span class="pill ${ok ? 'ok' : 'warn'}">${done}/${checks.length}</span>${model.get('can_recheck') ?
          '<button class="btn ghost again">Check again</button>' : ''}`)}
      <div class="list">${checks.map(c => `<div class="row ${c.ok ? 'ok' : 'todo'}"><span class="i">${c.ok ? ICONS.check : ''}</span>
        <div><div>${esc(c.label)}</div>${!c.ok && c.hint ? `<div class="h">${esc(c.hint)}</div>` : ''}</div></div>`).join('')}</div>
      ${ok ? `<div class="end ok">Checkpoint passed${model.get('next_step') ? `: continue with ${esc(model.get('next_step'))}` : ''}</div>`
           : `<div class="end todo">Not yet: fix the open items above, then ${model.get('can_recheck') ? 'click <b>Check again</b>' : 're-run this cell'}.</div>`}</div>`;
    const b = root.querySelector('.again');
    if (b) b.onclick = async () => { b.disabled = true; b.innerHTML = '<span class="spin"></span>Checking';
      let err = '';
      try { await call('recheck'); } catch (e) { err = e.message; }
      draw();
      if (err) root.querySelector('.end').insertAdjacentHTML('afterend',
        `<div class="end todo">Couldn't check from the button (${esc(err.slice(0, 160))}). Re-run this cell instead.</div>`); };
  };
  model.on('change:checks', draw); draw();
}
export default { render };
"""


class CheckpointWidget(LBWidget):
    _esm = BASE_JS + _JS
    title_parts = traitlets.Dict().tag(sync=True)
    checks = traitlets.List().tag(sync=True)
    next_step = traitlets.Unicode("").tag(sync=True)
    can_recheck = traitlets.Bool(False).tag(sync=True)

    def __init__(self, title: str, checks: list, get_checks=None, next_step: str = "", **kw):
        m = re.match(r"Section (\d+):\s*(.*)", title)
        parts = {"num": m.group(1), "name": m.group(2)} if m else {"num": "", "name": title}
        self._get = get_checks
        super().__init__(title_parts=parts, checks=self._rows(checks), next_step=next_step or "",
                         can_recheck=get_checks is not None, **kw)

    @staticmethod
    def _rows(checks):
        return [{"label": c[0], "ok": bool(c[1]), "hint": (c[2] if len(c) > 2 else "") or ""} for c in checks]

    def on_recheck(self):
        self.checks = self._rows(self._get())
        return {"passed": all(c["ok"] for c in self.checks)}
