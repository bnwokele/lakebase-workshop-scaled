"""Data explorer: guided queries you can edit and run against Lakebase."""
from __future__ import annotations

import traitlets

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `.dx .tabs { display:flex; gap:8px; flex-wrap:wrap; }
.dx .res { padding:2px 0 0; } .dx .meta { font-family:var(--mono); font-size:14px; color:var(--txt2); padding:12px 0 0; min-height:34px;
  display:flex; align-items:center; gap:8px; } .dx .meta .ico svg { width:18px; height:18px; }`;
function render({ model, el }) {
  const root = setup(el, 'dx'); const call = rpc(model);
  const qs = model.get('queries');
  root.innerHTML = `<div class="card">${top('<div class="tabs"></div>', `<button class="btn run">${ICONS.play}Run</button>`)}
    <div class="ed"></div><div class="meta"></div><div class="res"><div class="scroll out"></div></div></div>`;
  const ta = sqlEditor(root.querySelector('.ed'), { boxed: true }), out = root.querySelector('.out'), meta = root.querySelector('.meta');
  const btn = root.querySelector('.run'), tabs = root.querySelector('.tabs');
  const pick = (i) => { tabs.querySelectorAll('.tab').forEach((t, j) => t.classList.toggle('on', i === j)); ta.value = qs[i].sql; run(); };
  qs.forEach((q, i) => { const b = h('button', { className: 'btn ghost tab', textContent: q.label }); b.onclick = () => pick(i); tabs.appendChild(b); });
  async function run() {
    btn.disabled = true; meta.innerHTML = '<span class="spin"></span>running'; out.innerHTML = '';
    try {
      const r = await call('run', { sql: ta.value });
      meta.innerHTML = `${icon('table')} ${r.rows.length} rows &middot; ${r.ms} ms`;
      out.innerHTML = '<table class="t"><thead><tr>' + r.columns.map(c => `<th>${esc(c)}</th>`).join('') + '</tr></thead><tbody>' +
        r.rows.map(row => '<tr>' + row.map(v => `<td>${esc(v)}</td>`).join('') + '</tr>').join('') + '</tbody></table>';
    } catch (e) { meta.textContent = ''; out.innerHTML = `<div class="err-box">${esc(e.message)}</div>`; }
    btn.disabled = false;
  }
  ta.el.addEventListener('keydown', (e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); run(); } });
  btn.onclick = run; pick(0);
}
export default { render };
"""


class DataExplorerWidget(LBWidget):
    _esm = BASE_JS + _JS
    queries = traitlets.List().tag(sync=True)

    def __init__(self, queries, **kw):
        super().__init__(queries=queries, **kw)

    def on_run(self, sql):
        import time
        from setup import sql as run_sql
        t = time.time()
        df = run_sql(sql)
        return {"columns": list(df.columns), "rows": df.head(200).values.tolist(), "ms": int((time.time() - t) * 1000)}
