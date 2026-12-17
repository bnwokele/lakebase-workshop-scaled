"""Section 6: Lakehouse Sync (Lakebase change data feed) from Postgres schema `shop` into Unity Catalog.

Every insert, update and delete on a `shop` table lands in a Delta table `lb_<table>_history` in Unity Catalog,
with the change type and its position in the Postgres log. No pipeline, no job: Lakebase runs it.

    from lakehouse_sync import use_catalog, start_sync, sync_status, create_current_views, measure_freshness, hist, cur
"""
from __future__ import annotations

import time

import pandas as pd
from databricks.sdk.errors import NotFound
from databricks.sdk.service.postgres import CdfConfig

import setup as _cfg
from setup import CURRENT_USER, PG_SCHEMA as S, database_resource, get_spark, scalar, sql, w

CDF_CONFIG_ID = "shop_sync"   # must match [a-z][a-z0-9_]{0,62}: no hyphens
SUPPORTED = ("bool", "int2", "int4", "int8", "text", "varchar", "bpchar", "jsonb", "numeric", "date",
             "timestamp", "timestamptz", "real", "float4", "float8")


def use_catalog(catalog: str | None = None):
    """Write the change history to this Unity Catalog catalog (one where you can create a schema).
    Without an argument: keep the default (your own catalog if you have one, e.g. on Vocareum, else main)."""
    import os
    catalog = catalog or _cfg.UC_CATALOG
    _cfg.UC_CATALOG = catalog
    os.environ["LBWS_CATALOG"] = catalog
    cfg = _config()
    if cfg is not None and cfg.catalog != catalog:
        print(f"Note: Lakehouse Sync is already on, writing to {cfg.catalog}.{cfg.schema}: that is where the history is.")
        _cfg.UC_CATALOG, _cfg.UC_SCHEMA = cfg.catalog, cfg.schema


def _target():
    """(catalog, schema) of the history: the running sync's if there is one, else the configured one."""
    cfg = _config()
    return (cfg.catalog, cfg.schema) if cfg is not None else (_cfg.UC_CATALOG, _cfg.UC_SCHEMA)


def hist(table: str) -> str:
    """The change history of a shop table, in Unity Catalog."""
    c, sch = _target()
    return f"`{c}`.`{sch}`.`lb_{table}_history`"


def cur(table: str) -> str:
    """The current state of a shop table, rebuilt from its history (see create_current_views)."""
    c, sch = _target()
    return f"`{c}`.`{sch}`.`{table}_current`"


def _catalog_suggestions() -> str:
    try:
        # Owned by you, or named after you: Vocareum's per-user catalog is owned by a service principal.
        mine = sorted(c.name for c in w.catalogs.list()
                      if (c.owner == CURRENT_USER or c.name in (_cfg.USER_ID, _cfg.USER_CATALOG))
                      and str(c.catalog_type or "").endswith("MANAGED_CATALOG"))
    except Exception:
        mine = []
    example = mine[0] if mine else "your_catalog"   # a real name: "<catalog>" would be swallowed as an HTML tag in the output
    return ((f"Catalogs you can use: {', '.join(mine)}. " if mine else "") +
            "Use a catalog where you have USE CATALOG and CREATE SCHEMA, not on default storage: add "
            f"use_catalog(\"{example}\") at the top of this cell, then run it again.")


def shop_tables() -> list:
    return sql("SELECT tablename FROM pg_tables WHERE schemaname = %s ORDER BY 1", (S,))["tablename"].tolist()


def _prepare_postgres():
    """Lakehouse Sync needs the full old row on updates and deletes (REPLICA IDENTITY FULL) and supported types."""
    bad = sql("""SELECT c.table_name, c.column_name, c.udt_name FROM information_schema.columns c
                  JOIN pg_type t ON t.typname = c.udt_name
                  WHERE c.table_schema = %s AND NOT (c.udt_name = ANY(%s) OR t.typcategory = 'E')""", (S, list(SUPPORTED)))
    if len(bad):
        raise RuntimeError(f"Lakehouse Sync cannot replicate these columns:\n{bad.to_string(index=False)}")
    tables = shop_tables()
    sql(";\n".join(f"ALTER TABLE {S}.{t} REPLICA IDENTITY FULL" for t in tables))
    print(f"✓ REPLICA IDENTITY FULL on {len(tables)} tables: {', '.join(tables)}")
    return tables


def _ensure_uc_schema():
    cat, sch = _cfg.UC_CATALOG, _cfg.UC_SCHEMA
    try:
        w.catalogs.get(cat)
    except NotFound:
        raise RuntimeError(f"Catalog {cat} does not exist. {_catalog_suggestions()}") from None
    try:
        w.schemas.get(f"{cat}.{sch}")
    except NotFound:
        try:
            w.schemas.create(name=sch, catalog_name=cat, comment="Lakebase workshop: shop change history")
        except Exception as e:
            raise RuntimeError(f"Can't create schema {cat}.{sch}: {str(e).splitlines()[0][:160]}\n"
                               f"{_catalog_suggestions()}") from None
    print(f"✓ Unity Catalog schema {cat}.{sch}")


_cfg_cache = {"at": 0.0, "cfg": None}


def _config(max_age: float = 30):
    """The CDF config of schema `shop` (cached a few seconds: hist() and cur() call this for every query)."""
    if time.time() - _cfg_cache["at"] < max_age and _cfg_cache["cfg"] is not None:
        return _cfg_cache["cfg"]
    # REST, not the SDK: the checkpoint's Check again button runs this outside the notebook command context
    from types import SimpleNamespace
    from setup import api_list
    c = next((c for c in api_list(f"/api/2.0/postgres/{database_resource()}/cdf-configs", "cdf_configs")
              if c.get("postgres_schema") == S), None)
    cfg = SimpleNamespace(name=c["name"], catalog=c.get("catalog"), schema=c.get("schema"), postgres_schema=S) if c else None
    _cfg_cache.update(at=time.time(), cfg=cfg)
    return cfg


def sync_status() -> pd.DataFrame:
    cfg = _config()
    if cfg is None:
        return pd.DataFrame(columns=["postgres_table", "state", "uc_table", "last_sync_time", "detail"])
    from setup import api_list
    rows = api_list(f"/api/2.0/postgres/{cfg.name}/cdf-statuses", "cdf_statuses")
    return pd.DataFrame([{"postgres_table": r.get("postgres_table"), "state": str(r.get("state") or "").replace("CDF_STATE_", ""),
                          "uc_table": r.get("uc_table"), "last_sync_time": r.get("last_sync_time"), "detail": r.get("status_detail") or ""}
                         for r in rows]).sort_values("postgres_table") if rows else \
        pd.DataFrame(columns=["postgres_table", "state", "uc_table", "last_sync_time", "detail"])


def start_sync(timeout: int = 900) -> pd.DataFrame:
    """Turn on Lakehouse Sync for schema `shop` and wait until every table streams."""
    tables = _prepare_postgres()
    _ensure_uc_schema()
    cfg = _config(max_age=0)
    if cfg is None:
        cat, sch = _cfg.UC_CATALOG, _cfg.UC_SCHEMA
        print(f"Starting Lakehouse Sync: {S} -> {cat}.{sch} ...")
        try:
            w.postgres.create_cdf_config(
                parent=database_resource(),
                cdf_config=CdfConfig(catalog=cat, schema=sch, postgres_schema=S),
                cdf_config_id=CDF_CONFIG_ID).wait()
        except Exception as e:
            msg = str(e).splitlines()[0][:300]
            about_catalog = any(k in msg.lower() for k in ("storage", "catalog", "schema", "permission"))
            raise RuntimeError(f"Lakehouse Sync could not start: {msg}" + (
                f"\nIf the catalog uses default storage, pick another one. {_catalog_suggestions()}" if about_catalog else "")) from None
    else:
        print(f"✓ Lakehouse Sync already on: {S} -> {cfg.catalog}.{cfg.schema}")
    t0 = time.time()
    while True:
        st = sync_status()
        streaming = set(st.loc[st.state == "STREAMING", "postgres_table"].str.split(".").str[-1])
        skipped = st[st.state.isin(["SKIPPED", "TERMINATED"])]
        if len(skipped):
            raise RuntimeError(f"Some tables are not syncing:\n{skipped.to_string(index=False)}")
        if set(tables) <= streaming:
            print(f"✓ {len(streaming)} tables streaming to {'.'.join(_target())} (after {time.time() - t0:.0f}s)")
            return st
        if time.time() - t0 > timeout:
            print("Still snapshotting: re-run this cell in a minute.")
            return st
        time.sleep(10)


# ── Querying the history ─────────────────────────────────────────────────────
def _primary_keys() -> dict:
    df = sql("""SELECT c.relname AS t, a.attname AS col FROM pg_index i
                JOIN pg_class c ON c.oid = i.indrelid JOIN pg_namespace n ON n.oid = c.relnamespace
                JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum = ANY(i.indkey)
                WHERE i.indisprimary AND n.nspname = %s ORDER BY 1, a.attnum""", (S,))
    return df.groupby("t")["col"].apply(list).to_dict()


def create_current_views():
    """One view per table: the latest version of each row (by primary key), deleted rows excluded."""
    spark = get_spark()
    for t, pk in _primary_keys().items():
        spark.sql(f"""CREATE OR REPLACE VIEW {cur(t)} AS
            SELECT * EXCEPT (_pg_change_type, _pg_lsn, _pg_xid, _timestamp, _sort_by, _rn) FROM (
              SELECT *, row_number() OVER (PARTITION BY {', '.join(pk)} ORDER BY _sort_by DESC) AS _rn
              FROM {hist(t)} WHERE _pg_change_type IN ('insert', 'update_postimage', 'delete'))
            WHERE _rn = 1 AND _pg_change_type <> 'delete'""")
    print(f"✓ Views {'.'.join(_target())}.<table>_current for: {', '.join(sorted(_primary_keys()))}")


def measure_freshness(timeout: int = 300) -> float:
    """Place one order in Postgres and time how long until it shows up in Unity Catalog."""
    from shop import place_order
    sku = scalar(f"SELECT sku FROM {S}.inventory ORDER BY on_hand DESC LIMIT 1")
    oid = place_order(1, {sku: 1})
    t0 = time.time()
    spark = get_spark()
    while time.time() - t0 < timeout:
        if spark.sql(f"SELECT count(*) AS n FROM {hist('orders')} WHERE id = {oid}").first().n:
            s = time.time() - t0
            print(f"✓ Order {oid} written in Postgres, queryable in Unity Catalog {s:.0f}s later")
            return s
        time.sleep(2)
    print(f"Order {oid} not in {hist('orders')} after {timeout}s: check sync_status()")
    return float("inf")


def history_counts() -> pd.DataFrame:
    spark = get_spark()
    q = " UNION ALL ".join(f"SELECT '{t}' AS table, _pg_change_type AS change, count(*) AS n FROM {hist(t)} GROUP BY 2"
                           for t in shop_tables())
    return spark.sql(q).toPandas().pivot_table(index="table", columns="change", values="n", fill_value=0)


def sync_checks() -> list:
    st = sync_status()
    tables = shop_tables()
    streaming = set(st.loc[st.state == "STREAMING", "postgres_table"].str.split(".").str[-1]) if len(st) else set()
    try:
        updates = int(get_spark().sql(f"SELECT count(*) AS n FROM {hist('orders')} "
                                      f"WHERE _pg_change_type = 'update_postimage'").first().n)
    except Exception as e:
        if "TABLE_OR_VIEW_NOT_FOUND" not in str(e) and "not found" not in str(e).lower():
            raise  # a real error, not "no history yet": say so instead of reporting 0 updates
        updates = 0
    return [(f"{len(streaming & set(tables))}/{len(tables)} shop tables streaming", set(tables) <= streaming, "run start_sync()"),
            (f"order updates captured in the history: {updates}", updates > 0, "start the traffic and wait a minute")]


def stop_sync():
    """Delete the CDF config (the history tables stay in Unity Catalog). Returns (catalog, schema) it wrote to."""
    cfg = _config(max_age=0)
    if cfg is not None:
        w.postgres.delete_cdf_config(name=cfg.name).wait()
        _cfg_cache.update(at=0.0, cfg=None)
        print(f"✓ Lakehouse Sync stopped ({cfg.name})")
        return cfg.catalog, cfg.schema
    return None
