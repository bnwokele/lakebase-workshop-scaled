"""Shop operations app: take orders, move them through fulfilment, restock, handle returns.

Runs as the app's service principal, a member of the least-privilege Postgres role shop_app: it can read the shop
and take orders, move stock, restock and refund, but it cannot change prices or delete anything.
Every write goes through ops.py, one transaction per action.
"""
import os
import threading
import time

import psycopg
from databricks.sdk import WorkspaceClient
from flask import Flask, jsonify, request, send_file

import ops

w = WorkspaceClient()
ENDPOINT = os.environ["LAKEBASE_ENDPOINT"]
DATABASE = os.environ.get("LAKEBASE_DATABASE", "databricks_postgres")
S = ops.S
USER = os.environ.get("DATABRICKS_CLIENT_ID") or w.current_user.me().user_name

app = Flask(__name__)
_conn, _born, _lock = None, 0, threading.Lock()


def _connect():
    host = w.postgres.get_endpoint(name=ENDPOINT).status.hosts.host
    token = w.postgres.generate_database_credential(endpoint=ENDPOINT).token
    return psycopg.connect(host=host, dbname=DATABASE, user=USER, password=token, sslmode="require",
                           autocommit=True, connect_timeout=30)


def _with_conn(fn):
    """Run fn(conn). Reconnects when the token is old or the connection died (scale-to-zero, idle timeout)."""
    global _conn, _born
    with _lock:
        for attempt in range(3):
            try:
                if _conn is None or _conn.closed or _conn.broken or time.time() - _born > 2400:
                    if _conn is not None and not _conn.closed:
                        _conn.close()
                    _conn, _born = _connect(), time.time()
                return fn(_conn)
            except psycopg.OperationalError:
                if _conn is not None:
                    _conn.close()
                _conn = None
                if attempt == 2:
                    raise
                time.sleep(1 + 2 * attempt)  # the compute wakes up in a moment


def q(stmt, params=None):
    def run(conn):
        with conn.cursor() as cur:
            cur.execute(stmt, params)
            if cur.description is None:
                return []
            cols = [c.name for c in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]
    return _with_conn(run)


def act(fn, *args):
    """Run one ops.* action; business errors become a 400 with a readable message."""
    try:
        return jsonify({"ok": True, "result": _with_conn(lambda conn: fn(conn, *args))})
    except (ops.OutOfStock, ValueError) as e:
        return jsonify({"error": str(e)}), 400
    except psycopg.errors.ForeignKeyViolation:
        return jsonify({"error": "that item is not part of this order"}), 400
    except psycopg.errors.CheckViolation as e:
        return jsonify({"error": f"rejected by a constraint: {e.diag.constraint_name}"}), 400


@app.get("/")
def index():
    return send_file("index.html")


@app.get("/api/summary")
def summary():
    return jsonify(q(f"""SELECT
        (SELECT count(*) FROM {S}.orders WHERE created_at > now() - interval '24 hours') AS orders_24h,
        (SELECT coalesce(sum(total), 0) FROM {S}.orders WHERE created_at > now() - interval '24 hours'
                                                          AND status <> 'cancelled') AS revenue_24h,
        (SELECT count(*) FROM {S}.orders WHERE status = 'paid') AS to_ship,
        (SELECT count(*) FROM {S}.inventory WHERE on_hand <= reorder_point) AS low_stock,
        (SELECT count(*) FROM {S}.returns WHERE status = 'requested') AS open_returns""")[0])


@app.get("/api/catalog")
def catalog():
    return jsonify({
        "customers": q(f"SELECT id, name, city FROM {S}.customers ORDER BY id LIMIT 200"),
        "products": q(f"""SELECT p.sku, p.name, p.price, i.on_hand FROM {S}.products p
                          JOIN {S}.inventory i USING (sku) ORDER BY p.sku"""),
    })


@app.get("/api/orders")
def orders():
    return jsonify(q(f"""SELECT o.id, c.name AS customer, o.status, o.total, o.refunded_total,
                                to_char(o.created_at, 'Mon DD HH24:MI') AS created,
                                string_agg(oi.quantity || ' x ' || p.name, ', ' ORDER BY p.name) AS items
                         FROM {S}.orders o JOIN {S}.customers c ON c.id = o.customer_id
                         JOIN {S}.order_items oi ON oi.order_id = o.id JOIN {S}.products p ON p.sku = oi.sku
                         GROUP BY o.id, c.name ORDER BY o.id DESC LIMIT 40"""))


@app.get("/api/orders/delivered")
def delivered_orders():
    """The latest delivered orders: the ones a customer can return items from."""
    return jsonify(q(f"""SELECT o.id, c.name AS customer, to_char(o.created_at, 'Mon DD') AS created
                         FROM {S}.orders o JOIN {S}.customers c ON c.id = o.customer_id
                         WHERE o.status = 'delivered' ORDER BY o.id DESC LIMIT 30"""))


@app.get("/api/orders/<int:oid>/lines")
def order_lines(oid):
    return jsonify(q(f"""SELECT oi.sku, p.name, oi.quantity FROM {S}.order_items oi JOIN {S}.products p USING (sku)
                         WHERE oi.order_id = %s ORDER BY p.name""", (oid,)))


@app.post("/api/orders")
def new_order():
    b = request.get_json()
    return act(ops.place_order, int(b["customer_id"]), {b["sku"]: int(b["quantity"])})


@app.post("/api/orders/<int:oid>/advance")
def advance(oid):
    return act(ops.advance_order, oid)


@app.post("/api/orders/<int:oid>/cancel")
def cancel(oid):
    return act(ops.cancel_order, oid)


@app.get("/api/inventory")
def inventory():
    return jsonify(q(f"""SELECT p.sku, p.name, p.category, i.on_hand, i.reorder_point,
                                i.on_hand <= i.reorder_point AS low,
                                (SELECT coalesce(sum(quantity), 0) FROM {S}.restock_orders r
                                 WHERE r.sku = i.sku AND r.status = 'requested') AS on_order
                         FROM {S}.inventory i JOIN {S}.products p USING (sku)
                         ORDER BY (i.on_hand <= i.reorder_point) DESC, i.on_hand"""))


@app.get("/api/restocks")
def restocks():
    return jsonify(q(f"""SELECT r.id, r.sku, p.name, r.quantity, r.status, to_char(r.created_at, 'Mon DD HH24:MI') AS created
                         FROM {S}.restock_orders r JOIN {S}.products p USING (sku)
                         ORDER BY (r.status = 'requested') DESC, r.id DESC LIMIT 30"""))


@app.post("/api/restocks")
def new_restock():
    return act(ops.request_restock, request.get_json()["sku"])


@app.post("/api/restocks/<int:rid>/receive")
def receive(rid):
    return act(ops.receive_restock, rid)


@app.get("/api/returns")
def returns():
    return jsonify(q(f"""SELECT r.id, r.order_id, p.name, r.quantity, r.reason, r.status,
                                to_char(r.created_at, 'Mon DD HH24:MI') AS created
                         FROM {S}.returns r JOIN {S}.products p USING (sku) ORDER BY r.id DESC LIMIT 30"""))


@app.post("/api/returns")
def new_return():
    b = request.get_json()
    return act(ops.request_return, int(b["order_id"]), b["sku"], int(b["quantity"]), b["reason"])


@app.post("/api/returns/<int:rid>/refund")
def refund(rid):
    return act(ops.refund_return, rid)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("DATABRICKS_APP_PORT", 8000)))
