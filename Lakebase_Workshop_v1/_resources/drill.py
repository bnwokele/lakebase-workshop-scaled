"""Section 7: the incident drill. A migration forgets its WHERE and sets every stock to 0; the attendee recovers the
stock from a point-in-time branch of production and writes it back, without losing what happened since.

    from drill import break_stock, drill_checks, solve, state
"""
from __future__ import annotations

import base64
import json
import time

from setup import PG_SCHEMA as S, WORKSHOP_DIR, _lock, api, branch_path, get_conn, scalar, sql

BAD_SQL = f"UPDATE {S}.inventory SET on_hand = 0;   -- meant to reset one product: the WHERE clause is missing"
KEY_PATH = f"{WORKSHOP_DIR}/_resources/.drill_key.json"   # outside the database: a restore must not be able to erase it
NEW_CUSTOMER = ("Ana Costa", "Boise")
_key_cache: dict = {}


# ── The answer key (REST: the widget's buttons run outside the notebook command context) ──
def _save_key(key: dict):
    _key_cache.clear()
    _key_cache.update(key)
    try:
        api("POST", "/api/2.0/workspace/import", json={
            "path": KEY_PATH, "format": "AUTO", "overwrite": True, "content": base64.b64encode(json.dumps(key).encode()).decode()})
    except Exception as e:
        print(f"(answer key kept in memory only: {str(e)[:80]})")


def _load_key():
    if _key_cache:
        return dict(_key_cache)
    try:
        r = api("GET", "/api/2.0/workspace/export", params={"path": KEY_PATH, "format": "AUTO"})
        key = json.loads(base64.b64decode(r["content"]))
    except Exception:
        return None
    if "before" not in key:   # a key from the earlier version of the drill: ignore it
        return None
    _key_cache.update(key)
    return dict(_key_cache)


def _stock() -> dict:
    return {r.sku: int(r.on_hand) for r in sql(f"SELECT sku, on_hand FROM {S}.inventory ORDER BY sku").itertuples()}


def _utc(expr: str = "now()") -> str:
    return scalar(f"SELECT to_char(({expr}) AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS')")


# ── The incident ─────────────────────────────────────────────────────────────
def _db_second() -> float:
    """Seconds into the current minute, on the database's clock (point-in-time branching uses the same clock)."""
    return float(scalar("SELECT extract(second FROM now())"))


def _wait_until_second(target: float, log):
    """Sleep until the database clock reaches `target` seconds into a minute (the next minute if already past)."""
    now = _db_second()
    time.sleep((target - now) % 60)


def break_stock(log=print) -> dict:
    """The store runs for a moment, then the bad migration hits production, then the store keeps going.

    Timing, on the database clock (the Lakebase UI's point-in-time picker only takes minutes):
      minute A, :42 and :46  two orders           (stock changes)
      minute A, :50          a delivery received  (the last stock change before the incident)
      minute M = A + 1       fully safe: any reading of "M" in the picker (M:00 or the end of M) has the right stock
      minute M + 1, :10      the incident
    So "M" always works, "A" is too early (before the delivery), and the minute after M is too late if the picker
    means the end of the minute."""
    import shop
    from branching import require_migration
    require_migration()
    key = _load_key()
    if key and not key.get("fixed"):
        return state()   # already broken: show it again
    if key and key.get("fixed"):
        _key_cache.clear()
    stock = _stock()
    busy = sorted(stock, key=stock.get, reverse=True)[:2]   # well-stocked products for the two orders
    n_cust = int(scalar(f"SELECT max(id) FROM {S}.customers"))
    log("The store is open: waiting for the next orders...")
    _wait_until_second(42, log)
    shop.place_order(7 % n_cust + 1, {busy[0]: 1})
    log("Order placed")
    _wait_until_second(46, log)
    shop.place_order(11 % n_cust + 1, {busy[1]: 2})
    log("Second order placed")
    _wait_until_second(50, log)
    low = min(stock, key=stock.get)
    shop.receive_restock(shop.request_restock(low))
    delivered_at = _utc()
    d = float(scalar("SELECT extract(epoch FROM now())"))
    safe_start = (d // 60 + 1) * 60          # minute M starts here...
    if safe_start - d < 5:                   # ...at least 5 s after the delivery, whatever the database's speed
        safe_start += 60
    log("Delivery received. The warehouse runs its stock migration...")
    while True:                              # the incident: 10 s after the end of minute M, on the database clock
        left = safe_start + 70 - float(scalar("SELECT extract(epoch FROM now())"))
        if left <= 0:
            break
        time.sleep(min(left, 15))
    before = _stock()
    conn = get_conn()
    with _lock, conn.transaction(), conn.cursor() as cur:
        cur.execute(f"SELECT to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS')")
        incident_at = cur.fetchone()[0]
        cur.execute(BAD_SQL.split(";")[0])
    safe_minute = scalar("SELECT to_char(to_timestamp(%s) AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS')", (safe_start,))
    # the store keeps going: an order fails on the empty stock, a new customer signs up (she must survive the fix)
    best = max(before, key=before.get)
    try:
        shop.place_order(1, {best: 1})
        failed = ""
    except Exception as e:
        failed = str(e)
    cust_id = int(scalar(f"INSERT INTO {S}.customers (name, email, city) VALUES (%s, %s, %s) RETURNING id",
                         (NEW_CUSTOMER[0], f"ana.costa.{int(time.time())}@example.com", NEW_CUSTOMER[1])))
    _save_key({"incident_at": incident_at, "window_from": delivered_at, "safe_minute": safe_minute, "before": before,
               "touched_before": sorted(set(busy) | {low}), "failed_order": failed,
               "customer_id": cust_id, "customer_at": _utc(), "fixed": False})
    return state()


# ── The fix ──────────────────────────────────────────────────────────────────
def restore_sql(values: dict, branch: str, preview_rows: int = 0) -> str:
    rows = sorted(values.items())
    shown = rows[:preview_rows] if preview_rows else rows
    vals = ",\n       ".join(f"('{sku}', {n})" for sku, n in shown)
    more = f",\n       -- ... {len(rows) - len(shown)} more products" if preview_rows and len(rows) > preview_rows else ""
    return (f"-- on production: the stock read from branch {branch}, plus whatever moved since the incident\n"
            f"-- (the bad UPDATE set everything to 0, so today's on_hand is exactly what moved since)\n"
            f"UPDATE {S}.inventory i SET on_hand = b.on_hand + i.on_hand, updated_at = now()\n"
            f"FROM (VALUES {vals}{more}\n     ) AS b(sku, on_hand)\n"
            f"WHERE i.sku = b.sku;")


def _apply_restore(key: dict, values: dict, branch: str):
    """One transaction: lock the stock, note what moved since the incident, write old value + moved, remember
    what production should now hold (the check compares with it)."""
    conn = get_conn()
    with _lock, conn.transaction(), conn.cursor() as cur:
        cur.execute(f"SELECT sku, on_hand FROM {S}.inventory FOR UPDATE")
        moved = {sku: int(n) for sku, n in cur.fetchall()}   # everything is relative to 0 after the bad UPDATE
        cur.execute(restore_sql(values, branch))
        cur.execute("SELECT to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS.US')")
        restored_at = cur.fetchone()[0]
    key.update(fixed=True, restored_from=branch, restored_at=restored_at,
               moved={s: moved.get(s, 0) for s in values if moved.get(s, 0)},
               expected={s: n + moved.get(s, 0) for s, n in values.items()})
    _save_key(key)


def solve(quiet: bool = False):
    """Instructor / autopilot: put the stock back from the answer key."""
    key = _load_key()
    if key is None:
        return
    _apply_restore(key, key["before"], "the answer key")
    quiet or print("✓ Stock restored on production")


# ── Where things stand ───────────────────────────────────────────────────────
def _app_branch():
    from app_deploy import get_app_json
    app = get_app_json()
    if app is None:
        return None
    return next(((r.get("postgres") or {}).get("branch") for r in app.get("resources") or [] if r.get("postgres")), None)


def drill_checks() -> list:
    key = _load_key()
    if key is None:
        return [("the incident has happened", False, "click Run the bad migration")]
    rows = sql(f"""SELECT sku, on_hand, to_char(updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US') AS at
                   FROM {S}.inventory""")
    now, at = dict(zip(rows.sku, rows.on_hand.astype(int))), dict(zip(rows.sku, rows["at"]))
    if key.get("expected"):   # restored by the widget: old stock + what moved since; later sales are fine
        wrong = [s for s, n in key["expected"].items() if at.get(s, "") <= key["restored_at"] and now.get(s) != n]
    else:                     # fixed another way: the stock from before the incident
        wrong = [s for s, n in key["before"].items() if now.get(s) != n]
    if wrong and all(now.get(s) == 0 for s in wrong):
        hint = "still at 0: copy the stock from your point-in-time branch back to production"
    elif wrong and set(wrong) <= set(key.get("touched_before", [])):
        hint = ("your branch is from too early: the store sold and received stock just before the incident. "
                "Pick a later minute")
    else:
        hint = "copy every product's on_hand from a point-in-time branch from just before the incident"
    checks = [
        (f"stock is back for all {len(key['before'])} products" + (f" ({len(wrong)} still wrong)" if wrong else ""),
         not wrong, hint),
        (f"{NEW_CUSTOMER[0]}, who signed up after the incident, is still a customer",
         bool(scalar(f"SELECT count(*) FROM {S}.customers WHERE id = %s", (key["customer_id"],))),
         "production was replaced by an older copy: only copy the stock back"),
    ]
    app_branch = _app_branch()
    if app_branch is not None:
        checks.append(("the app still runs on production", app_branch == branch_path(),
                       "point the app back at production"))
    return checks


def state() -> dict:
    """Everything the widget shows."""
    from setup import project_url
    key = _load_key()
    try:
        url = project_url()
    except Exception:
        url = ""
    if key is None:
        return {"phase": "ready", "bad_sql": BAD_SQL, "url": url}
    checks = [{"label": l, "ok": bool(ok), "hint": h} for l, ok, h in drill_checks()]
    try:
        from lakehouse_sync import hist
        history = hist("inventory")
    except Exception:
        history = "<catalog>.<schema>.lb_inventory_history"
    return {"phase": "fixed" if all(c["ok"] for c in checks) else "broken", "bad_sql": BAD_SQL, "url": url,
            "incident_at": key["incident_at"], "window_from": key["window_from"], "safe_minute": key.get("safe_minute", ""),
            "products": len(key["before"]), "units": sum(key["before"].values()),
            "failed_order": key.get("failed_order", ""), "customer": NEW_CUSTOMER[0], "history": history,
            "checks": checks}


def start_over() -> dict:
    """Put the stock back and forget the incident, to run the drill again."""
    if _load_key():
        solve(quiet=True)
    _key_cache.clear()
    try:
        api("POST", "/api/2.0/workspace/delete", json={"path": KEY_PATH})
    except Exception:
        pass
    return state()
