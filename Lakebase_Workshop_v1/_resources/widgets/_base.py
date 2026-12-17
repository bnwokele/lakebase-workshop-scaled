"""Shared look and plumbing for every workshop widget.

JS side: `setup(el)` builds a styled root, `rpc(model)` returns `call(cmd, data)`,
a Promise resolved by the Python method `on_<cmd>(**data)` (run in a thread).
"""
from __future__ import annotations

import datetime as _dt
import decimal
import threading
import traceback

import anywidget
import traitlets

BASE_JS = r"""
const BASE_CSS = `
.lbw { --sans:"DM Sans",system-ui,sans-serif; --mono:"DM Mono",ui-monospace,monospace;
  --lava:#FF3621; --lava-h:#E02E1B; --navy:#0B2026; --navy-8:#1B3139; --navy-7:#2C545E; --oat:#EEEDE9; --oat-l:#F9F7F4;
  --white:#FFF; --line:#E3E1DC; --txt:#1B3139; --txt2:#5A6F77; --txt3:#9AA7AB; --ok:#00A972; --err:#E5231F; --warn:#F2960D;
  --blue:#2272B4; --blue-h:#1B5F98; --blue-l:#E8F1F9;
  font-family:var(--sans); color:var(--txt); font-size:15px; line-height:1.5; width:100%; box-sizing:border-box; padding:20px 24px; }
:where(.lbw) * { box-sizing:border-box; }
:where(.lbw) .card { background:transparent; }
/* a widget's few controls: a plain row, no bar, no title */
:where(.lbw) .top { display:flex; align-items:center; gap:10px; flex-wrap:wrap; margin-bottom:12px; min-height:40px; }
:where(.lbw) .top .grow { flex:1; }
/* the card's top strip: an icon, a short label, actions on the right (no title banner) */
:where(.lbw) .head { padding:10px 14px 10px 18px; background:var(--oat-l); border-bottom:1px solid var(--line); display:flex; align-items:center;
  gap:12px; min-height:58px; }
:where(.lbw) .head h3 { margin:0; font-size:17px; font-weight:500; color:var(--txt); display:flex; align-items:center; gap:10px; }
:where(.lbw) .head .grow { flex:1; }
:where(.lbw) .ico { display:inline-flex; color:var(--lava); flex-shrink:0; } :where(.lbw) .ico svg { width:20px; height:20px; }
:where(.lbw) .bar { padding:12px 18px; border-bottom:1px solid var(--line); display:flex; gap:10px; align-items:center; flex-wrap:wrap; }
:where(.lbw) .body { padding:0; }
:where(.lbw) .field { display:flex; flex-direction:column; gap:6px; }
:where(.lbw) .label { font-size:12.5px; font-family:var(--mono); color:var(--txt2); }
:where(.lbw) select, :where(.lbw) input[type=text], :where(.lbw) input[type=number] { min-height:40px; border:1px solid var(--line);
  border-radius:6px; background:var(--white); padding:8px 12px; font:inherit; color:var(--txt); }
:where(.lbw) select:focus, :where(.lbw) input:focus { outline:none; border-color:var(--blue); }
:where(.lbw) .btn { min-height:40px; border:1px solid transparent; border-radius:6px; background:var(--blue); color:var(--white); font:inherit;
  font-size:15px; font-weight:500; padding:7px 18px; cursor:pointer; transition:background .12s, border-color .12s;
  display:inline-flex; align-items:center; gap:8px; white-space:nowrap; }
:where(.lbw) .btn:hover { background:var(--blue-h); }
:where(.lbw) .btn:disabled { background:#C9CED1; border-color:transparent; color:var(--white); cursor:not-allowed; }
:where(.lbw) .btn svg { width:14px; height:14px; }
:where(.lbw) .btn.ghost { background:var(--white); color:var(--txt); border-color:var(--line); }
:where(.lbw) .btn.ghost:hover { border-color:var(--txt2); }
:where(.lbw) .btn.ghost:disabled { background:var(--white); color:var(--txt3); }
:where(.lbw) .btn.ghost.on { background:var(--navy-8); color:var(--white); border-color:var(--navy-8); }
:where(.lbw) .btn.danger { background:var(--lava); color:var(--white); } :where(.lbw) .btn.danger:hover { background:var(--lava-h); }
:where(.lbw) .btn.danger:disabled { background:#F4A79D; }
:where(.lbw) .btn.dark { background:var(--navy-8); }
:where(.lbw) .muted { color:var(--txt2); } :where(.lbw) .faint { color:var(--txt3); }
:where(.lbw) .mono { font-family:var(--mono); }
:where(.lbw) .pill, :where(.lbw) .tag { display:inline-block; padding:3px 10px; border-radius:5px; font-family:var(--mono); font-size:13px;
  background:var(--oat); color:var(--txt2); white-space:nowrap; }
:where(.lbw) .pill.ok { background:rgba(0,169,114,.12); color:#00875B; } :where(.lbw) .pill.err { background:rgba(229,35,31,.1); color:var(--err); }
:where(.lbw) .pill.warn { background:rgba(242,150,13,.15); color:#9A5D00; } :where(.lbw) .pill.blue { background:var(--blue-l); color:var(--blue); }
:where(.lbw) .kpis { display:grid; grid-template-columns:repeat(4,1fr); gap:10px; }
:where(.lbw) .kpi { padding:14px; border:1px solid var(--line); border-radius:10px; }
:where(.lbw) .kpi .v { font-size:30px; font-weight:500; font-family:var(--mono); color:var(--txt); }
:where(.lbw) .kpi .l { font-size:13px; font-family:var(--mono); color:var(--txt2); }
:where(.lbw) .kpi.pass { border-color:rgba(0,169,114,.4); } :where(.lbw) .kpi.pass .v { color:#00875B; }
/* tables: one rounded row per record, mono text, muted column names (like a printed ledger) */
:where(.lbw) table.t { border-collapse:separate; border-spacing:0 6px; width:100%; font-family:var(--mono); font-size:14.5px; }
:where(.lbw) table.t th { text-align:left; font-weight:400; font-size:13px; color:var(--txt2); padding:4px 16px 0; white-space:nowrap;
  position:sticky; top:0; background:var(--white); z-index:1; }
:where(.lbw) table.t td { padding:11px 16px; background:var(--white); border-top:1px solid var(--line); border-bottom:1px solid var(--line);
  vertical-align:middle; white-space:nowrap; color:var(--txt); }
:where(.lbw) table.t td:first-child { border-left:1px solid var(--line); border-radius:8px 0 0 8px; color:var(--blue); }
:where(.lbw) table.t td:last-child { border-right:1px solid var(--line); border-radius:0 8px 8px 0; }
:where(.lbw) table.t tr.dim td { color:var(--txt3); background:var(--oat-l); }
:where(.lbw) table.t.plain td:first-child { color:var(--txt); }
:where(.lbw) .scroll { max-height:460px; overflow:auto; }
:where(.lbw) .err-box { color:var(--err); padding:12px 14px; white-space:pre-wrap; font-family:var(--mono); font-size:14px;
  background:rgba(229,35,31,.05); border:1px solid rgba(229,35,31,.25); border-radius:8px; }
:where(.lbw) .spin { display:inline-block; width:15px; height:15px; border:2px solid var(--oat); border-top-color:var(--lava);
  border-radius:50%; animation:lbw-spin .6s linear infinite; vertical-align:middle; margin-right:8px; }
@keyframes lbw-spin { to { transform:rotate(360deg); } }
/* code: light, line numbers, Databricks colors (keywords lava, strings blue) */
:where(.lbw) pre.sql { background:var(--white); color:var(--txt); border:1px solid var(--line); border-radius:8px; padding:14px 18px;
  font-family:var(--mono); font-size:15px; line-height:1.75; white-space:pre; margin:0; max-height:360px; overflow:auto; tab-size:2; }
:where(.lbw) .code .kw { color:#E4402C; } :where(.lbw) .code .fn { color:#8B4FD8; } :where(.lbw) .code .str { color:var(--blue); } :where(.lbw) .code .num { color:var(--navy-8); }
:where(.lbw) .code .cmt { color:var(--txt3); font-style:italic; } :where(.lbw) .code .op { color:var(--txt2); } :where(.lbw) .code .param { color:#B35C00; }
:where(.lbw) .editor { display:flex; background:var(--white); border-top:1px solid var(--line); border-bottom:1px solid var(--line); }
:where(.lbw) .editor.boxed { border:1px solid var(--line); border-radius:8px; overflow:hidden; }
:where(.lbw) .editor .gut { flex-shrink:0; padding:14px 0; width:52px; text-align:right; padding-right:14px; color:var(--txt3);
  font-family:var(--mono); font-size:15px; line-height:1.75; user-select:none; overflow:hidden; background:var(--white); }
:where(.lbw) .editor .area { position:relative; flex:1; min-width:0; }
:where(.lbw) .editor pre, :where(.lbw) .editor textarea { margin:0; padding:14px 18px 14px 4px; font-family:var(--mono); font-size:15px; line-height:1.75;
  white-space:pre; tab-size:2; border:none; min-height:120px; width:100%; }
:where(.lbw) .editor pre { position:absolute; inset:0; pointer-events:none; overflow:hidden; color:var(--txt); background:transparent; }
:where(.lbw) .editor textarea { position:relative; z-index:1; display:block; background:transparent; color:transparent; caret-color:var(--txt);
  resize:none; overflow:auto; outline:none; }
:where(.lbw) .editor:focus-within { box-shadow:inset 3px 0 0 var(--lava); }
:where(.lbw) .editor textarea::selection { background:rgba(34,114,180,.2); color:transparent; }
:where(.lbw) .hint-key { font-family:var(--mono); font-size:12.5px; color:var(--txt3); }
`;
const ICONS = {
  table: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M9 9v11"/></svg>',
  editor: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 10l3 2-3 2M12 15h5"/></svg>',
  play: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M7 4.5v15l12-7.5z"/></svg>',
  roadmap: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="5" cy="18" r="2"/><circle cx="19" cy="6" r="2"/><path d="M7 18h6a3 3 0 0 0 0-6h-2a3 3 0 0 1 0-6h6"/></svg>',
  setup: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><ellipse cx="12" cy="5.5" rx="8" ry="2.5"/><path d="M4 5.5v13c0 1.4 3.6 2.5 8 2.5s8-1.1 8-2.5v-13M4 12c0 1.4 3.6 2.5 8 2.5s8-1.1 8-2.5"/></svg>',
  schema: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="3" width="7" height="6" rx="1.5"/><rect x="14" y="15" width="7" height="6" rx="1.5"/><rect x="14" y="3" width="7" height="6" rx="1.5"/><path d="M10 6h4M17.5 9v6"/></svg>',
  hint: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/></svg>',
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 12.5l5 5L20 6.5"/></svg>',
  terminal: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M13 15h4"/></svg>',
  refresh: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7"/></svg>',
  key: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 6l3 3M15 8l2 2"/></svg>',
};
function icon(name) { return `<span class="ico">${ICONS[name] || ''}</span>`; }
function top(left, right) {   // the controls row above a widget: left items, right items
  return `<div class="top">${left || ''}<div class="grow"></div>${right || ''}</div>`;
}
function strip(iconName, title, right) {   // the top strip of a card: icon, short label, actions
  return `<div class="head"><h3>${icon(iconName)}${title}</h3><div class="grow"></div>${right || ''}</div>`;
}
const SQL_KW = new Set(['SELECT','FROM','WHERE','ORDER','BY','LIMIT','AS','AND','OR','NOT','NULL','IS','IN','ON','JOIN',
  'LEFT','RIGHT','INNER','OUTER','FULL','CROSS','WITH','OVER','DESC','ASC','PARTITION','GROUP','HAVING','INSERT','UPDATE',
  'DELETE','CREATE','DROP','ALTER','TABLE','INTO','VALUES','SET','BETWEEN','LIKE','ILIKE','DISTINCT','UNION','ALL','EXISTS',
  'CASE','WHEN','THEN','ELSE','END','TRUE','FALSE','BEGIN','COMMIT','INDEX','REFERENCES','PRIMARY','KEY','DEFAULT','LATERAL',
  'GRANT','REVOKE','ROLE','SCHEMA','USAGE','NOLOGIN','TO','TRUNCATE','PRIVILEGES','ADD','COLUMN','CHECK','FOREIGN','GENERATED','ALWAYS','IDENTITY',
  'TABLES','INTERVAL','RETURNING','ONLY','IF','CONSTRAINT','UNIQUE','ROLLBACK','TRANSACTION','FOR','USING','CASCADE']);
const SQL_FN = new Set(['count','sum','avg','min','max','coalesce','row_number','rank','round','cast','left','split_part',
  'to_tsvector','to_bm25query','plainto_tsquery','ai_query','now','lower','upper','string_agg','array_agg','nullif']);
function highlightSql(raw) {
  return esc(raw).replace(
    /(--[^\n]*)|(&#39;(?:(?!&#39;).)*&#39;)|(%\([a-z_]+\)s|\$[0-9]+)|(\b[0-9]+(?:\.[0-9]+)?\b)|(&lt;=&gt;|&lt;@&gt;|::|&gt;=|&lt;=|&lt;&gt;|!=|[+\-*\/=()]|&lt;|&gt;)|([A-Za-z_][A-Za-z0-9_]*)/g,
    (m, cmt, str, param, num, op, word) => {
      if (cmt) return `<span class="cmt">${cmt}</span>`;
      if (str) return `<span class="str">${str}</span>`;
      if (param) return `<span class="param">${param}</span>`;
      if (num) return `<span class="num">${num}</span>`;
      if (op) return `<span class="op">${op}</span>`;
      if (SQL_KW.has(word.toUpperCase())) return `<span class="kw">${word}</span>`;
      if (SQL_FN.has(word.toLowerCase())) return `<span class="fn">${word}</span>`;
      return m;
    });
}
function sqlEditor(parent, opts) {   // a light SQL editor with line numbers; opts.boxed draws its own border
  const wrap = h('div', { className: 'editor code' + (opts && opts.boxed ? ' boxed' : '') });
  const gut = h('div', { className: 'gut' }); const area = h('div', { className: 'area' });
  const layer = h('pre'); const ta = h('textarea', { spellcheck: false });
  const sync = () => {
    layer.innerHTML = highlightSql(ta.value) + '\n'; layer.scrollTop = ta.scrollTop; layer.scrollLeft = ta.scrollLeft;
    const n = Math.max(1, ta.value.split('\n').length);
    if (gut.childElementCount !== n) gut.innerHTML = Array.from({ length: n }, (_, i) => `<div>${i + 1}</div>`).join('');
    gut.scrollTop = ta.scrollTop;
    ta.style.height = 'auto'; ta.style.height = Math.min(520, Math.max(120, ta.scrollHeight + 2)) + 'px';   // grow with the code
  };
  ta.addEventListener('input', sync); ta.addEventListener('scroll', sync);
  ta.addEventListener('keydown', (e) => { if (e.key === 'Tab') { e.preventDefault(); ta.setRangeText('  ', ta.selectionStart, ta.selectionEnd, 'end'); sync(); } });
  area.append(layer, ta); wrap.append(gut, area); parent.appendChild(wrap);
  return { get value() { return ta.value; }, set value(v) { ta.value = v; sync(); }, el: ta };
}
function setup(el, cls) {
  if (!document.querySelector('link[data-lbw-fonts]')) {
    const l = document.createElement('link'); l.rel = 'stylesheet'; l.dataset.lbwFonts = '1';
    l.href = 'https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=DM+Mono:wght@400;500&display=swap';
    document.head.appendChild(l);
  }
  const st = document.createElement('style'); st.textContent = BASE_CSS + (typeof CSS === 'string' ? CSS : ''); el.appendChild(st);
  const root = document.createElement('div'); root.className = 'lbw ' + (cls || ''); el.appendChild(root);
  return root;
}
function rpc(model) {
  let n = 0; const pending = {};
  model.on('change:resp', () => {
    const r = model.get('resp'); const p = pending[r.id];
    if (!p) return; delete pending[r.id];
    r.ok ? p.res(r.data) : p.rej(new Error(r.error));
  });
  return (cmd, data) => new Promise((res, rej) => {
    const id = Date.now() + '-' + (n++); pending[id] = { res, rej };
    model.set('req', { id, cmd, data: data || {} }); model.save_changes();
  });
}
function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function h(tag, attrs, html) { const e = document.createElement(tag); Object.assign(e, attrs || {}); if (html != null) e.innerHTML = html; return e; }
"""


def jsonable(x):
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [jsonable(v) for v in x]
    if isinstance(x, decimal.Decimal):
        return float(x)
    if isinstance(x, (_dt.date, _dt.datetime)):
        return x.isoformat()
    if hasattr(x, "item"):  # numpy scalars
        return x.item()
    return x


class LBWidget(anywidget.AnyWidget):
    """Subclasses set _esm = BASE_JS + their code and implement on_<cmd>(**data)."""
    req = traitlets.Dict().tag(sync=True)
    resp = traitlets.Dict().tag(sync=True)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.observe(self._dispatch, names="req")

    def _dispatch(self, change):
        r = change["new"] or {}
        if not r.get("id"):
            return

        def run():
            try:
                data = getattr(self, f"on_{r['cmd']}")(**(r.get("data") or {}))
                self.resp = {"id": r["id"], "ok": True, "data": jsonable(data)}
            except Exception as e:
                traceback.print_exc()
                self.resp = {"id": r["id"], "ok": False, "error": f"{type(e).__name__}: {e}"}

        threading.Thread(target=run, daemon=True).start()
