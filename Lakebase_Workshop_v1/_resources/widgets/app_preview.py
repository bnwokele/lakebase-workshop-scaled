"""Section 4: the app the coding agents will work on. Left, its git repo (the file tree, and the selected file below it, highlighted); right, a live
preview of the app on your production data, read-only, showing only the features production supports so far."""
from __future__ import annotations

import os

import traitlets

from ._base import BASE_JS, LBWidget

APP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
FILES = ["app.py", "ops.py", "index.html", "app.yaml", "requirements.txt"]   # in the order the tree shows them
REPO = "shop-app"

_JS = r"""
const CSS = `
.ap .split { display:grid; grid-template-columns:1fr 2fr; gap:16px; }
.ap .pane { border:1px solid var(--line); border-radius:8px; overflow:hidden; display:flex; flex-direction:column; height:640px; min-width:0;
  background:var(--white); }
.ap .bar { display:flex; align-items:center; gap:10px; padding:10px 14px; border-bottom:1px solid var(--line); font-size:14px; }
.ap .bar .tag { font-size:12.5px; } .ap .bar .tag.git { background:var(--navy); color:var(--white); }
.ap .bar .tag.pv { background:var(--blue); color:var(--white); }
.ap .bar .sub { font-family:var(--mono); font-size:13px; color:var(--txt2); } .ap .bar .grow { flex:1; }
.ap .tree { flex:none; padding:6px 0; font-family:var(--mono); font-size:14px; background:var(--oat-l); border-bottom:1px solid var(--line); }
.ap .tree .d { padding:3px 14px; color:var(--txt2); }
.ap .tree .f { padding:3px 14px 3px 34px; white-space:nowrap; cursor:pointer; }
.ap .tree .f:hover { background:var(--oat); } .ap .tree .f.on { background:var(--blue-l); color:var(--blue); }
.ap pre.code { flex:1; min-height:0; overflow:auto; margin:0; padding:10px 0; font-family:var(--mono); font-size:13px; line-height:1.6;
  background:var(--white); color:var(--navy); }
.ap .code .ln { display:grid; grid-template-columns:46px 1fr; } .ap .code .n { text-align:right; padding-right:14px; color:var(--txt3); user-select:none; }
.ap .code .t { white-space:pre; padding-right:16px; }
.ap .k { color:#2272B4; font-weight:500; } .ap .s { color:#00875B; } .ap .c { color:#9AA7AB; font-style:italic; }
.ap .m { color:#B36B00; } .ap .fn { color:#7B3FA0; } .ap .tg { color:#D6331F; } .ap .at { color:#9A5D00; } .ap .dc { color:#9A5D00; }
.ap .pane.big { grid-column:1 / -1; height:80vh; }
.ap .pane:fullscreen { height:100vh; border-radius:0; border:0; }
.ap .view { flex:1; position:relative; overflow:hidden; background:var(--oat-l); }
.ap .view iframe { position:absolute; top:0; left:0; border:0; transform-origin:0 0; background:#F9F7F4; }
.ap .note { font-size:13px; color:var(--txt2); padding:8px 14px; border-top:1px solid var(--line); }
@container (max-width:900px) { .ap .split { grid-template-columns:1fr; } }`;
const W = 1100;   // the preview renders at desktop width, scaled down to fit its two thirds

// A small highlighter: one regex per language, tokens become spans, then the text is cut into lines.
const KW_PY = 'def class return if elif else for while in not and or is import from as with try except finally raise lambda yield pass break continue global None True False async await'.split(' ');
const KW_JS = 'const let var function return if else for of in while new try catch throw async await typeof class this null true false undefined export default'.split(' ');
const LANG = {
  py: [['c', /#[^\n]*/], ['s', /[rfbu]?(?:"{3}[\s\S]*?"{3}|'{3}[\s\S]*?'{3}|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')/],
       ['dc', /@[\w.]+/], ['m', /\b\d+(?:\.\d+)?\b/], ['w', /[A-Za-z_]\w*/]],
  html: [['c', /<!--[\s\S]*?-->|\/\/[^\n]*|\/\*[\s\S]*?\*\//], ['tg', /<\/?[A-Za-z][\w-]*|\/?>/],
         ['s', /"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`/],
         ['at', /\b[\w-]+(?==)/], ['m', /\b\d+(?:\.\d+)?(?:px|%|s|vh|em)?\b/], ['w', /[A-Za-z_$][\w$]*/]],
  yaml: [['c', /#[^\n]*/], ['at', /^\s*[\w-]+(?=:)/m], ['s', /"[^"\n]*"|'[^'\n]*'/], ['m', /\b\d+\b/]],
  txt: [['c', /#[^\n]*/], ['m', /[<>=!~]=?\s*[\d.]+/]],
};
function highlight(name, text) {
  const ext = name.split('.').pop(), rules = LANG[ext === 'yml' ? 'yaml' : ext] || LANG.txt;
  const kws = ext === 'py' ? KW_PY : KW_JS;
  const re = new RegExp(rules.map(r => '(' + r[1].source + ')').join('|'), 'gm');
  let out = '', last = 0, m, prevDef = false;
  while ((m = re.exec(text))) {
    if (m[0] === '') { re.lastIndex++; continue; }
    out += esc(text.slice(last, m.index)); last = re.lastIndex;
    let cls = rules[m.slice(1).findIndex(g => g !== undefined)][0], tok = m[0];
    if (cls === 'w') { cls = kws.includes(tok) ? 'k' : (prevDef ? 'fn' : ''); prevDef = tok === 'def' || tok === 'class' || tok === 'function'; }
    else prevDef = false;
    out += cls ? tok.split('\n').map(p => `<span class="${cls}">${esc(p)}</span>`).join('\n') : esc(tok);
  }
  return (out + esc(text.slice(last))).split('\n');
}
function render({ model, el }) {
  const root = setup(el, 'ap'); const call = rpc(model);
  const files = model.get('files'), repo = model.get('repo');
  root.innerHTML = `<div class="split">
    <div class="pane"><div class="bar"><span class="tag git">git repo</span><span class="sub">${esc(repo)} &middot; main</span></div>
      <div class="tree"><div class="d">${esc(repo)}/</div>${files.map(f => `<div class="f" data-f="${esc(f.name)}">${esc(f.name)}</div>`).join('')}</div>
      <pre class="code"></pre></div>
    <div class="pane"><div class="bar"><span class="tag pv">preview</span><span class="sub">on production</span><div class="grow"></div>
        <button class="btn ghost reload">${ICONS.refresh}Refresh</button><button class="btn ghost full">Full screen</button></div>
      <div class="view"><iframe sandbox="allow-scripts" title="app preview"></iframe></div>
      <div class="note"></div></div></div>`;
  const frame = root.querySelector('iframe'), view = root.querySelector('.view'), note = root.querySelector('.note');
  const code = root.querySelector('.code');
  function open(name) {
    root.querySelectorAll('.tree .f').forEach(x => x.classList.toggle('on', x.dataset.f === name));
    const f = files.find(x => x.name === name);
    code.innerHTML = highlight(name, f.text.replace(/\n$/, '')).map((l, i) =>
      `<div class="ln"><span class="n">${i + 1}</span><span class="t">${l || ' '}</span></div>`).join('');
    code.scrollTop = 0;
  }
  root.querySelectorAll('.tree .f').forEach(x => x.onclick = () => open(x.dataset.f));
  open(files[0].name);

  // Full screen: the browser's if the notebook allows it, else the preview takes the whole widget.
  const pv = root.querySelectorAll('.pane')[1], full = root.querySelector('.full');
  const label = () => { full.textContent = (document.fullscreenElement === pv || pv.classList.contains('big')) ? 'Exit full screen' : 'Full screen'; };
  full.onclick = async () => {
    if (document.fullscreenElement === pv) { await document.exitFullscreen(); return; }
    if (pv.classList.contains('big')) { pv.classList.remove('big'); label(); return; }
    try { await pv.requestFullscreen(); } catch (e) { pv.classList.add('big'); pv.scrollIntoView({ block: 'nearest' }); }
    label();
  };
  document.addEventListener('fullscreenchange', label);

  // The preview: the app's real index.html; its fetch() calls come back here and are answered from production.
  const fit = () => { const s = view.clientWidth / W; frame.style.width = W + 'px'; frame.style.height = (view.clientHeight / s) + 'px';
                      frame.style.transform = `scale(${s})`; };
  new ResizeObserver(fit).observe(view);
  window.addEventListener('message', async (e) => {
    if (e.source !== frame.contentWindow || !e.data || !e.data.lbwFetch) return;
    const { id, path, method } = e.data;
    let reply;
    try { reply = await call('api', { path, method }); } catch (err) { reply = { status: 500, body: { error: err.message } }; }
    frame.contentWindow.postMessage({ lbwReply: id, status: reply.status, body: reply.body }, '*');
  });
  async function load() {
    note.textContent = 'Loading the preview...';
    try {
      const r = await call('page');
      frame.srcdoc = r.html;
      note.innerHTML = r.missing.length ? `Not in production yet: ${r.missing.map(esc).join(' and ')}. The agents build them below.`
                                        : 'Everything the app offers is in production.';
    } catch (e) { note.textContent = e.message; }
  }
  root.querySelector('.reload').onclick = load;
  load();
}
export default { render };
"""

# Injected at the top of the app page: fetch() goes to the widget, and features production doesn't have yet are hidden.
_SHIM = """<script>
(() => { let n = 0; const wait = {};
  addEventListener('message', (e) => { const d = e.data || {}; if (!d.lbwReply || !wait[d.lbwReply]) return;
    wait[d.lbwReply](new Response(JSON.stringify(d.body), { status: d.status, headers: { 'Content-Type': 'application/json' } }));
    delete wait[d.lbwReply]; });
  window.fetch = (path, opts) => new Promise((res) => { const id = 'f' + (++n); wait[id] = res;
    parent.postMessage({ lbwFetch: true, id, path: String(path), method: (opts && opts.method) || 'GET' }, '*'); });
})();
</script>"""

_HIDE_RESTOCK = """.kpi:nth-child(4), #inventory .card:nth-child(2), #ti tr > :nth-child(n+5) { display:none !important; }"""
_HIDE_RETURNS = """.kpi:nth-child(5), nav button[data-t="returns"] { display:none !important; }"""


class AppPreviewWidget(LBWidget):
    _esm = BASE_JS + _JS
    files = traitlets.List().tag(sync=True)
    repo = traitlets.Unicode(REPO).tag(sync=True)

    def __init__(self, **kw):
        files = [{"name": f, "text": open(os.path.join(APP_DIR, f)).read()} for f in FILES
                 if os.path.exists(os.path.join(APP_DIR, f))]
        super().__init__(files=files, **kw)

    # ── what production supports ────────────────────────────────────────────
    @staticmethod
    def _features() -> dict:
        from setup import PG_SCHEMA as S, scalar
        col = lambda t, c: bool(scalar("SELECT count(*) FROM information_schema.columns WHERE table_schema = %s "
                                       "AND table_name = %s AND column_name = %s", (S, t, c)))
        return {"restock": col("inventory", "reorder_point") and col("restock_orders", "id"),
                "returns": col("returns", "id") and col("orders", "refunded_total")}

    def on_page(self):
        f = self._features()
        self._f = f
        html = open(os.path.join(APP_DIR, "index.html")).read()
        hide = ("" if f["restock"] else _HIDE_RESTOCK) + ("" if f["returns"] else _HIDE_RETURNS)
        kpis = 3 + f["restock"] + f["returns"]
        style = f"<style>.kpis {{ grid-template-columns:repeat({kpis},1fr) !important; }} {hide}</style>"
        html = html.replace("<head>", "<head>" + _SHIM + style, 1)
        missing = [name for name, ok in (("restocking", f["restock"]), ("returns", f["returns"])) if not ok]
        return {"html": html, "missing": missing}

    # ── the app's read endpoints, answered from production ──────────────────
    def on_api(self, path: str, method: str = "GET"):
        if method != "GET":
            return {"status": 403, "body": {"error": "This is a read-only preview: you deploy the real app in Section 5."}}
        from psycopg.rows import dict_row
        from setup import PG_SCHEMA as S, _lock, get_conn
        f = getattr(self, "_f", None) or self._features()

        def rows(q, params=None):   # plain dicts: NULL stays None (pandas would turn it into NaN, invalid JSON)
            with _lock, get_conn().cursor(row_factory=dict_row) as cur:
                cur.execute(q, params)
                return cur.fetchall()
        p = path.split("?")[0]
        if p == "/api/summary":
            low = f"(SELECT count(*) FROM {S}.inventory WHERE on_hand <= reorder_point)" if f["restock"] else "0"
            ret = f"(SELECT count(*) FROM {S}.returns WHERE status = 'requested')" if f["returns"] else "0"
            body = rows(f"""SELECT
                (SELECT count(*) FROM {S}.orders WHERE created_at > now() - interval '24 hours') AS orders_24h,
                (SELECT coalesce(sum(total), 0) FROM {S}.orders WHERE created_at > now() - interval '24 hours'
                                                                  AND status <> 'cancelled') AS revenue_24h,
                (SELECT count(*) FROM {S}.orders WHERE status = 'paid') AS to_ship,
                {low} AS low_stock, {ret} AS open_returns""")[0]
        elif p == "/api/catalog":
            body = {"customers": rows(f"SELECT id, name, city FROM {S}.customers ORDER BY id LIMIT 200"),
                    "products": rows(f"""SELECT p.sku, p.name, p.price, i.on_hand FROM {S}.products p
                                         JOIN {S}.inventory i USING (sku) ORDER BY p.sku""")}
        elif p == "/api/orders":
            refunded = "o.refunded_total" if f["returns"] else "0 AS refunded_total"
            body = rows(f"""SELECT o.id, c.name AS customer, o.status, o.total, {refunded},
                                   to_char(o.created_at, 'Mon DD HH24:MI') AS created,
                                   string_agg(oi.quantity || ' x ' || p.name, ', ' ORDER BY p.name) AS items
                            FROM {S}.orders o JOIN {S}.customers c ON c.id = o.customer_id
                            JOIN {S}.order_items oi ON oi.order_id = o.id JOIN {S}.products p ON p.sku = oi.sku
                            GROUP BY o.id, c.name ORDER BY o.id DESC LIMIT 40""")
        elif p == "/api/orders/delivered":
            body = rows(f"""SELECT o.id, c.name AS customer, to_char(o.created_at, 'Mon DD') AS created
                            FROM {S}.orders o JOIN {S}.customers c ON c.id = o.customer_id
                            WHERE o.status = 'delivered' ORDER BY o.id DESC LIMIT 30""")
        elif p.startswith("/api/orders/") and p.endswith("/lines"):
            body = rows(f"""SELECT oi.sku, p.name, oi.quantity FROM {S}.order_items oi JOIN {S}.products p USING (sku)
                            WHERE oi.order_id = %s ORDER BY p.name""", (int(p.split("/")[3]),))
        elif p == "/api/inventory":
            if f["restock"]:
                body = rows(f"""SELECT p.sku, p.name, p.category, i.on_hand, i.reorder_point, i.on_hand <= i.reorder_point AS low,
                                       (SELECT coalesce(sum(quantity), 0) FROM {S}.restock_orders r
                                        WHERE r.sku = i.sku AND r.status = 'requested') AS on_order
                                FROM {S}.inventory i JOIN {S}.products p USING (sku)
                                ORDER BY (i.on_hand <= i.reorder_point) DESC, i.on_hand""")
            else:
                body = rows(f"""SELECT p.sku, p.name, p.category, i.on_hand, NULL AS reorder_point, false AS low, 0 AS on_order
                                FROM {S}.inventory i JOIN {S}.products p USING (sku) ORDER BY i.on_hand""")
        elif p == "/api/restocks":
            body = rows(f"""SELECT r.id, r.sku, p.name, r.quantity, r.status, to_char(r.created_at, 'Mon DD HH24:MI') AS created
                            FROM {S}.restock_orders r JOIN {S}.products p USING (sku)
                            ORDER BY (r.status = 'requested') DESC, r.id DESC LIMIT 30""") if f["restock"] else []
        elif p == "/api/returns":
            body = rows(f"""SELECT r.id, r.order_id, p.name, r.quantity, r.reason, r.status,
                                   to_char(r.created_at, 'Mon DD HH24:MI') AS created
                            FROM {S}.returns r JOIN {S}.products p USING (sku) ORDER BY r.id DESC LIMIT 30""") if f["returns"] else []
        else:
            return {"status": 404, "body": {"error": f"no route {p}"}}
        return {"status": 200, "body": body}
