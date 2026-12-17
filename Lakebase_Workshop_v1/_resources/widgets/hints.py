"""Hints that unlock one at a time."""
from __future__ import annotations

import traitlets

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `.hn .list { display:flex; flex-direction:column; gap:8px; }
.hn .hint { display:grid; grid-template-columns:64px 1fr; gap:14px; align-items:start; border:1px solid var(--line);
  border-radius:8px; padding:14px 18px; line-height:1.6; }
.hn .hint b.k { font-family:var(--mono); font-weight:400; color:var(--blue); }
.hn .hint code, .hn .hint pre { font-family:var(--mono); font-size:14px; }
.hn .hint pre { background:var(--oat-l); border:1px solid var(--line); padding:10px 12px; border-radius:6px; white-space:pre-wrap; margin:8px 0 0; }
.hn .empty { border:1px dashed var(--line); border-radius:8px; min-height:52px; }`;
function render({ model, el }) {
  const root = setup(el, 'hn'); const hints = model.get('hints');
  root.innerHTML = `<div class="card">${top('<button class="btn ghost">Show hint 1</button>', '')}<div class="list"></div></div>`;
  const btn = root.querySelector('.btn'), list = root.querySelector('.list');
  const empties = () => { list.querySelectorAll('.empty').forEach(e => e.remove());
    for (let i = shown; i < hints.length; i++) list.appendChild(h('div', { className: 'empty' })); };
  let shown = 0; empties();
  btn.onclick = () => {
    if (shown >= hints.length) return;
    list.querySelectorAll('.empty').forEach(e => e.remove());
    list.appendChild(h('div', { className: 'hint' }, `<b class="k">hint ${shown + 1}</b><div>${hints[shown]}</div>`)); shown++;
    empties();
    btn.textContent = shown < hints.length ? `Show hint ${shown + 1}` : 'No more hints'; btn.disabled = shown >= hints.length;
  };
}
export default { render };
"""


class HintsWidget(LBWidget):
    _esm = BASE_JS + _JS
    hints = traitlets.List().tag(sync=True)

    def __init__(self, hints, **kw):
        super().__init__(hints=hints, **kw)
