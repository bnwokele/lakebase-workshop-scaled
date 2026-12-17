"""Section 2 task: name the branch you created in the Lakebase UI; the widget checks that it exists in your project."""
from __future__ import annotations

import traitlets

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `
.bc .ask { display:flex; gap:10px; align-items:center; flex-wrap:wrap; }
.bc .ask input { width:340px; font-family:var(--mono); font-size:15px; }
.bc a.btn { text-decoration:none; }
.bc .res { margin-top:12px; display:flex; flex-direction:column; gap:8px; }
.bc .row { display:grid; grid-template-columns:28px 1fr auto; gap:12px; align-items:center; min-height:56px; padding:10px 18px;
  border:1px solid var(--line); border-radius:8px; font-size:15px; }
.bc .row.ok { border-color:rgba(0,169,114,.45); } .bc .row.ok .i { color:var(--ok); }
.bc .row.no { border-color:rgba(255,54,33,.4); } .bc .row.no .i { color:var(--lava); }
.bc .i { font-family:var(--mono); font-size:18px; text-align:center; } .bc .i svg { width:20px; height:20px; }
.bc .meta { font-family:var(--mono); font-size:13px; color:var(--txt2); margin-top:2px; }
.bc .others { font-size:14px; color:var(--txt2); display:flex; gap:6px; flex-wrap:wrap; align-items:center; }
.bc .empty { border:1px dashed var(--line); border-radius:8px; min-height:56px; }`;
function render({ model, el }) {
  const root = setup(el, 'bc'); const call = rpc(model);
  root.innerHTML = `<div class="card">${top(`<div class="ask"><input type="text" placeholder="the name of your branch" spellcheck="false">
      <button class="btn check">Check</button></div>`,
      model.get('url') ? `<a class="btn ghost" href="${esc(model.get('url'))}" target="_blank">Open your project in Lakebase &#8599;</a>` : '')}
    <div class="res"><div class="empty"></div></div></div>`;
  const input = root.querySelector('input'), btn = root.querySelector('.check'), res = root.querySelector('.res');
  async function check() {
    btn.disabled = true; btn.innerHTML = '<span class="spin"></span>Checking';
    try {
      const r = await call('check', { name: input.value });
      const others = r.others && r.others.length && !r.ok ? `<div class="others">branches you created: ${r.others.map(o =>
        `<span class="tag">${esc(o)}</span>`).join('')}</div>` : '';
      res.innerHTML = r.ok
        ? `<div class="row ok"><span class="i">${ICONS.check}</span><div>${esc(r.message)}
             <div class="meta">parent ${esc(r.branch.parent)} &middot; created ${esc(r.branch.created)} UTC</div></div>
             ${r.branch.url ? `<a class="btn ghost" href="${esc(r.branch.url)}" target="_blank">Open it &#8599;</a>` : ''}</div>
           <div class="row ok"><span class="i">${ICONS.check}</span><div>Step complete: continue with <b>Explore data and permissions</b> below.</div><span></span></div>`
        : `<div class="row no"><span class="i">!</span><div>${esc(r.message)}</div><span></span></div>${others}`;
    } catch (e) { res.innerHTML = `<div class="err-box">${esc(e.message)}</div>`; }
    btn.disabled = false; btn.textContent = 'Check';
  }
  btn.onclick = check;
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); check(); } });
}
export default { render };
"""


class BranchCheckWidget(LBWidget):
    _esm = BASE_JS + _JS
    url = traitlets.Unicode("").tag(sync=True)

    def __init__(self, **kw):
        from setup import project_url
        try:
            url = project_url()
        except Exception:
            url = ""
        super().__init__(url=url, **kw)

    def on_check(self, name):
        from ui_tour import find_branch
        r = find_branch(name or "")
        if r.get("ok") and self.url and r["branch"].get("uid"):
            r["branch"]["url"] = f"{self.url}/branches/{r['branch']['uid']}"
        return r
