"""Section 7: the incident drill in one widget. Run the bad migration, see the damage, restore the stock from a
point-in-time branch you create in the Lakebase UI, writing it back yourself. Check my fix validates it."""
from __future__ import annotations

import traitlets

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `
.ic .stmt { font-family:var(--mono); font-size:14.5px; padding:14px 18px; border:1px solid var(--line); border-radius:8px; background:var(--oat-l);
  white-space:pre-wrap; } .ic .stmt .c { color:var(--txt3); font-style:italic; }
.ic .btn.red { background:var(--lava); border-color:var(--lava); } .ic .btn.red:hover { background:var(--lava-h); }
.ic .go { margin-top:14px; font-size:15.5px; padding:10px 24px; }
.ic .boom { margin-top:4px; padding:16px 20px; border-radius:8px; background:rgba(255,54,33,.07); border:1px solid rgba(255,54,33,.35); }
.ic .boom .t { font-size:17px; font-weight:600; color:#C4200E; } .ic .boom .big { font-family:var(--mono); font-size:24px; font-weight:500; margin:6px 0 2px; }
.ic .boom .big s { color:var(--txt3); } .ic .boom .big b { color:#C4200E; font-weight:600; }
.ic .lines { margin-top:10px; display:flex; flex-direction:column; gap:6px; font-size:14.5px; }
.ic .lines .x { color:#C4200E; } .ic .lines .k { color:#00875B; }
.ic .task { margin-top:16px; padding:16px 20px; border:1px solid var(--line); border-radius:8px; }
.ic .task h4 { margin:0 0 8px; font-size:16.5px; } .ic .task ol { margin:0; padding-left:22px; line-height:1.8; font-size:15px; }
.ic .task .win { font-family:var(--mono); font-weight:500; background:var(--blue-l); color:var(--blue); padding:2px 8px; border-radius:4px; }
.ic .ask { display:flex; gap:10px; align-items:center; margin-top:12px; flex-wrap:wrap; }
.ic .ask input { width:320px; font-family:var(--mono); font-size:15px; } .ic a.btn { text-decoration:none; }
.ic .hints { margin-top:14px; } .ic .hl { display:flex; flex-direction:column; gap:8px; margin-top:10px; }
.ic .hn { display:grid; grid-template-columns:56px 1fr; gap:12px; padding:12px 16px; border:1px solid var(--line); border-radius:8px;
  font-size:14.5px; line-height:1.6; } .ic .hn > b { font-family:var(--mono); font-weight:400; color:var(--blue); }
.ic .hn code { font-family:var(--mono); font-size:13.5px; background:var(--oat-l); padding:1px 5px; border-radius:4px; } .ic .hn pre.sql { margin:8px 0; }
.ic .task .goal { margin:0; font-size:15px; line-height:1.6; } .ic .task .note { margin-top:8px; font-size:14px; color:var(--txt2); }
.ic .res:empty { display:none; } .ic .task code { font-family:var(--mono); font-size:13.5px; background:var(--oat-l); padding:1px 5px; border-radius:4px; }
.ic .msg:empty { display:none; } .ic .msg { margin-top:10px; font-size:14.5px; color:#C4200E; }
.ic pre.sql { margin-top:12px; font-size:13px; }
.ic .list { display:flex; flex-direction:column; gap:8px; margin-top:12px; }
.ic .row { display:grid; grid-template-columns:30px 1fr; gap:12px; align-items:start; padding:12px 18px; border:1px solid var(--line); border-radius:8px; font-size:15px; }
.ic .row .i { display:flex; align-items:center; justify-content:center; width:26px; height:26px; border-radius:50%; }
.ic .row.ok .i { background:rgba(0,169,114,.12); color:#00875B; } .ic .row.ok .i svg { width:16px; height:16px; }
.ic .row.todo { border-color:rgba(255,54,33,.35); } .ic .row.todo .i { border:2px solid var(--lava); width:22px; height:22px; margin:2px; }
.ic .row .h { font-size:14px; color:var(--txt2); margin-top:3px; }
.ic .end { margin-top:12px; padding:14px 18px; border-radius:8px; font-size:15.5px; font-weight:500; background:rgba(0,169,114,.08); color:#00875B;
  display:flex; align-items:center; gap:12px; } .ic .end .grow { flex:1; }`;
const hhmmss = (iso) => iso ? new Date(iso + 'Z').toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '';
const hhmm = (iso) => iso ? new Date(iso + 'Z').toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '';
const utc = (iso) => iso ? iso.slice(11, 19) + ' UTC' : '';
function render({ model, el }) {
  const root = setup(el, 'ic'); const call = rpc(model);
  function checksHtml(st) {
    return `<div class="list">${(st.checks || []).map(c => `<div class="row ${c.ok ? 'ok' : 'todo'}"><span class="i">${c.ok ? ICONS.check : ''}</span>
      <div><div>${esc(c.label)}</div>${!c.ok && c.hint ? `<div class="h">${esc(c.hint)}</div>` : ''}</div></div>`).join('')}</div>`;
  }
  function draw(st) {
    const stmt = esc(st.bad_sql).replace(/(--.*)$/, '<span class="c">$1</span>');
    if (st.phase === 'ready') {
      root.innerHTML = `<div class="stmt">${stmt}</div><button class="btn red go">Run the bad migration</button><div class="msg"></div>`;
      const b = root.querySelector('.go');
      const onProg = () => { if (b.disabled) b.innerHTML = `<span class="spin"></span>${esc(model.get('progress') || 'Running on production')}`; };
      model.on('change:progress', onProg);
      b.onclick = async () => { b.disabled = true; onProg();
        try { draw(await call('break')); } catch (e) { root.querySelector('.msg').textContent = e.message; b.disabled = false; b.textContent = 'Run the bad migration'; } };
      return;
    }
    const boom = `<div class="boom"><div class="t">Incident: production's stock is gone</div>
        <div class="big">${st.products} products: <s>${st.units.toLocaleString()} units</s> &rarr; <b>0</b></div>
        <div class="lines">${st.failed_order ? `<div class="x">&#10007; The next order was rejected: ${esc(st.failed_order)}</div>` : ''}
          <div class="k">&#10003; ${esc(st.customer)} signed up right after the incident: she must still be there after your fix.</div>
          <div>Open the app's <b>Inventory</b> tab: every product is at 0 and red.</div></div></div>`;
    if (st.phase === 'fixed') {
      root.innerHTML = `<div class="stmt">${stmt}</div>${boom}${checksHtml(st)}
        <div class="end">&#10003; Production repaired, nothing else lost. That's the end of the workshop: see the recap below.<span class="grow"></span>
          <button class="btn ghost again">Run it again</button></div>`;
      const a = root.querySelector('.again'); let armed = null;
      a.onclick = async () => {   // two clicks: confirm() can be blocked inside notebook output frames
        if (!armed) { a.textContent = 'Click again to start over'; armed = setTimeout(() => { armed = null; a.textContent = 'Run it again'; }, 4000); return; }
        clearTimeout(armed); a.disabled = true; draw(await call('again'));
      };
      return;
    }
    root.innerHTML = `<div class="stmt">${stmt}</div>${boom}
      <div class="task"><h4>&#128221; Your task: repair production</h4>
        <p class="goal">Bring production's stock back to what it was before the incident, <b>without losing anything that
          happened since</b>. Then click <b>Check my fix</b>. Stuck? The hints below unlock one at a time.</p>
        <div class="note">Don't restock or refund in the app until production is fixed: the check compares with the stock from before the incident.</div>
        <div class="ask">${st.url ? `<a class="btn ghost" href="${esc(st.url)}" target="_blank">Open your project in Lakebase &#8599;</a>` : ''}
          <button class="btn check">Check my fix</button></div>
        <div class="res"></div>
        <div class="hints"><button class="btn ghost hint">Show hint 1</button><div class="hl"></div></div></div>`;
    const btn = root.querySelector('.check'), res = root.querySelector('.res');
    const histQ = `SELECT _pg_xid AS transaction, min(_timestamp) AS synced_at, count(*) AS products_set_to_0\nFROM ${st.history}\nWHERE _pg_change_type = 'update_postimage' AND on_hand = 0\nGROUP BY _pg_xid ORDER BY synced_at DESC`;
    const valuesQ = `SELECT string_agg(format('(%L, %s)', sku, on_hand), ', ' ORDER BY sku)\nFROM shop.inventory;`;
    const updateQ = `UPDATE shop.inventory i\nSET    on_hand = b.on_hand + i.on_hand   -- old stock + whatever moved since the incident\nFROM   (VALUES <paste the list here>) AS b(sku, on_hand)\nWHERE  i.sku = b.sku;`;
    const HINTS = [
      `Start from the change history you created in Section 6: Lakebase CDF wrote every insert, update and delete of the
       shop to Unity Catalog, including this one. The stock's history is <code>${esc(st.history)}</code>: every version of
       every row, with <code>_pg_change_type</code>, <code>_pg_xid</code> (the transaction) and <code>_timestamp</code>.`,
      `Find when the <code>UPDATE</code> to 0 happened. Ask <b>Genie Code</b> (the assistant in your notebook) something
       like "in ${esc(st.history)}, when were the rows set to on_hand = 0, grouped by transaction?", or run it yourself with
       <code>spark.sql(...)</code>: <pre class="sql">${highlightSql(histQ)}</pre>
       The incident is the transaction that set all ${st.products} products to 0. <code>_timestamp</code> is when the change
       reached Unity Catalog, a few seconds after it happened in Postgres.`,
      `Create a point-in-time branch <b>a minute before</b> that time: in Lakebase, <b>Branches</b> &rsaquo; <b>Create branch</b>,
       parent <b>production</b>, <b>past point in time</b>, hours and minutes in your local time. The minute itself can be too late,
       and two minutes before misses what the store sold and received just before the incident.`,
      `Read the stock on your restored branch. In the Lakebase <b>SQL editor</b>, pick <b>your branch</b> (database
       <code>databricks_postgres</code>) and run this: it returns all ${st.products} rows as one line, ready to paste.
       <pre class="sql">${highlightSql(valuesQ)}</pre>`,
      `Switch the SQL editor to <b>production</b> and run this, with the line from hint 4 in place of the placeholder:
       <pre class="sql">${highlightSql(updateQ)}</pre>
       It changes only <code>on_hand</code>, so ${esc(st.customer)} and everything else written since stay. <code>+ i.on_hand</code>
       keeps any stock that moved after the incident: the bad UPDATE set everything to 0, so today's value is exactly that.
       Then click <b>Check my fix</b>.`,
      `The whole fix: 1. the history (${esc(st.history)}) shows the incident at ${hhmmss(st.incident_at)};
       2. create a branch of production from <span class="win">${hhmm(st.safe_minute)}</span>
       (${esc((st.safe_minute || '').slice(11, 16))} UTC); 3. on that branch, run the query of hint 4; 4. on production,
       run the <code>UPDATE</code> of hint 5 with its result; 5. click <b>Check my fix</b>. Point in time is your undo:
       you read the right values from the past and write back only what was broken.`,
    ];
    let shown = 0; const hb = root.querySelector('.hint'), hl = root.querySelector('.hl');
    hb.onclick = () => { if (shown >= HINTS.length) return;
      hl.insertAdjacentHTML('beforeend', `<div class="hn"><b>hint ${shown + 1}</b><div>${HINTS[shown]}</div></div>`); shown++;
      hb.textContent = shown < HINTS.length ? `Show hint ${shown + 1}` : 'No more hints'; hb.disabled = shown >= HINTS.length; };
    btn.onclick = async () => {
      btn.disabled = true; btn.innerHTML = '<span class="spin"></span>Checking production';
      try { const r = await call('check'); if (r.phase === 'fixed') { draw(r); return; } res.innerHTML = checksHtml(r);
      } catch (e) { res.innerHTML = `<div class="err-box">${esc(e.message)}</div>`; }
      btn.disabled = false; btn.textContent = 'Check my fix';
    };
  }
  draw(model.get('initial'));
}
export default { render };
"""


class IncidentWidget(LBWidget):
    _esm = BASE_JS + _JS
    initial = traitlets.Dict().tag(sync=True)
    progress = traitlets.Unicode("").tag(sync=True)

    def __init__(self, roadmap=None, **kw):
        from drill import state
        self._roadmap = roadmap   # refreshed when production is repaired
        super().__init__(initial=state(), **kw)

    def on_break(self):
        from drill import break_stock
        return break_stock(log=lambda m: setattr(self, "progress", m))

    def on_check(self):
        from drill import state
        st = state()
        if st.get("phase") == "fixed" and self._roadmap is not None:
            try:
                self._roadmap.on_refresh()
            except Exception:
                pass
        return st

    def on_again(self):
        from drill import start_over
        return start_over()
