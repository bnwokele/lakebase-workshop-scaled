"""Section 6: one SQL query, two engines. The same query runs on Lakebase (Postgres, the app's database) and on the
lakehouse (Databricks SQL on the Delta tables Lakebase CDF keeps up to date), each with a chronometer."""
from __future__ import annotations

import re
import time

import traitlets

from ._base import BASE_JS, LBWidget

QUERY = """-- Revenue by category, last 30 days. Edit it and run it again: both engines get the same SQL.
SELECT p.category,
       count(DISTINCT o.id)                       AS orders,
       round(sum(oi.quantity * oi.unit_price), 2) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.id
JOIN products p     ON p.sku = oi.sku
WHERE o.status <> 'cancelled'
  AND o.created_at > current_timestamp - INTERVAL '30' DAY
GROUP BY p.category
ORDER BY revenue DESC"""

TABLES = ("customers", "products", "inventory", "orders", "order_items", "restock_orders", "returns")
_NAME = re.compile(r"(?i)\b(from|join)\s+(" + "|".join(TABLES) + r")\b")


def for_engine(query: str, engine: str) -> str:
    """Qualify the shop's table names for one engine: shop.<t> on Lakebase, the synced current-state views on the lakehouse."""
    if engine == "lakebase":
        from setup import PG_SCHEMA
        return _NAME.sub(lambda m: f"{m.group(1)} {PG_SCHEMA}.{m.group(2).lower()}", query)
    from lakehouse_sync import cur
    return _NAME.sub(lambda m: f"{m.group(1)} {cur(m.group(2).lower())}", query)


_JS = r"""
const CSS = `
.en .bar { display:flex; justify-content:flex-end; gap:10px; margin-bottom:10px; }
.en .go { font-size:15.5px; padding:10px 24px; }
.en .duel { display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-top:16px; }
.en .side { border:1px solid var(--line); border-radius:8px; padding:14px 18px; min-width:0; }
.en .side.win { border-color:rgba(0,169,114,.5); box-shadow:inset 0 3px 0 #00A972; }
.en .who { font-size:15.5px; font-weight:600; } .en .what { font-size:13px; color:var(--txt2); margin-top:2px; }
.en .clock { font-family:var(--mono); font-size:34px; font-weight:500; margin:10px 0 6px; letter-spacing:-.5px; }
.en .side.win .clock { color:#00875B; }
.en .side table { font-size:13px; } .en .side .err-box { margin-top:8px; }
.en .verdict:empty { display:none; } .en .verdict { margin-top:14px; padding:14px 18px; border-radius:8px; background:var(--oat-l);
  font-size:15.5px; } .en .verdict b { font-size:17px; } .en .verdict .why { margin-top:6px; font-size:14px; color:var(--txt2); }
@container (max-width:760px) { .en .duel { grid-template-columns:1fr; } }`;
function render({ model, el }) {
  const root = setup(el, 'en'); const call = rpc(model);
  root.innerHTML = `<div class="bar"><button class="btn go">${ICONS.play}Run on both engines</button></div><div class="ed"></div>
    <div class="duel">${[['lakebase', 'Lakebase', 'Postgres, the app\'s database'], ['lakehouse', 'Lakehouse', 'Databricks SQL on the Delta tables synced by Lakebase CDF']]
      .map(([k, n, d]) => `<div class="side ${k}"><div class="who">${n}</div><div class="what">${d}</div><div class="clock">0.000 s</div><div class="out"></div></div>`).join('')}</div>
    <div class="verdict"></div>`;
  const ed = sqlEditor(root.querySelector('.ed'), { boxed: true }); ed.value = model.get('query');
  const go = root.querySelector('.go'), verdict = root.querySelector('.verdict');
  const fmt = (ms) => (ms / 1000).toFixed(3) + ' s';
  function table(r) {
    if (!r.columns.length) return '<div class="faint">no rows</div>';
    return `<table class="t plain"><thead><tr>${r.columns.map(c => `<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>${r.rows.slice(0, 8)
      .map(row => `<tr>${row.map(v => `<td>${esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
  }
  async function race() {
    go.disabled = true; verdict.innerHTML = ''; const t0 = performance.now(), done = {};
    const sides = ['lakebase', 'lakehouse'].map(k => ({ k, el: root.querySelector('.side.' + k) }));
    sides.forEach(s => { s.el.classList.remove('win'); s.el.querySelector('.out').innerHTML = ''; });
    const tick = () => { sides.forEach(s => { if (!done[s.k]) s.el.querySelector('.clock').textContent = fmt(performance.now() - t0); });
      if (Object.keys(done).length < 2) requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
    await Promise.all(sides.map(async (s) => {
      try { const r = await call('run', { engine: s.k, query: ed.value }); done[s.k] = r;
        s.el.querySelector('.clock').textContent = fmt(r.ms); s.el.querySelector('.out').innerHTML = table(r);
      } catch (e) { done[s.k] = { error: true }; s.el.querySelector('.clock').textContent = '—';
        s.el.querySelector('.out').innerHTML = `<div class="err-box">${esc(e.message)}</div>`; }
    }));
    const a = done.lakebase, b = done.lakehouse;
    if (a && b && !a.error && !b.error) {
      const fast = a.ms <= b.ms ? ['lakebase', 'Lakebase', a, 'the Lakehouse', b] : ['lakehouse', 'The Lakehouse', b, 'Lakebase', a];
      root.querySelector('.side.' + fast[0]).classList.add('win');
      const x = fast[4].ms / Math.max(fast[2].ms, 0.1);
      verdict.innerHTML = `<b>${fast[1]} was ${x >= 10 ? Math.round(x) : x.toFixed(1)}&times; faster</b> on this query
        (${fmt(fast[2].ms)} against ${fmt(fast[4].ms)}).
        <div class="why">${fast[0] === 'lakebase'
          ? 'At a few thousand orders, Postgres answers in milliseconds, while a distributed engine pays a fixed cost to start any query. The lakehouse wins as the data grows, and either way the analytics never touch the database the app is using.'
          : 'The lakehouse engine scans columnar Delta tables in parallel, and the query never touches the database the app is using.'}</div>`;
    }
    go.disabled = false;
  }
  go.onclick = race;
  ed.el.addEventListener('keydown', (e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); race(); } });
}
export default { render };
"""


class EngineRaceWidget(LBWidget):
    _esm = BASE_JS + _JS
    query = traitlets.Unicode(QUERY).tag(sync=True)

    def on_run(self, engine: str, query: str):
        q = for_engine(query, engine)
        if engine == "lakebase":
            from psycopg.rows import tuple_row
            from setup import _lock, get_conn
            with _lock:
                conn = get_conn()
                t0 = time.perf_counter()
                with conn.cursor(row_factory=tuple_row) as cur:
                    cur.execute(q)
                    rows = cur.fetchall() if cur.description else []
                    cols = [c.name for c in cur.description] if cur.description else []
                ms = (time.perf_counter() - t0) * 1000
        else:
            from setup import get_spark
            spark = get_spark()
            t0 = time.perf_counter()
            df = spark.sql(q)
            res = df.collect()
            ms = (time.perf_counter() - t0) * 1000
            cols = list(df.columns)
            rows = [list(r) for r in res]
        return {"ms": ms, "columns": cols, "rows": [[str(v) for v in r] for r in rows]}
