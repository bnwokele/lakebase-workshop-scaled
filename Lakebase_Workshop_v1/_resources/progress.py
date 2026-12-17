"""Where am I? Used by the roadmap and recap widgets."""
from __future__ import annotations

from setup import PG_SCHEMA as S, scalar


def _safe(f):
    try:
        return bool(f())
    except Exception:
        return False


def _user_branch() -> bool:
    """Section 2: a branch the attendee created by hand (not production, not the agents')."""
    from ui_tour import WORKSHOP_BRANCHES, list_branches
    return any((b.get("branch_id") or "") not in WORKSHOP_BRANCHES for b in list_branches())


def progress() -> list:
    """One flag per roadmap card: 1 setup, 2 Lakebase UI, 3 data and permissions, 4 branching, 5 app, 6 analytics, 7 drill."""
    from branching import migration_checks
    seeded = _safe(lambda: (scalar(f"SELECT count(*) FROM {S}.orders") or 0) > 1000)
    roles = _safe(lambda: all(c[1] for c in __import__("app_role").role_checks()))
    merged = _safe(lambda: all(c[1] for c in migration_checks()))
    toured = merged or _safe(_user_branch)   # the attendee's branch may have auto-deleted since
    app = _safe(lambda: (scalar(f"SELECT count(*) FROM {S}.returns") or 0) > 0
                and (scalar(f"SELECT count(*) FROM {S}.restock_orders") or 0) > 0)
    synced = _safe(lambda: __import__("lakehouse_sync").sync_checks()[0][1])
    drilled = _safe(lambda: all(c[1] for c in __import__("drill").drill_checks()))
    return [seeded, toured, roles, merged, app, synced, drilled]


def recap_done() -> list:
    seeded, toured, roles, merged, app, synced, drilled = progress()
    return [seeded, seeded, roles, merged, app, synced, synced, drilled]
