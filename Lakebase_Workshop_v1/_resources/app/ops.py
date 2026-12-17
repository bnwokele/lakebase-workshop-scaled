"""The shop's operations. Each one is a single Postgres transaction: it fully happens or not at all.

Shared by the app (app.py), the notebook (Section 3) and the traffic generator (Section 6), so what you try
in the notebook is exactly what the app runs. Every function takes an open psycopg connection.
"""
from __future__ import annotations

import os

S = os.environ.get("PG_SCHEMA", "shop")
STATUS_FLOW = {"placed": "paid", "paid": "shipped", "shipped": "delivered"}


class OutOfStock(Exception):
    pass


def place_order(conn, customer_id: int, items: dict) -> int:
    """Take the stock and record the order, atomically. items: {sku: quantity}.

    The stock check and the decrement are one UPDATE, so two clerks can never sell the last tent twice."""
    with conn.transaction(), conn.cursor() as cur:
        total = 0
        for sku, qty in sorted(items.items()):  # always lock rows in the same (sku) order: no deadlock between orders
            cur.execute(f"""UPDATE {S}.inventory i SET on_hand = on_hand - %s, updated_at = now()
                            FROM {S}.products p
                            WHERE i.sku = %s AND p.sku = i.sku AND i.on_hand >= %s
                            RETURNING p.price""", (qty, sku, qty))
            row = cur.fetchone()
            if row is None:  # raising rolls the whole transaction back: no stock is taken, no order exists
                cur.execute(f"""SELECT p.name, i.on_hand FROM {S}.products p JOIN {S}.inventory i USING (sku)
                                WHERE p.sku = %s""", (sku,))
                found = cur.fetchone()
                if found is None:
                    raise OutOfStock(f"Not placed: unknown product {sku}.")
                raise OutOfStock(f"Not placed: only {found[1]} × {found[0]} in stock ({sku}), {qty} requested.")
            total += row[0] * qty
        cur.execute(f"INSERT INTO {S}.orders (customer_id, total) VALUES (%s, %s) RETURNING id", (customer_id, total))
        order_id = cur.fetchone()[0]
        cur.executemany(f"""INSERT INTO {S}.order_items (order_id, sku, quantity, unit_price)
                            SELECT %s, sku, %s, price FROM {S}.products WHERE sku = %s""",
                        [(order_id, q, sku) for sku, q in items.items()])
    return order_id


def advance_order(conn, order_id: int) -> str:
    """placed -> paid -> shipped -> delivered."""
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(f"SELECT status FROM {S}.orders WHERE id = %s FOR UPDATE", (order_id,))
        row = cur.fetchone()
        if row is None or row[0] not in STATUS_FLOW:
            raise ValueError(f"order {order_id} cannot move on from {row[0] if row else 'nowhere'}")
        cur.execute(f"UPDATE {S}.orders SET status = %s, updated_at = now() WHERE id = %s", (STATUS_FLOW[row[0]], order_id))
        return STATUS_FLOW[row[0]]


def cancel_order(conn, order_id: int):
    """Cancel an order that has not shipped yet and put its items back in stock."""
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(f"""UPDATE {S}.orders SET status = 'cancelled', updated_at = now()
                        WHERE id = %s AND status IN ('placed', 'paid') RETURNING id""", (order_id,))
        if cur.fetchone() is None:
            raise ValueError(f"order {order_id} has shipped or is already cancelled")
        cur.execute(f"""UPDATE {S}.inventory i SET on_hand = i.on_hand + oi.quantity, updated_at = now()
                        FROM {S}.order_items oi WHERE oi.order_id = %s AND oi.sku = i.sku""", (order_id,))


# ── Section 4, agent A: restocking ───────────────────────────────────────────
def request_restock(conn, sku: str, quantity: int = None) -> int:
    """Ask the supplier for more. Default quantity: three times the reorder point."""
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(f"""INSERT INTO {S}.restock_orders (sku, quantity)
                        SELECT sku, coalesce(%s, 3 * reorder_point) FROM {S}.inventory WHERE sku = %s
                        RETURNING id""", (quantity, sku))
        return cur.fetchone()[0]


def receive_restock(conn, restock_id: int):
    """The delivery arrived: close the restock order and add the units to stock, together."""
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(f"""UPDATE {S}.restock_orders SET status = 'received', received_at = now()
                        WHERE id = %s AND status = 'requested' RETURNING sku, quantity""", (restock_id,))
        row = cur.fetchone()
        if row is None:
            raise ValueError(f"restock order {restock_id} is not open")
        cur.execute(f"UPDATE {S}.inventory SET on_hand = on_hand + %s, updated_at = now() WHERE sku = %s", (row[1], row[0]))


# ── Section 4, agent B: returns ──────────────────────────────────────────────
def request_return(conn, order_id: int, sku: str, quantity: int, reason: str) -> int:
    """A customer sends an item back. The foreign key to order_items rejects items that were never in the order."""
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(f"""INSERT INTO {S}.returns (order_id, sku, quantity, reason) VALUES (%s, %s, %s, %s)
                        RETURNING id""", (order_id, sku, quantity, reason))
        return cur.fetchone()[0]


def refund_return(conn, return_id: int):
    """Refund the customer and, unless the item is damaged, put it back in stock: one transaction."""
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(f"""UPDATE {S}.returns r SET status = 'refunded'
                        FROM {S}.order_items oi
                        WHERE r.id = %s AND r.status = 'requested' AND oi.order_id = r.order_id AND oi.sku = r.sku
                        RETURNING r.order_id, r.sku, r.quantity, r.reason, oi.unit_price""", (return_id,))
        row = cur.fetchone()
        if row is None:
            raise ValueError(f"return {return_id} is not open")
        order_id, sku, qty, reason, unit_price = row
        cur.execute(f"UPDATE {S}.orders SET refunded_total = refunded_total + %s, updated_at = now() WHERE id = %s",
                    (qty * unit_price, order_id))
        if reason != "damaged":
            cur.execute(f"UPDATE {S}.inventory SET on_hand = on_hand + %s, updated_at = now() WHERE sku = %s", (qty, sku))
