"""A single button that opens a page (your Lakebase project, your Unity Catalog schema) in a new tab."""
from __future__ import annotations

import traitlets

from ._base import BASE_JS, LBWidget

_JS = r"""
const CSS = `.lk a.btn { text-decoration:none; font-size:15.5px; padding:10px 22px; } .lk .sub { margin-left:12px; font-family:var(--mono);
  font-size:13.5px; color:var(--txt2); } .lk .none { color:var(--txt2); }`;
function render({ model, el }) {
  const root = setup(el, 'lk'); const url = model.get('url');
  root.innerHTML = url ? `<a class="btn" href="${esc(url)}" target="_blank" rel="noopener">${esc(model.get('label'))} &#8599;</a>
      ${model.get('sub') ? `<span class="sub">${esc(model.get('sub'))}</span>` : ''}`
    : `<span class="none">${esc(model.get('missing') || 'Not available yet: run the setup cell first.')}</span>`;
}
export default { render };
"""


class LinkWidget(LBWidget):
    _esm = BASE_JS + _JS
    url = traitlets.Unicode("").tag(sync=True)
    label = traitlets.Unicode("Open").tag(sync=True)
    sub = traitlets.Unicode("").tag(sync=True)
    missing = traitlets.Unicode("").tag(sync=True)


def project_link() -> LinkWidget:
    """Your Lakebase project, in the Lakebase UI."""
    from setup import PROJECT_ID, project_url
    try:
        url = project_url()
    except Exception:
        url = ""
    return LinkWidget(url=url, label="Open your project in Lakebase", sub=PROJECT_ID,
                      missing="Your project doesn't exist yet: run the setup cell in 1. Set up first.")


def catalog_link() -> LinkWidget:
    """The Unity Catalog schema Lakebase CDF writes to, in Catalog Explorer."""
    from setup import HOST
    from lakehouse_sync import _target
    cat, sch = _target()
    return LinkWidget(url=f"{HOST}/explore/data/{cat}/{sch}", label="Open the synced tables in Catalog Explorer",
                      sub=f"{cat}.{sch}")
