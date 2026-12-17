"""The shop's operations, from the notebook. The same functions the app runs (`_resources/app/ops.py`).

    from shop import place_order, OutOfStock, stock, order
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "app"))
import ops  # noqa: E402
from ops import OutOfStock  # noqa: E402,F401

from setup import PG_SCHEMA as S, get_conn, sql, _lock  # noqa: E402


def _run(fn, *args):
    with _lock:
        return fn(get_conn(), *args)


def place_order(customer_id: int, items: dict) -> int:
    return _run(ops.place_order, customer_id, items)


def advance_order(order_id: int) -> str:
    return _run(ops.advance_order, order_id)


def cancel_order(order_id: int):
    return _run(ops.cancel_order, order_id)


def request_restock(sku: str, quantity: int = None) -> int:
    return _run(ops.request_restock, sku, quantity)


def receive_restock(restock_id: int):
    return _run(ops.receive_restock, restock_id)


def request_return(order_id: int, sku: str, quantity: int, reason: str) -> int:
    return _run(ops.request_return, order_id, sku, quantity, reason)


def refund_return(return_id: int):
    return _run(ops.refund_return, return_id)


def stock(*skus):
    """Current stock of a few products."""
    return sql(f"""SELECT p.sku, p.name, i.on_hand, i.updated_at FROM {S}.inventory i JOIN {S}.products p USING (sku)
                   WHERE i.sku = ANY(%s) ORDER BY 1""", (list(skus),))


def order(order_id: int):
    """One order with its lines."""
    return sql(f"""SELECT o.id, o.customer_id, o.status, o.total, oi.sku, p.name, oi.quantity, oi.unit_price
                   FROM {S}.orders o JOIN {S}.order_items oi ON oi.order_id = o.id JOIN {S}.products p ON p.sku = oi.sku
                   WHERE o.id = %s ORDER BY oi.sku""", (order_id,))
