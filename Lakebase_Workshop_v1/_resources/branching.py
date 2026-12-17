"""Section 4: two coding agents, two branches, one migration to write.

    from branching import run_agents, check_migration, cleanup_branches
"""
from __future__ import annotations

from setup import APP_ROLE, PG_SCHEMA as S, branch_url, create_branch, delete_branch, get_conn, sql, _lock

AGENTS = {
    "agent-restock": {
        "title": "Agent A: restocking",
        "goal": "Flag low stock and track purchase orders to the supplier",
        "ddl": [
            f"ALTER TABLE {S}.inventory ADD COLUMN IF NOT EXISTS reorder_point INT NOT NULL DEFAULT 10",
            f"""CREATE TABLE IF NOT EXISTS {S}.restock_orders (
    id          INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku         TEXT NOT NULL REFERENCES {S}.products(sku),
    quantity    INT NOT NULL CHECK (quantity > 0),
    status      TEXT NOT NULL DEFAULT 'requested' CHECK (status IN ('requested', 'received')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    received_at TIMESTAMPTZ
)""",
            f"-- the shop app reads and writes restock orders\nGRANT SELECT, INSERT, UPDATE ON {S}.restock_orders TO {APP_ROLE}",
        ],
    },
    "agent-returns": {
        "title": "Agent B: returns",
        "goal": "Let customers return an item and get refunded",
        "ddl": [
            f"""CREATE TABLE IF NOT EXISTS {S}.returns (
    id          INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id    INT NOT NULL,
    sku         TEXT NOT NULL,
    quantity    INT NOT NULL CHECK (quantity > 0),
    reason      TEXT NOT NULL CHECK (reason IN ('damaged', 'wrong_item', 'not_needed', 'other')),
    status      TEXT NOT NULL DEFAULT 'requested' CHECK (status IN ('requested', 'refunded')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (order_id, sku) REFERENCES {S}.order_items(order_id, sku)
)""",
            f"ALTER TABLE {S}.orders ADD COLUMN IF NOT EXISTS refunded_total NUMERIC(12,2) NOT NULL DEFAULT 0",
            f"-- the shop app reads and writes returns\nGRANT SELECT, INSERT, UPDATE ON {S}.returns TO {APP_ROLE}",
        ],
    },
}


def run_agent(branch_id: str) -> dict:
    """Create the agent's branch from production *as it is now* and apply its schema change there.

    An existing branch is recreated: a stale branch would show every later change to
    production in the schema diff, and the agent's two changes would drown in it."""
    from setup import scalar, table_exists
    if not table_exists(f"{S}.orders"):
        raise RuntimeError("production has no shop data yet: run Section 1 first")
    if not scalar("SELECT count(*) FROM pg_roles WHERE rolname = %s", (APP_ROLE,)):
        raise RuntimeError(f"role {APP_ROLE} does not exist yet: finish the Section 3 task first")
    delete_branch(branch_id, quiet=True)
    create_branch(branch_id)
    if not table_exists(f"{S}.orders", branch=branch_id):
        raise RuntimeError("the new branch does not contain the shop tables: click Run again")
    for stmt in AGENTS[branch_id]["ddl"]:
        sql(stmt, branch=branch_id)
    return {"branch": branch_id, "url": branch_url(branch_id)}


def run_agents() -> dict:
    return {b: run_agent(b) for b in AGENTS}


# ── Checkpoint: compare production with the expected schema ──────────────────
def _column(table, column, udt, default):
    return f"""SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = '{S}'
        AND table_name = '{table}' AND column_name = '{column}' AND udt_name = '{udt}' AND is_nullable = 'NO'
        AND column_default LIKE '{default}%%')"""


EXPECTED = {
    "column inventory.reorder_point INT NOT NULL DEFAULT 10": _column("inventory", "reorder_point", "int4", "10"),
    "table restock_orders": f"SELECT to_regclass('{S}.restock_orders') IS NOT NULL",
    "restock_orders has a foreign key to products": f"""
        SELECT EXISTS (SELECT 1 FROM pg_constraint WHERE contype = 'f'
        AND conrelid = to_regclass('{S}.restock_orders') AND confrelid = '{S}.products'::regclass)""",
    "table returns": f"SELECT to_regclass('{S}.returns') IS NOT NULL",
    "returns has a 2-column foreign key to order_items": f"""
        SELECT EXISTS (SELECT 1 FROM pg_constraint WHERE contype = 'f' AND cardinality(conkey) = 2
        AND conrelid = to_regclass('{S}.returns') AND confrelid = '{S}.order_items'::regclass)""",
    "column orders.refunded_total NUMERIC NOT NULL DEFAULT 0": _column("orders", "refunded_total", "numeric", "0"),
    f"{APP_ROLE} may read and write restock_orders and returns": f"""
        SELECT bool_and(has_table_privilege('{APP_ROLE}', '{S}.' || t, p))
        FROM unnest(ARRAY['restock_orders', 'returns']) t, unnest(ARRAY['SELECT', 'INSERT', 'UPDATE']) p
        WHERE to_regclass('{S}.' || t) IS NOT NULL HAVING count(*) = 6""",
}
CHECK_HINTS = {  # what to fix when a check fails
    "column inventory.reorder_point INT NOT NULL DEFAULT 10":
        "Agent A's ALTER TABLE ... ADD COLUMN reorder_point is missing, or lost its NOT NULL DEFAULT 10",
    "table restock_orders": "Agent A's CREATE TABLE restock_orders did not run on production (check the branch in the SQL editor)",
    "restock_orders has a foreign key to products": "sku needs REFERENCES shop.products(sku)",
    "table returns": "Agent B's CREATE TABLE returns did not run on production",
    "returns has a 2-column foreign key to order_items":
        "keep FOREIGN KEY (order_id, sku) REFERENCES shop.order_items(order_id, sku): a return must match an order line",
    "column orders.refunded_total NUMERIC NOT NULL DEFAULT 0":
        "Agent B's ALTER TABLE ... ADD COLUMN refunded_total is missing, or lost its NOT NULL DEFAULT 0",
    f"{APP_ROLE} may read and write restock_orders and returns":
        "each agent's migration ends with a GRANT for the table it creates: without it the app can't use the feature",
}


def migration_checks(branch: str = "production") -> list:
    from setup import scalar
    return [(label, bool(scalar(q, branch=branch)), CHECK_HINTS.get(label, "missing in production"))
            for label, q in EXPECTED.items()]


def run_migration(migration_sql: str):
    """Apply the attendee's migration to production in one transaction."""
    body = "\n".join(l for l in migration_sql.splitlines() if not l.strip().startswith("--")).strip()
    if not body:
        from instructor import autopilot
        if autopilot():
            return run_migration(SOLUTION)
        print("Your migration is empty. Write the SQL in the cell above (hints below), then re-run.")
        return
    conn = get_conn()
    with _lock, conn.transaction(), conn.cursor() as cur:  # all or nothing
        cur.execute(migration_sql)
    print("✓ Migration applied to production")


def cleanup_branches():
    for b in AGENTS:
        delete_branch(b)


HINTS = [
    "Each terminal shows its migration in the amber SQL block under <i>Writing migrations/...</i>: that is the SQL "
    "you need. Use its <b>copy</b> button, and scroll up in the terminal if it has already moved past it.",
    "Put both scripts in <b>one</b> transaction: <code>BEGIN;</code> Agent A's SQL, then Agent B's, then "
    "<code>COMMIT;</code>. If any statement fails, nothing is applied, and production never has half a feature.",
    "Run it on the <b>production</b> branch (not an agent branch), in the SQL editor, on the "
    "<b><code>databricks_postgres</code></b> database. <code>relation \"shop.inventory\" does not exist</code> means "
    "the editor is on another branch or database. If it fails, nothing was applied: fix and run it again.",
]

SOLUTION = ";\n".join(AGENTS["agent-restock"]["ddl"] + AGENTS["agent-returns"]["ddl"]) + ";"


# ── Lakebase UI links and the Section 4 gate ─────────────────────────────────
def check_migration() -> bool:
    """Checkpoint 4: is production's schema what both agents built? If so, unlock Section 5."""
    from setup import checkpoint
    from instructor import autopilot
    if autopilot() and not all(c[1] for c in migration_checks()):
        run_migration(SOLUTION)
    return checkpoint("Section 4: both features merged into production", migration_checks,
                      next_step="5. Deploy the app (Section 5 is unlocked)")


def require_migration():
    if not all(c[1] for c in migration_checks()):
        raise RuntimeError("Locked: merge both agents' changes into production first (Section 4 checkpoint).")
    print("✓ Section 4 complete: Section 5 unlocked")
