"""Section 6: simulated store traffic. A background thread runs the same operations as the app (ops.py):
orders, payments, shipping, deliveries, cancellations, restocks and returns, about one per second.

    from traffic import start_traffic, traffic_status, stop_traffic
"""
from __future__ import annotations

import random
import threading
import time
from collections import Counter

from setup import PG_SCHEMA as S, PROD_BRANCH, DATABASE, _new_connection
import shop  # noqa: F401  (puts _resources/app on sys.path)
import ops

RESTOCK_LEAD_SECONDS = 90  # the supplier delivers about 90 s after a restock order
HOT_SHARE = 0.25           # share of orders for the few products that are already low: some of them run out

_state = {"thread": None, "stop": threading.Event(), "counts": Counter(), "started": None, "until": None, "error": None}


def _one(conn, rng, hot):
    def pick(q, params=None):
        with conn.cursor() as cur:
            cur.execute(q, params)
            return cur.fetchall()

    r = rng.random()
    if r < 0.50:  # new order, biased towards a few hot products so some of them run out
        n_cust = pick(f"SELECT max(id) FROM {S}.customers")[0][0]
        skus = [s for (s,) in pick(f"SELECT sku FROM {S}.products")]
        sku = rng.choice(hot) if rng.random() < HOT_SHARE else rng.choice(skus)
        try:
            ops.place_order(conn, rng.randint(1, n_cust), {sku: rng.choice([1, 1, 2, 3])})
            return "order placed"
        except ops.OutOfStock:
            return "order rejected: out of stock"
    if r < 0.80:  # move the oldest open orders forward
        rows = pick(f"""SELECT id FROM {S}.orders WHERE status IN ('placed', 'paid', 'shipped')
                        ORDER BY updated_at LIMIT 20""")
        if rows:
            return f"order {ops.advance_order(conn, rng.choice(rows)[0])}"
    elif r < 0.83:
        rows = pick(f"SELECT id FROM {S}.orders WHERE status = 'placed' ORDER BY id DESC LIMIT 20")
        if rows:
            ops.cancel_order(conn, rng.choice(rows)[0])
            return "order cancelled"
    elif r < 0.90:  # receive the deliveries that are due, then reorder what is low
        due = pick(f"""SELECT id FROM {S}.restock_orders WHERE status = 'requested'
                       AND created_at < now() - make_interval(secs => %s)""", (RESTOCK_LEAD_SECONDS,))
        if due:
            ops.receive_restock(conn, rng.choice(due)[0])
            return "restock received"
        low = pick(f"""SELECT i.sku FROM {S}.inventory i WHERE i.on_hand <= i.reorder_point AND NOT EXISTS
                       (SELECT 1 FROM {S}.restock_orders r WHERE r.sku = i.sku AND r.status = 'requested')""")
        if low:
            ops.request_restock(conn, rng.choice(low)[0])
            return "restock requested"
    elif r < 0.96:
        line = pick(f"""SELECT oi.order_id, oi.sku FROM {S}.order_items oi JOIN {S}.orders o ON o.id = oi.order_id
                        WHERE o.status = 'delivered' AND NOT EXISTS (SELECT 1 FROM {S}.returns r
                              WHERE r.order_id = oi.order_id AND r.sku = oi.sku)
                        ORDER BY o.updated_at DESC LIMIT 50""")
        if line:
            oid, sku = rng.choice(line)
            ops.request_return(conn, oid, sku, 1, rng.choices(["damaged", "wrong_item", "not_needed", "other"], [3, 2, 4, 1])[0])
            return "return requested"
    else:
        rows = pick(f"SELECT id FROM {S}.returns WHERE status = 'requested' LIMIT 20")
        if rows:
            ops.refund_return(conn, rng.choice(rows)[0])
            return "return refunded"
    return "idle"


def _loop(minutes, per_second, seed):
    rng = random.Random(seed)
    conn = _new_connection(PROD_BRANCH, DATABASE)
    try:
        with conn.cursor() as cur:
            cur.execute(f"SELECT sku FROM {S}.inventory ORDER BY on_hand LIMIT 6")
            hot = [s for (s,) in cur.fetchall()]
        end = time.time() + minutes * 60
        while time.time() < end and not _state["stop"].is_set():
            try:
                _state["counts"][_one(conn, rng, hot)] += 1
            except Exception as e:  # keep going: one failed action must not stop the store
                _state["counts"]["errors"] += 1
                _state["error"] = str(e)[:200]
                if conn.closed or conn.broken:
                    conn = _new_connection(PROD_BRANCH, DATABASE)
            time.sleep(rng.expovariate(per_second))
    finally:
        conn.close()


def start_traffic(minutes: int = 20, per_second: float = 1.5, seed: int = None):
    """Run the store in the background for `minutes` (max 45: the database token lasts an hour)."""
    if _state["thread"] and _state["thread"].is_alive():
        print("Traffic is already running:", traffic_status())
        return
    minutes = min(minutes, 45)
    _state.update(stop=threading.Event(), counts=Counter(), started=time.time(), until=time.time() + minutes * 60, error=None)
    t = threading.Thread(target=_loop, args=(minutes, per_second, seed), daemon=True)
    t.start()
    _state["thread"] = t
    print(f"✓ Store traffic running for {minutes} min (~{per_second:g} actions/s). traffic_status() to watch, stop_traffic() to stop.")


def traffic_status() -> dict:
    running = bool(_state["thread"] and _state["thread"].is_alive())
    out = {"running": running, **dict(sorted(_state["counts"].items()))}
    if running:
        out["minutes_left"] = round((_state["until"] - time.time()) / 60, 1)
    if _state["error"]:
        out["last_error"] = _state["error"]
    return out


def stop_traffic():
    _state["stop"].set()
    if _state["thread"]:
        _state["thread"].join(timeout=10)
    print("✓ Traffic stopped:", traffic_status())
