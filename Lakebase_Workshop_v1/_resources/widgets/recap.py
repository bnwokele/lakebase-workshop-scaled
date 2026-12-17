"""Recap: each Lakebase feature and what you built with it."""
from __future__ import annotations

import traitlets

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `.rc .list { display:flex; flex-direction:column; gap:8px; }
.rc .row { display:grid; grid-template-columns:240px 1fr 90px; gap:16px; align-items:center; min-height:58px;
  padding:10px 18px; border:1px solid var(--line); border-radius:8px; }
.rc .row.todo { background:var(--oat-l); color:var(--txt3); } .rc .row.todo .b { color:var(--txt3); }
.rc .f { font-weight:500; font-size:16px; } .rc .b { color:var(--txt2); font-size:14.5px; } .rc .s { text-align:right; }`;
function render({ model, el }) {
  const root = setup(el, 'rc');
  const items = model.get('items');
  root.innerHTML = `<div class="card">${top('', `<span class="pill">${items.filter(i => i.done).length}/${items.filter(i => !i.soon).length} done</span>`)}
    <div class="body"><div class="list">${items.map(i => `<div class="row ${i.done ? 'done' : 'todo'}"><div class="f">${esc(i.feature)}</div><div class="b">${esc(i.built)}</div>
    <div class="s">${i.soon ? '<span class="pill">soon</span>' : i.done ? '<span class="pill ok">done</span>' : '<span class="pill">to do</span>'}</div></div>`).join('')}</div></div></div>`;
}
export default { render };
"""

ITEMS = [
    ("Serverless Postgres", "A project with a production branch and an autoscaling endpoint, created in seconds"),
    ("Transactions and constraints", "place_order takes the stock and records the order together; the database refuses to oversell"),
    ("Roles and grants", "shop_app takes orders, moves stock and refunds, but cannot change prices or delete anything"),
    ("Branching", "Two coding agents added restocking and returns on isolated copy-on-write branches; you merged both"),
    ("Databricks App", "The shop team's app, running as the least-privilege role, on the same ops.py you tested"),
    ("Lakehouse Sync", "Every insert, update and delete in `shop` streams to Unity Catalog, with no pipeline to run"),
    ("Analytics off the app's database", "The same sales query on Postgres and on the synced Delta tables, timed side by side"),
    ("Point-in-time recovery", "You read the right values from the past and repaired only the damaged rows, losing nothing since"),
]


class RecapWidget(LBWidget):
    _esm = BASE_JS + _JS
    items = traitlets.List().tag(sync=True)

    def __init__(self, done=None, **kw):
        done = done or [False] * len(ITEMS)
        super().__init__(items=[{"feature": f, "built": b, "done": bool(d), "soon": d is None}
                                for (f, b), d in zip(ITEMS, done)], **kw)
