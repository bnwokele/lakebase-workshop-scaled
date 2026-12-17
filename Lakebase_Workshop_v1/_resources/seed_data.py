"""The shop's operational schema and seed data: customers, products, inventory, orders, order items.

    from seed_data import create_schema, seed_data, table_counts, GUIDED_QUERIES
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from setup import PG_SCHEMA as S, get_conn, scalar, sql, _lock

CATALOG = {  # category -> [(name, price)]
    "Tents": [("Trail 2P Tent", 289), ("Summit 4P Tent", 529), ("Ultralight Bivy", 179),
              ("Family Cabin Tent", 649), ("Tarp Shelter", 89), ("Footprint Groundsheet", 39)],
    "Backpacks": [("Daypack 22L", 79), ("Trekker 45L", 189), ("Expedition 70L", 299),
                  ("Hydration Pack 12L", 69), ("Kids Pack 15L", 49), ("Rain Cover", 25)],
    "Footwear": [("Trail Runner", 139), ("Hiking Boot Mid", 189), ("Approach Shoe", 159),
                 ("Camp Sandal", 59), ("Winter Boot", 229), ("Merino Socks 3-Pack", 35)],
    "Clothing": [("Rain Jacket", 199), ("Down Jacket", 249), ("Fleece Midlayer", 99),
                 ("Hiking Pants", 89), ("Base Layer Top", 69), ("Sun Hoody", 59)],
    "Accessories": [("Headlamp 400lm", 45), ("Trekking Poles", 119), ("Water Filter", 49),
                    ("Camp Stove", 79), ("Insulated Bottle", 32), ("First Aid Kit", 39)],
}
PREFIX = {"Tents": "TNT", "Backpacks": "PCK", "Footwear": "FTW", "Clothing": "CLO", "Accessories": "ACC"}
FIRST = ["James", "Mary", "John", "Priya", "Robert", "Jennifer", "Wei", "Linda", "Omar", "Elena",
         "David", "Sofia", "Kenji", "Susan", "Joseph", "Amara", "Thomas", "Sarah", "Lucas", "Karen"]
LAST = ["Smith", "Johnson", "Nguyen", "Brown", "Garcia", "Muller", "Kim", "Davis", "Rossi", "Martin",
        "Lee", "Patel", "Dubois", "Taylor", "Moore", "Silva", "Clark", "Tanaka", "Lewis", "Novak"]
CITIES = ["Seattle", "Denver", "Boston", "Austin", "Chicago", "Portland", "Salt Lake City", "Atlanta", "Phoenix", "Boise"]

DDL = f"""
CREATE TABLE IF NOT EXISTS {S}.customers (
    id          INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE,
    city        TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS {S}.products (
    sku       TEXT PRIMARY KEY,
    name      TEXT NOT NULL,
    category  TEXT NOT NULL,
    price     NUMERIC(10,2) NOT NULL CHECK (price > 0)
);
CREATE TABLE IF NOT EXISTS {S}.inventory (
    sku         TEXT PRIMARY KEY REFERENCES {S}.products(sku),
    on_hand     INT NOT NULL CHECK (on_hand >= 0),          -- the database refuses to oversell
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS {S}.orders (
    id           INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  INT NOT NULL REFERENCES {S}.customers(id),
    status       TEXT NOT NULL DEFAULT 'placed'
                 CHECK (status IN ('placed', 'paid', 'shipped', 'delivered', 'cancelled')),
    total        NUMERIC(12,2) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS {S}.order_items (
    order_id    INT NOT NULL REFERENCES {S}.orders(id),
    sku         TEXT NOT NULL REFERENCES {S}.products(sku),
    quantity    INT NOT NULL CHECK (quantity > 0),
    unit_price  NUMERIC(10,2) NOT NULL,
    PRIMARY KEY (order_id, sku)
);
CREATE INDEX IF NOT EXISTS idx_orders_customer ON {S}.orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_created ON {S}.orders(created_at);
"""

DEMO_SKUS = ("TNT-01", "ACC-01")  # used by the notebook's order demo: always well stocked
TABLES = ["customers", "products", "inventory", "orders", "order_items"]


def create_schema():
    sql(DDL)
    print(f"✓ Tables ready in {S}: {', '.join(TABLES)}")


def products():
    """[(sku, name, category, price)] in a stable order."""
    return [(f"{PREFIX[cat]}-{i:02d}", name, cat, price)
            for cat, items in CATALOG.items() for i, (name, price) in enumerate(items, 1)]


def _status(age: timedelta, rng) -> str:
    if rng.random() < 0.04:
        return "cancelled"
    if age > timedelta(days=5):
        return "delivered"
    if age > timedelta(days=2):
        return "shipped"
    return "paid" if age > timedelta(hours=6) else "placed"


def seed_data(n_customers: int = 300, n_orders: int = 2500, days: int = 60, seed: int = 7):
    """Insert products, stock, customers and 60 days of orders. Skips when already seeded."""
    if (scalar(f"SELECT count(*) FROM {S}.orders") or 0) >= n_orders:
        print("✓ Data already seeded")
        return
    rng = random.Random(seed)
    prods = products()
    price = {p[0]: p[3] for p in prods}
    popular = [p[0] for p in prods]
    weights = [rng.uniform(0.3, 3.0) for _ in popular]          # a few best sellers, a long tail
    stock = {sku: rng.randint(40, 250) for sku in popular}
    for sku in rng.sample([s for s in popular if s not in DEMO_SKUS], 4):  # a few items are already running low
        stock[sku] = rng.randint(2, 8)
    now = datetime.now(timezone.utc)
    customers = []
    for i in range(n_customers):
        fn, ln = rng.choice(FIRST), rng.choice(LAST)
        customers.append((f"{fn} {ln}", f"{fn}.{ln}.{i}@example.com".lower(), rng.choice(CITIES),
                          now - timedelta(days=rng.randint(days, 2 * 365))))
    orders = []
    for _ in range(n_orders):
        created = now - timedelta(seconds=rng.randint(600, days * 86400))
        lines = {}
        for sku in rng.choices(popular, weights, k=rng.choice([1, 1, 1, 2, 2, 3])):
            lines[sku] = lines.get(sku, 0) + rng.choice([1, 1, 1, 2])
        status = _status(now - created, rng)
        updated = min(now, created + timedelta(hours=rng.randint(1, 96))) if status != "placed" else created
        orders.append((rng.randint(1, n_customers), status, sum(price[s] * q for s, q in lines.items()),
                       created, updated, lines))
    orders.sort(key=lambda o: o[3])                              # ids follow time, like a real shop

    conn = get_conn()
    with _lock, conn.transaction(), conn.cursor() as cur:
        cur.executemany(f"INSERT INTO {S}.products VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING", prods)
        cur.executemany(f"INSERT INTO {S}.inventory (sku, on_hand) VALUES (%s,%s) ON CONFLICT DO NOTHING",
                        list(stock.items()))
        cur.executemany(f"INSERT INTO {S}.customers (name, email, city, created_at) VALUES (%s,%s,%s,%s) "
                        f"ON CONFLICT DO NOTHING", customers)
        items = []
        for cid, st, total, created, updated, lines in orders:
            cur.execute(f"INSERT INTO {S}.orders (customer_id, status, total, created_at, updated_at) "
                        f"VALUES (%s,%s,%s,%s,%s) RETURNING id", (cid, st, total, created, updated))
            oid = cur.fetchone()[0]
            items += [(oid, s, q, price[s]) for s, q in lines.items()]
        cur.executemany(f"INSERT INTO {S}.order_items VALUES (%s,%s,%s,%s)", items)
    print(f"✓ Seeded {len(prods)} products with stock, {n_customers} customers, "
          f"{len(orders):,} orders ({len(items):,} lines) over the last {days} days")


def table_counts() -> dict:
    q = " UNION ALL ".join(f"SELECT '{t}' AS t, count(*) AS n FROM {S}.{t}" for t in TABLES)
    return dict(sql(q).values.tolist())


# ── Guided queries for the data explorer ─────────────────────────────────────
GUIDED_QUERIES = [
    {"label": "Best sellers, last 30 days",
     "sql": f"""SELECT p.category, p.name, sum(oi.quantity) AS units, sum(oi.quantity * oi.unit_price) AS revenue
FROM {S}.order_items oi
JOIN {S}.orders o   ON o.id = oi.order_id
JOIN {S}.products p ON p.sku = oi.sku
WHERE o.created_at > now() - interval '30 days' AND o.status <> 'cancelled'
GROUP BY 1, 2 ORDER BY revenue DESC LIMIT 10"""},
    {"label": "What runs out first?",
     "sql": f"""-- days of stock left at the pace of the last 14 days
SELECT p.sku, p.name, i.on_hand,
       round(coalesce(sum(oi.quantity), 0) / 14.0, 1) AS sold_per_day,
       round(i.on_hand / nullif(sum(oi.quantity) / 14.0, 0), 1) AS days_left
FROM {S}.inventory i
JOIN {S}.products p ON p.sku = i.sku
LEFT JOIN {S}.order_items oi ON oi.sku = i.sku
     AND oi.order_id IN (SELECT id FROM {S}.orders WHERE created_at > now() - interval '14 days' AND status <> 'cancelled')
GROUP BY p.sku, p.name, i.on_hand
ORDER BY days_left NULLS LAST LIMIT 10"""},
    {"label": "Orders to ship",
     "sql": f"""SELECT o.id, c.name AS customer, c.city, o.total, o.created_at,
       string_agg(oi.quantity || ' x ' || p.name, ', ') AS items
FROM {S}.orders o
JOIN {S}.customers c    ON c.id = o.customer_id
JOIN {S}.order_items oi ON oi.order_id = o.id
JOIN {S}.products p     ON p.sku = oi.sku
WHERE o.status = 'paid'
GROUP BY o.id, c.name, c.city ORDER BY o.created_at LIMIT 20"""},
]
