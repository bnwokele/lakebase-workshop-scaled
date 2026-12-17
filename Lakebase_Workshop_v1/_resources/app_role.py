"""Section 3 task: the attendee writes the SQL that creates the least-privilege role `shop_app`.

    from app_role import run_script, steps, role_checks, reset_role, solve
"""
from __future__ import annotations

from setup import APP_ROLE as R, PG_SCHEMA as S, get_conn, scalar, sql, _lock

TABLES = ["customers", "products", "inventory", "orders", "order_items"]
PRIVS = ["SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE"]
WRITES = {("orders", "INSERT"): "take orders", ("orders", "UPDATE"): "move them through fulfilment",
          ("order_items", "INSERT"): "record what was ordered", ("inventory", "UPDATE"): "take and restore stock"}


def wanted(table: str, priv: str) -> bool:
    """The spec: read every table, write only what the app needs."""
    return priv == "SELECT" or (table, priv) in WRITES


SOLUTION = f"""CREATE ROLE {R} NOLOGIN;
GRANT USAGE ON SCHEMA {S} TO {R};
GRANT SELECT ON ALL TABLES IN SCHEMA {S} TO {R};
GRANT INSERT, UPDATE ON {S}.orders TO {R};
GRANT INSERT ON {S}.order_items TO {R};
GRANT UPDATE ON {S}.inventory TO {R};"""

STARTER = f"""-- Create the role the app will run as, {R}, and give it exactly what the spec above allows.
-- Run executes the whole script on production as you, in one transaction: all or nothing.
-- The grid below shows what {R} can do after each run. Green: as specified. Red: fix it.

"""

# ── Running the attendee's script ────────────────────────────────────────────
def split_sql(script: str) -> list:
    """Split on semicolons outside quotes, comments and $$ blocks."""
    out, cur, i, n = [], [], 0, len(script)
    quote = None
    while i < n:
        ch, two = script[i], script[i:i + 2]
        if quote is None:
            if two == "--":
                j = script.find("\n", i)
                i = n if j < 0 else j
                continue
            if two == "$$" or ch in "'\"":
                quote = "$$" if two == "$$" else ch
                cur.append(quote)
                i += len(quote)
                continue
            if ch == ";":
                if "".join(cur).strip():
                    out.append("".join(cur).strip())
                cur = []
                i += 1
                continue
        elif script.startswith(quote, i):
            cur.append(quote)
            i += len(quote)
            quote = None
            continue
        cur.append(ch)
        i += 1
    if "".join(cur).strip():
        out.append("".join(cur).strip())
    return out


class _Failed(Exception):
    pass


def run_script(script: str) -> list:
    """Run every statement in one transaction. Returns [{sql, status, message}]; on error nothing is applied."""
    stmts = split_sql(script)
    results = [{"sql": s, "status": "not run", "message": ""} for s in stmts]
    if not stmts:
        return results
    conn = get_conn()
    try:
        with _lock, conn.transaction(), conn.cursor() as cur:
            for r in results:
                try:
                    cur.execute(r["sql"])
                    r.update(status="ok", message=cur.statusmessage or "")
                except Exception as e:
                    r.update(status="error", message=str(e).splitlines()[0])
                    raise _Failed()
    except _Failed:
        for r in results:
            if r["status"] == "ok":
                r.update(status="rolled back", message="undone: the transaction failed")
    return results


def reset_role():
    """Take every right back from the role and drop it, so the attendee can start over."""
    if not role_exists():
        return
    sql(f"""REVOKE ALL ON ALL TABLES IN SCHEMA {S} FROM {R};
            REVOKE ALL ON ALL SEQUENCES IN SCHEMA {S} FROM {R};
            REVOKE ALL ON SCHEMA {S} FROM {R};
            ALTER DEFAULT PRIVILEGES IN SCHEMA {S} REVOKE ALL ON TABLES FROM {R};
            ALTER DEFAULT PRIVILEGES IN SCHEMA {S} REVOKE ALL ON SEQUENCES FROM {R};
            DROP ROLE {R}""")


# ── What the role can do ─────────────────────────────────────────────────────
def role_exists() -> bool:
    return bool(scalar("SELECT count(*) FROM pg_roles WHERE rolname = %s", (R,)))


def rights() -> dict:
    """The role's actual privileges next to the spec, for the grid and the checkpoint."""
    exists = role_exists()
    out = {"role": R, "exists": exists, "can_login": False, "schema_usage": False, "tables": []}
    if not exists:
        out["tables"] = [{"table": t, "privs": {p: {"have": False, "want": wanted(t, p)} for p in PRIVS}} for t in TABLES]
        return out
    out["can_login"] = bool(scalar("SELECT rolcanlogin FROM pg_roles WHERE rolname = %s", (R,)))
    out["schema_usage"] = bool(scalar("SELECT has_schema_privilege(%s, %s, 'USAGE')", (R, S)))
    cols = ", ".join(f"has_table_privilege(%(r)s, %(s)s || '.' || t, '{p}') AS \"{p}\"" for p in PRIVS)
    df = sql(f"SELECT t, {cols} FROM unnest(%(t)s::text[]) AS t", {"r": R, "s": S, "t": TABLES})
    for row in df.itertuples(index=False):
        d = row._asdict()
        out["tables"].append({"table": d["t"], "privs": {p: {"have": bool(d[p]), "want": wanted(d["t"], p)} for p in PRIVS}})
    return out


STEPS = [  # (label, the SQL it takes): what shop_app needs, in the order you would write it
    (f"Create the role {R}, as a group that can't log in", f"CREATE ROLE {R} NOLOGIN"),
    (f"Let it enter the schema {S}", f"GRANT USAGE ON SCHEMA {S}"),
    ("Let it read every table", "GRANT SELECT"),
    ("Let it take orders and move them through fulfilment", f"INSERT, UPDATE on {S}.orders"),
    ("Let it record what was ordered", f"INSERT on {S}.order_items"),
    ("Let it take and restore stock", f"UPDATE on {S}.inventory"),
]


def steps(r: dict = None) -> dict:
    """The spec as a checklist, next to what the role can actually do: {steps: [...], extra: [...]}."""
    r = r or rights()
    have = {t["table"]: {p: v["have"] for p, v in t["privs"].items()} for t in r["tables"]}
    unread = [t for t in TABLES if not have[t]["SELECT"]]
    done = [r["exists"] and not r["can_login"], r["schema_usage"], r["exists"] and not unread,
            have["orders"]["INSERT"] and have["orders"]["UPDATE"], have["order_items"]["INSERT"], have["inventory"]["UPDATE"]]
    notes = ["it can log in: add NOLOGIN" if r["exists"] and r["can_login"] else "", "",
             f"not yet: {', '.join(unread)}" if r["exists"] and 0 < len(unread) < len(TABLES) else "", "", "", ""]
    extra = []  # grouped by privilege, worst first: "DELETE on every table", "UPDATE on products, customers"
    for p in ["DELETE", "TRUNCATE", "UPDATE", "INSERT", "SELECT"]:
        on = [t for t in TABLES if have[t][p] and not wanted(t, p)]
        if on:
            extra.append(f"{p} on " + ("every table" if len(on) == len(TABLES) else ", ".join(on)))
    out = [{"label": l, "code": c, "ok": bool(d), "note": n} for (l, c), d, n in zip(STEPS, done, notes)]
    if r["exists"] and r["can_login"]:
        out[0]["code"] = f"ALTER ROLE {R} NOLOGIN"
    return {"steps": out, "extra": extra, "exists": r["exists"]}


def role_checks() -> list:
    """Checkpoint: (label, passed, hint) for every step of the spec, plus "nothing more"."""
    st = steps()
    checks = [(x["label"] + (f" ({x['note']})" if x["note"] else ""), x["ok"], x["code"])
              for x in st["steps"]]
    extra = st["extra"]
    checks.append(("Nothing more: no price change, no delete, no truncate" + (f" (it also has: {'; '.join(extra)})" if extra else ""),
                   st["exists"] and not extra,
                   "REVOKE the extra privileges, or Reset role and start again" if st["exists"] else "create the role first"))
    return checks


def solve():
    """Instructor / autopilot: apply the reference solution."""
    reset_role()
    run_script(SOLUTION)
