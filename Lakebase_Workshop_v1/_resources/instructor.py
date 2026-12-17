"""Instructor helpers: autopilot (run the notebook unattended, e.g. as a job) and catch-up.

Autopilot is OFF unless the notebook gets the job parameter autopilot=true.
"""
from __future__ import annotations

import os


def autopilot() -> bool:
    return os.environ.get("LBWS_AUTOPILOT", "false").lower() == "true"


# Notebook parameters (the widgets bar at the top of the notebook; job parameters with the same names override them).
# Blank means "derive it from your login". name -> (environment variable, label)
PARAMETERS = {
    "project_id": ("LBWS_PROJECT_ID", "Lakebase project (blank: lbws-<you>)"),
    "catalog": ("LBWS_CATALOG", "UC catalog (blank: your own, else main)"),
    "uc_schema": ("LBWS_UC_SCHEMA", "UC schema (blank: lbws_<you>)"),
}
_applied = None  # parameter values the session was set up with


def enable_from_widget(dbutils):
    """Create the notebook parameters and apply them. Call before `from setup import *`."""
    global _applied
    values = {}
    for name, (env, label) in PARAMETERS.items():
        try:
            dbutils.widgets.text(name, "", label)   # no-op if it exists (or a job passed it)
            values[name] = dbutils.widgets.get(name).strip()
        except Exception:
            values[name] = ""
    if _applied is not None and values != _applied:
        changed = ", ".join(k for k in values if values[k] != _applied[k])
        raise RuntimeError(f"Parameter changed after setup ({changed}): the names are fixed for this session. "
                           "Run dbutils.library.restartPython(), then run the notebook again from the top.")
    _applied = values
    for name, (env, _) in PARAMETERS.items():
        if values[name]:
            os.environ[env] = values[name]
    try:  # instructor only: a job parameter, not shown in the widgets bar
        if dbutils.widgets.get("autopilot"):
            os.environ["LBWS_AUTOPILOT"] = dbutils.widgets.get("autopilot")
    except Exception:
        pass
    if autopilot():
        print("Autopilot ON: the migration is solved automatically.")


def solve_migration():
    from branching import SOLUTION, run_migration
    run_migration(SOLUTION)


def use_app():
    """Autopilot stand-in for clicking in the app: one restock received, one return refunded (same ops.py)."""
    from setup import PG_SCHEMA as S, scalar, sql
    import shop
    sku = scalar(f"SELECT sku FROM {S}.inventory ORDER BY on_hand LIMIT 1")
    shop.receive_restock(shop.request_restock(sku))
    line = sql(f"""SELECT oi.order_id, oi.sku FROM {S}.order_items oi JOIN {S}.orders o ON o.id = oi.order_id
                   WHERE o.status = 'delivered' ORDER BY o.id DESC LIMIT 1""").iloc[0]
    shop.refund_return(shop.request_return(int(line.order_id), line.sku, 1, "not_needed"))


def catch_up(section: int):
    """Bring a late attendee's project to the start of `section` (4 to 7; the drill only needs Sections 1 to 5)."""
    from setup import ensure_project
    from seed_data import create_schema, seed_data
    from app_role import role_checks, solve
    ensure_project(); create_schema(); seed_data()
    if not all(c[1] for c in role_checks()):
        solve()
    if section >= 5:
        solve_migration()
    if section >= 6:  # Section 6 needs the app's features in use, not the app itself
        use_app()
    print(f"✓ Ready for Section {section}")
