"""Lab steps (the roadmap): the build sections, with live progress."""
from __future__ import annotations

import traitlets

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `
.rm .grid { display:grid; grid-template-columns:repeat(7, minmax(0,1fr)); gap:8px; }
.rm .sec { display:flex; flex-direction:column; gap:6px; padding:14px; border:1px solid var(--line); border-radius:10px; background:var(--white); }
.rm .sec.locked { background:var(--oat-l); color:var(--txt3); } .rm .sec.locked .d { color:var(--txt3); }
.rm .sec.soon { border-style:dashed; background:transparent; }
.rm .row1 { display:flex; align-items:center; justify-content:space-between; margin-bottom:4px; }
.rm .num { font-family:var(--mono); font-size:20px; color:var(--blue); }
.rm .sec.locked .num { color:var(--txt3); } .rm .sec.done .num { color:var(--ok); }
.rm .t { font-weight:500; font-size:15.5px; line-height:1.3; } .rm .d { font-size:13.5px; color:var(--txt2); line-height:1.45; flex:1; }
.rm .dur { font-family:var(--mono); font-size:13px; color:var(--txt3); margin-top:4px; }
.rm .reset { margin-top:14px; border:1px solid rgba(229,35,31,.35); border-radius:10px; padding:16px 18px; }
.rm .reset.ok { border-color:rgba(0,169,114,.45); }
.rm .reset h4 { margin:0 0 8px; font-size:16px; font-weight:500; } .rm .reset ul { margin:8px 0 14px; padding-left:20px; line-height:1.75; }
.rm .reset .acts { display:flex; gap:10px; }
.rm .reset pre { background:var(--oat-l); color:var(--txt); border:1px solid var(--line); font-family:var(--mono); font-size:13.5px;
  line-height:1.7; padding:12px 14px; border-radius:8px; margin:12px 0 0; white-space:pre-wrap; max-height:260px; overflow:auto; }
.rm .wrap { container-type:inline-size; }
.rm .lt { font-size:17px; font-weight:600; } .rm .lm { margin-left:10px; font-family:var(--mono); font-size:13.5px; color:var(--txt2); }
@container (max-width:1050px){ .rm .grid{grid-template-columns:repeat(4, minmax(0,1fr));} }
@container (max-width:620px){ .rm .grid{grid-template-columns:repeat(2, minmax(0,1fr));} }`;
function render({ model, el }) {
  const root = setup(el, 'rm');
  const call = rpc(model);
  let confirming = false;
  const draw = () => {
    const secs = model.get('sections'), prog = model.get('progress') || [], rs = model.get('reset_state');
    const done = prog.filter(Boolean).length, total = secs.filter(s => !s.soon).length;
    const mins = secs.reduce((n, s) => n + (parseInt(String(s.duration).replace(/[^0-9]/g, '')) || 0), 0);
    root.innerHTML = `<div class="card">${top(`<span class="lt">Lab steps</span><span class="lm">~${mins} min</span>`, `<span class="pill">${done}/${total} done</span>
      <button class="btn ghost" data-el="refresh" ${rs === 'running' ? 'disabled' : ''}>${ICONS.refresh}Refresh</button>
      <button class="btn danger" data-el="reset" ${rs === 'running' ? 'disabled' : ''}>Reset workshop</button>`)}
      <div class="wrap"><div class="grid"></div></div>${resetPanel()}</div>`;
    const grid = root.querySelector('.grid');
    secs.forEach((s, i) => {
      const st = s.soon ? 'soon' : prog[i] ? 'done' : (s.locked_by != null && !prog[s.locked_by] ? 'locked' : '');
      const badge = st === 'soon' ? '<span class="pill">soon</span>' : st === 'done' ? '<span class="pill ok">done</span>' : st === 'locked' ? '<span class="pill">locked</span>' : '<span class="pill blue">next</span>';
      grid.appendChild(h('div', { className: 'sec ' + st }, `<div class="row1"><span class="num">${esc(s.num || i + 1)}</span>${badge}</div>
        <div class="t">${s.title}</div><div class="d">${s.description}</div><div class="dur">${s.duration}</div>`));
    });
  };
  function resetPanel() {
    const rs = model.get('reset_state'), t = model.get('targets') || {}, log = (model.get('reset_log') || []).join('\n');
    if (rs === 'running') return `<div class="reset"><h4><span class="spin"></span>Resetting... (about a minute)</h4><pre>${esc(log)}</pre></div>`;
    if (rs === 'done') return `<div class="reset ok"><h4>&#10003; Reset complete</h4>Everything is deleted. Run the
      <b>Set up your environment</b> cell to start again from an empty project.<pre>${esc(log)}</pre></div>`;
    if (rs === 'error') return `<div class="reset"><h4>Reset incomplete</h4>Some resources could not be deleted (see below).
      Fix the cause and click <b>Reset workshop</b> again.<pre>${esc(log)}</pre></div>`;
    if (!confirming) return '';
    return `<div class="reset"><h4>Reset the workshop?</h4>This permanently deletes everything the workshop created for you:
      <ul><li>Lakebase project <span class="mono">${esc(t.project)}</span>: all branches and all data, <b>no restore</b></li>
      <li>app <span class="mono">${esc(t.app)}</span></li>
      <li>Lakehouse Sync and the Unity Catalog schema <span class="mono">${esc(t.uc)}</span></li>
      <li>the incident drill answer key; <span class="mono">app.yaml</span> goes back to its template</li></ul>
      <div class="acts"><button class="btn danger" data-el="go">Delete everything and reset</button>
      <button class="btn ghost" data-el="cancel">Cancel</button></div></div>`;
  }
  root.addEventListener('click', async (e) => {
    const b = e.target.closest('[data-el]'); if (!b) return;
    if (b.dataset.el === 'reset') { confirming = true; if (['done', 'error'].includes(model.get('reset_state'))) { model.set('reset_state', 'idle'); model.save_changes(); } draw(); }
    if (b.dataset.el === 'cancel') { confirming = false; draw(); }
    if (b.dataset.el === 'refresh') { b.disabled = true; b.innerHTML = '<span class="spin"></span>Refresh';
      try { await call('refresh'); } catch (err) { console.error(err); } draw(); }
    if (b.dataset.el === 'go') { confirming = false; try { await call('reset'); } catch (err) { console.error(err); } }
  });
  ['progress', 'reset_state', 'reset_log'].forEach(t => model.on('change:' + t, draw)); draw();
}
export default { render };
"""

SECTIONS = [   # one card per section of the notebook; locked_by is the index of the card to finish first
    {"num": "1", "title": "Set up your shop", "duration": "~5 min",
     "description": "A Lakebase project, the shop's tables and 60 days of orders, in one cell.",
     "build": "customers, products, stock, 2.5k orders"},
    {"num": "2", "title": "Discover the Lakebase interface", "duration": "~5 min",
     "description": "Tour the main menus, then create a branch by hand and check it from the notebook.",
     "build": "your first branch", "locked_by": 0},
    {"num": "3", "title": "Explore data and permissions", "duration": "~10 min",
     "description": "Orders that can't oversell, then a least-privilege role for the app.",
     "build": "the shop_app role", "locked_by": 1},
    {"num": "4", "title": "Branch databases for coding agents", "duration": "~15 min",
     "description": "Two agents add restocking and returns, each on its own branch. You merge both.",
     "build": "a migration that passes the schema check", "locked_by": 2},
    {"num": "5", "title": "Deploy the app", "duration": "~10 min",
     "description": "A Databricks App for the shop team, running as the least-privilege role.",
     "build": "a shop operations app", "locked_by": 3},
    {"num": "6", "title": "Analytics with Lakehouse Sync", "duration": "~5 min",
     "description": "Every change streams to Unity Catalog. Run analytics there, off the app's database.",
     "build": "the shop's tables, synced to Unity Catalog", "locked_by": 4},
    {"num": "7", "title": "Incident drill", "duration": "~15 min",
     "description": "A migration forgets its WHERE and wipes the stock. Bring it back from the past, lose nothing else.",
     "build": "a repaired production", "locked_by": 5},
]


class RoadmapWidget(LBWidget):
    _esm = BASE_JS + _JS
    sections = traitlets.List().tag(sync=True)
    progress = traitlets.List().tag(sync=True)
    targets = traitlets.Dict().tag(sync=True)
    reset_state = traitlets.Unicode("idle").tag(sync=True)   # idle | running | done | error
    reset_log = traitlets.List().tag(sync=True)

    def __init__(self, progress=None, **kw):
        import setup as cfg
        from app_deploy import APP_NAME
        super().__init__(sections=SECTIONS, progress=list(progress or [False] * len(SECTIONS)),
                         targets={"project": cfg.PROJECT_ID, "app": APP_NAME, "uc": f"{cfg.UC_CATALOG}.{cfg.UC_SCHEMA}"},
                         **kw)

    def on_refresh(self):
        """The Refresh button: check every section's progress again."""
        from progress import progress
        self.progress = list(progress())
        return {"done": sum(map(bool, self.progress))}

    def on_reset(self):
        """The Reset button: delete everything (project purged), then show an empty roadmap."""
        from reset import reset_all
        if self.reset_state == "running":
            return {"ok": False}
        self.reset_log, self.reset_state = [], "running"

        def log(line):
            self.reset_log = self.reset_log + [line]   # a new list, so the change syncs
        try:
            ok = reset_all(purge=True, log=log)
        except Exception as e:
            log(f"✗ {type(e).__name__}: {e}")
            ok = False
        if ok:
            self.progress = [False] * len(SECTIONS)
        self.reset_state = "done" if ok else "error"
        return {"ok": ok}
