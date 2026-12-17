"""Section 1 setup in one cell: project, database, tables and seed data, shown as a progress bar that explains each step.

    from setup_flow import run_setup
    run_setup()

Every step is idempotent, so re-running the cell skips what already exists. On a failure the bar stops on the failed
step and the cell raises, so "Run all" stops there too. Outside a notebook (jobs) the same steps print plain text.
"""
from __future__ import annotations

import contextlib
import os
import time
import traceback

import setup as _cfg
from seed_data import create_schema, seed_data, table_counts
from setup import ensure_database, ensure_project_resource, project_url

STEPS = [
    {"id": "config", "title": "Your settings", "eta": "instant",
     "what": "Reads the notebook parameters (the widgets bar at the top) and your login. Blank parameters are derived "
             "from your user name, so every attendee gets their own project, app and Unity Catalog schema.",
     "why": "Many attendees share one workspace. Per-user names keep your resources apart, so nothing you do can "
            "break someone else's workshop."},
    {"id": "project", "title": "Lakebase project", "eta": "a few seconds",
     "what": "Creates your <b>Lakebase project</b> (or reuses it, or restores it if a cleanup deleted it). A project "
             "comes with a <code>production</code> branch and a read-write <b>endpoint</b>: the Postgres compute.",
     "why": "The project is the container for everything else: branches (Section 4), the app's access (Section 5) "
            "and point-in-time restore (Section 7). Compute is serverless and scales to zero when idle."},
    {"id": "database", "title": "Database and schema", "eta": "up to ~20 s if compute is waking up",
     "what": "Connects to <code>databricks_postgres</code> as you, with a short-lived OAuth token instead of a "
             "password, and creates the schema <code>shop</code>.",
     "why": "Your Databricks identity <i>is</i> your Postgres role: no credentials to manage. Lakehouse Sync "
            "(Section 6) replicates this database, so the shop lives here."},
    {"id": "tables", "title": "Shop tables", "eta": "a second",
     "what": "Creates <code>customers</code>, <code>products</code>, <code>inventory</code>, <code>orders</code> and "
             "<code>order_items</code>, with primary keys, foreign keys and <code>CHECK (on_hand &gt;= 0)</code> "
             "on the stock.",
     "why": "The rules live in the database, not only in the app: whatever the code does, Postgres refuses a negative "
            "stock or an order for a product that doesn't exist."},
    {"id": "data", "title": "Seed data", "eta": "~10-20 s",
     "what": "Inserts 30 products in 5 categories with their stock, 300 customers and 2,500 orders spread over the "
             "last 60 days, in one transaction. Skipped if your shop is already seeded.",
     "why": "Real-looking history makes the next sections meaningful: best sellers, items about to run out, orders "
            "waiting to ship, and a change history worth analyzing."},
    {"id": "check", "title": "Ready", "eta": "a second",
     "what": "Counts the rows in every table and checks the shop is complete.",
     "why": "Each section ends with a checkpoint like this one: you always know where you stand."},
]


class _Log:
    """File-like: each printed line goes to the running step's log, live."""

    def __init__(self, on_line):
        self._buf, self._on_line = "", on_line

    def write(self, s):
        self._buf += s
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            if line.strip():
                self._on_line(line)
        return len(s)

    def flush(self):
        if self._buf.strip():
            self._on_line(self._buf)
        self._buf = ""


def _config_items():
    def item(label, value, env, hint):
        return {"label": label, "value": value, "param": bool(os.environ.get(env)),
                "hint": "set by a notebook parameter" if os.environ.get(env) else hint}
    return [
        {"label": "User", "value": _cfg.CURRENT_USER, "param": False, "hint": "your login"},
        item("Project", _cfg.PROJECT_ID, "LBWS_PROJECT_ID", "derived from your user name"),
        {"label": "Postgres", "value": f"{_cfg.DATABASE}.{_cfg.PG_SCHEMA}", "param": False, "hint": "fixed"},
        item("Catalog", _cfg.UC_CATALOG, "LBWS_CATALOG", "your own catalog if you have one, else main"),
        item("UC schema", _cfg.UC_SCHEMA, "LBWS_UC_SCHEMA", "derived from your user name"),
    ]


def _config_step():
    for c in _config_items():
        print(f"{c['label']:<10}: {c['value']}" + ("   (notebook parameter)" if c["param"] else ""))


def _check_step(result: dict):
    c = table_counts()
    for t, n in c.items():
        print(f"{t:<12} {n:>6,} rows")
    if c.get("products") != 30 or c.get("customers", 0) < 300 or c.get("orders", 0) < 2000:
        raise RuntimeError("The shop is incomplete: re-run this cell.")
    result.update(c)


def run_setup():
    """Run every setup step behind a live progress bar. Returns the table counts."""
    from IPython.display import display
    from widgets.setup_progress import SetupProgressWidget

    steps = [dict(s, status="todo", log=[], error="", started=0, ended=0) for s in STEPS]
    wdg = SetupProgressWidget(steps=steps, config={"items": _config_items()}, started=time.time() * 1000)
    display(wdg)

    def update(i, **kw):
        steps[i] = dict(steps[i], **kw)
        wdg.steps = [dict(s) for s in steps]   # a new list, so the change syncs to the browser

    counts: dict = {}
    actions = {"config": _config_step, "project": ensure_project_resource, "database": ensure_database,
               "tables": create_schema, "data": seed_data, "check": lambda: _check_step(counts)}
    t0 = time.time()
    for i, s in enumerate(steps):
        update(i, status="run", started=time.time() * 1000)
        log = _Log(lambda line, i=i: update(i, log=steps[i]["log"] + [line]))
        try:
            with contextlib.redirect_stdout(log):
                actions[s["id"]]()
            log.flush()
        except Exception as e:
            log.flush()
            update(i, status="err", ended=time.time() * 1000, error=f"{type(e).__name__}: {e}")
            wdg.state, wdg.ended = "error", time.time() * 1000
            print(f"✗ Setup stopped at step {i + 1}, {s['title']}: {type(e).__name__}: {e}")
            traceback.print_exc(limit=3)
            raise RuntimeError(f"Setup failed at '{s['title']}'. Fix the error above and re-run the cell.") from None
        update(i, status="ok", ended=time.time() * 1000)

    try:
        url = project_url()
    except Exception:
        url = ""
    wdg.summary = {"url": url, "kpis": [{"v": f"{counts.get('products', 0)}", "l": "products"},
                                        {"v": f"{counts.get('customers', 0):,}", "l": "customers"},
                                        {"v": f"{counts.get('orders', 0):,}", "l": "orders"},
                                        {"v": f"{counts.get('order_items', 0):,}", "l": "order lines"}]}
    wdg.ended, wdg.state = time.time() * 1000, "done"
    # Plain-text trace, for job runs where the widget isn't rendered
    print(f"✓ Setup complete in {time.time() - t0:.0f}s: project {_cfg.PROJECT_ID}, "
          f"{counts.get('products', 0)} products, {counts.get('customers', 0):,} customers, "
          f"{counts.get('orders', 0):,} orders" + (f"\n  Lakebase UI: {url}" if url else ""))
    return counts
