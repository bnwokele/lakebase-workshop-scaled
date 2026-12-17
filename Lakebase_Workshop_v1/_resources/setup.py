"""Lakebase workshop: configuration, connections and Lakebase primitives.

Every other module in _resources imports from here. In the notebook:

    from setup import *
"""
from __future__ import annotations

import os
import re
import threading
import time
from typing import Optional

import pandas as pd
import psycopg
import requests
from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound
from databricks.sdk.service.postgres import Database, DatabaseDatabaseSpec, Project, ProjectSpec

# ── Configuration ────────────────────────────────────────────────────────────
w = WorkspaceClient()
CURRENT_USER = w.current_user.me().user_name
USER_ID = CURRENT_USER.split("@")[0]   # e.g. labuser18675687_1796004556 on Vocareum
USER_SLUG = re.sub(r"[^a-z0-9]+", "-", USER_ID.lower()).strip("-")
USER_CATALOG = re.sub(r"[^a-z0-9_]+", "_", USER_ID.lower()).strip("_")   # catalog names have no dots: thibaut.gourdel -> thibaut_gourdel
HOST = w.config.host.rstrip("/")

PROJECT_ID = os.environ.get("LBWS_PROJECT_ID") or f"lbws-{USER_SLUG}"[:63]
PROD_BRANCH = "production"
DATABASE = "databricks_postgres"   # the default database: Lakehouse Sync (Section 6) replicates from it
PG_SCHEMA = "shop"                 # the shop's operational tables
APP_ROLE = "shop_app"

# Section 6: where Lakehouse Sync writes the change history in Unity Catalog. The catalog must exist and must not
# use default storage; set it with the job parameter `catalog` or os.environ["LBWS_CATALOG"] before `from setup import *`.
# Default: the attendee's own catalog when there is one (Vocareum provisions a catalog named after the user), else main.
def _default_catalog() -> str:
    for name in dict.fromkeys([USER_ID, USER_CATALOG]):   # as is (Vocareum), then with the dots replaced
        try:
            w.catalogs.get(name)
            return name
        except Exception:
            pass
    return "main"


UC_CATALOG = os.environ.get("LBWS_CATALOG") or _default_catalog()
UC_SCHEMA = os.environ.get("LBWS_UC_SCHEMA") or f"lbws_{USER_SLUG.replace('-', '_')}"[:60]

WORKSHOP_DIR = os.environ.get("LBWS_DIR") or os.getcwd().replace("/Workspace", "", 1)
PROJECT_PATH = f"projects/{PROJECT_ID}"


def branch_path(branch: str = PROD_BRANCH) -> str:
    return f"{PROJECT_PATH}/branches/{branch}"


def endpoint_path(branch: str = PROD_BRANCH) -> str:
    return f"{branch_path(branch)}/endpoints/primary"


def get_spark():
    from pyspark.sql import SparkSession
    return SparkSession.builder.getOrCreate()


# ── REST session usable from widget callbacks ────────────────────────────────
class _CachedAuth(requests.auth.AuthBase):
    """Widget callbacks run outside the notebook command context, where the SDK
    can fail to authenticate. Keep the last good header and fall back to it."""

    def __init__(self):
        self._headers = dict(w.config.authenticate())

    def __call__(self, r):
        try:
            self._headers = dict(w.config.authenticate())
        except Exception:
            pass
        r.headers.update(self._headers)
        return r


session = requests.Session()
session.auth = _CachedAuth()


def api(method: str, path: str, **kwargs):
    r = session.request(method, f"{HOST}{path}", timeout=120, **kwargs)
    if r.status_code >= 300:
        raise RuntimeError(f"{method} {path} -> {r.status_code}: {r.text[:500]}")
    return r.json() if r.text else None


# ── Postgres connections (cached, thread-safe, token refresh) ────────────────
_conns: dict = {}
_lock = threading.RLock()
_TOKEN_TTL = 40 * 60


_endpoints: dict = {}


def branch_endpoint(branch: str) -> str:
    """The read-write endpoint of one of your branches. Branches created in the UI don't always call it `primary`."""
    if branch not in _endpoints:
        eps = (api("GET", f"/api/2.0/postgres/{branch_path(branch)}/endpoints") or {}).get("endpoints", [])
        rw = [e["name"] for e in eps if (e.get("status") or e.get("spec") or {}).get("endpoint_type") == "ENDPOINT_TYPE_READ_WRITE"]
        if not rw:  # still provisioning, or an API-created branch: the default name
            return endpoint_path(branch)
        _endpoints[branch] = rw[0]
    return _endpoints[branch]


def _new_connection(branch: str, dbname: str, project: Optional[str] = None):
    if project not in (None, PROJECT_ID):
        ep = f"projects/{project}/branches/{branch}/endpoints/primary"
    else:
        ep = endpoint_path(branch) if branch == PROD_BRANCH else branch_endpoint(branch)
    host = api("GET", f"/api/2.0/postgres/{ep}")["status"]["hosts"]["host"]
    token = api("POST", "/api/2.0/postgres/credentials", json={"endpoint": ep})["token"]
    return psycopg.connect(host=host, port=5432, dbname=dbname, user=CURRENT_USER,
                           password=token, sslmode="require", autocommit=True, connect_timeout=30)


def get_conn(branch: str = PROD_BRANCH, dbname: str = DATABASE, project: Optional[str] = None):
    """Return a cached autocommit connection, reconnecting when needed."""
    key = (project or PROJECT_ID, branch, dbname)
    with _lock:
        conn, born = _conns.get(key, (None, 0))
        if conn is None or conn.closed or conn.broken or time.time() - born > _TOKEN_TTL:
            if conn is not None and not conn.closed:
                conn.close()
            for attempt in range(5):  # compute may be waking up from scale-to-zero
                try:
                    conn = _new_connection(branch, dbname, project)
                    break
                except psycopg.OperationalError:
                    if attempt == 4:
                        raise
                    time.sleep(3 * (attempt + 1))
            _conns[key] = (conn, time.time())
        return conn


def close_connections(branch: Optional[str] = None):
    with _lock:
        for key in list(_conns):
            if branch is None or key[1] == branch:
                conn, _ = _conns.pop(key)
                if not conn.closed:
                    conn.close()


def sql(statement: str, params=None, branch: str = PROD_BRANCH, dbname: str = DATABASE,
        project: Optional[str] = None) -> pd.DataFrame:
    """Run a statement on Lakebase (your project, or `project`). Returns a DataFrame (empty for DDL/DML)."""
    with _lock:
        for attempt in range(2):
            conn = get_conn(branch, dbname, project)
            try:
                with conn.cursor() as cur:
                    cur.execute(statement, params)
                    if cur.description is None:
                        return pd.DataFrame()
                    cols = [c.name for c in cur.description]
                    return pd.DataFrame(cur.fetchall(), columns=cols)
            except psycopg.OperationalError:
                close_connections(branch)
                if attempt:
                    raise


def scalar(statement: str, params=None, **kw):
    df = sql(statement, params, **kw)
    return None if df.empty else df.iat[0, 0]


def table_exists(table: str, branch: str = PROD_BRANCH) -> bool:
    return bool(scalar("SELECT to_regclass(%s) IS NOT NULL", (table,), branch=branch))


# ── Project, database, schema ────────────────────────────────────────────────
def ensure_project():
    """Create (or reuse) the Lakebase project, then the `shop` schema in databricks_postgres."""
    proj = ensure_project_resource()
    ensure_database()
    return proj


def ensure_project_resource():
    """Create, restore or reuse the Lakebase project (with its production branch and read-write endpoint)."""
    try:
        proj = w.postgres.get_project(name=PROJECT_PATH)
        if proj.delete_time:  # soft-deleted by a previous cleanup: bring it back
            w.postgres.undelete_project(name=PROJECT_PATH).wait()
            print(f"✓ Project {PROJECT_ID} restored (it had been deleted)")
        else:
            print(f"✓ Project {PROJECT_ID} already exists")
    except NotFound:  # only create on a real 404: a transient API or auth error must not look like "missing"
        print(f"Creating project {PROJECT_ID} (a few seconds)...")
        proj = w.postgres.create_project(
            project=Project(spec=ProjectSpec(display_name=PROJECT_ID, pg_version=17)),
            project_id=PROJECT_ID,
        ).wait()
        print(f"✓ Project created with a `{PROD_BRANCH}` branch and a read-write endpoint")
    return proj


def ensure_database():
    """Make sure databricks_postgres exists, connect to it as yourself and create the `shop` schema."""
    dbs = [d.status.postgres_database for d in w.postgres.list_databases(parent=branch_path())]
    if DATABASE not in dbs:
        owner = next(r.name for r in w.postgres.list_roles(parent=branch_path())
                     if r.status and r.status.postgres_role == CURRENT_USER)
        w.postgres.create_database(
            parent=branch_path(),
            database=Database(spec=DatabaseDatabaseSpec(role=owner, postgres_database=DATABASE)),
            database_id=DATABASE.replace("_", "-"),
        ).wait()
        print(f"✓ Database {DATABASE} created")
    sql(f"CREATE SCHEMA IF NOT EXISTS {PG_SCHEMA}")
    print(f"✓ Connected to {DATABASE} as {CURRENT_USER}")
    print(f"  Lakebase UI: {project_url()}")


def api_list(path: str, key: str) -> list:
    """GET every page of a REST list (REST, not the SDK: this runs from widget buttons too). [] on a 404."""
    out, token = [], None
    while True:
        r = session.get(f"{HOST}{path}", params={"page_token": token} if token else None, timeout=60)
        if r.status_code == 404:
            return out
        if r.status_code >= 300:
            raise RuntimeError(f"GET {path} -> {r.status_code}: {r.text[:300]}")
        j = r.json() if r.text else {}
        out += j.get(key, [])
        token = j.get("next_page_token")
        if not token:
            return out


def database_resource() -> str:
    """Resource name of the databricks_postgres database (projects/.../databases/...)."""
    return next(d["name"] for d in api_list(f"/api/2.0/postgres/{branch_path()}/databases", "databases")
                if (d.get("status") or {}).get("postgres_database") == DATABASE)


def _get(path: str):
    """GET a Lakebase resource over REST, None if it does not exist."""
    r = session.get(f"{HOST}/api/2.0/postgres/{path}", timeout=60)
    if r.status_code == 404:
        return None
    if r.status_code >= 300:
        raise RuntimeError(f"GET {path} -> {r.status_code}: {r.text[:300]}")
    return r.json()


def _wait(op: dict, timeout: int = 300) -> dict:
    t0 = time.time()
    while not op.get("done"):
        if time.time() - t0 > timeout:
            raise TimeoutError(f"{op['name']} still running")
        time.sleep(1)
        op = api("GET", f"/api/2.0/postgres/{op['name']}")
    if "error" in op:
        raise RuntimeError(op["error"])
    return op.get("response", {})


# REST rather than the SDK below: these run from widget callbacks too.
def project_uid() -> str:
    return _get(PROJECT_PATH)["uid"]


def project_url() -> str:
    return f"{HOST}/lakebase/projects/{project_uid()}"


def branch_url(branch: str) -> str:
    return f"{project_url()}/branches/{_get(branch_path(branch))['uid']}"


# ── Roles ────────────────────────────────────────────────────────────────────
# The attendee creates shop_app in Section 3 (app_role.py checks it). Nothing in the workshop grants it rights
# behind their back: Section 4's migrations grant on the tables they create, Section 5 only adds the app's identity.


# ── Branches ─────────────────────────────────────────────────────────────────
def create_branch(branch_id: str, ttl_hours: int = 24) -> str:
    """Branch production at its current WAL position, so writes from a second ago are included
    (without an explicit LSN the branch point can lag production by ~20s)."""
    if _get(branch_path(branch_id)) is None:
        lsn = scalar("SELECT pg_current_wal_lsn()::text")
        _wait(api("POST", f"/api/2.0/postgres/{PROJECT_PATH}/branches", params={"branch_id": branch_id},
                  json={"spec": {"source_branch": branch_path(), "source_branch_lsn": lsn,
                                 "ttl": f"{ttl_hours * 3600}s"}}))
    return branch_path(branch_id)


def delete_branch(branch_id: str, quiet: bool = False):
    close_connections(branch_id)
    if _get(branch_path(branch_id)) is None:
        quiet or print(f"✓ Branch {branch_id} already gone")
        return
    op = api("DELETE", f"/api/2.0/postgres/{branch_path(branch_id)}")
    if op and op.get("name"):
        _wait(op)
    quiet or print(f"✓ Deleted branch {branch_id}")


# ── Checkpoints ──────────────────────────────────────────────────────────────
def checkpoint(title: str, checks, next_step: str = "") -> bool:
    """Show a checkpoint. checks: a list of (label, passed, hint_if_failed), or a function returning that list
    (then the widget's Check again button runs it again). Returns whether every check passed."""
    get = checks if callable(checks) else None
    rows = get() if get else checks
    ok = all(c[1] for c in rows)
    try:
        from IPython.display import display
        from widgets import CheckpointWidget
        display(CheckpointWidget(title, rows, get_checks=get, next_step=next_step))
    except Exception:
        pass  # no widget front end: the text below is enough
    # plain text as well, for job runs and logs: the result and what is still open
    print(f"{'PASS' if ok else 'NOT YET'}  {title}  ({sum(bool(c[1]) for c in rows)}/{len(rows)})")
    for label, passed, *hint in rows:
        if not passed:
            print(f"  [ ] {label}" + (f"  ->  {hint[0]}" if hint and hint[0] else ""))
    return ok


def print_config():
    print(f"Lakebase project : {PROJECT_ID}")
    print(f"Database/schema  : {DATABASE}.{PG_SCHEMA}")
    print(f"Analytics (UC)   : {UC_CATALOG}.{UC_SCHEMA}")
    print(f"User             : {CURRENT_USER}")
