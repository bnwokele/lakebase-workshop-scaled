"""Delete everything the workshop created for you, so the setup can start again from scratch.

Used by the cleanup notebook and by the roadmap's Reset button. REST only (setup.api), because the button runs it from
a widget callback, where the SDK can fail to authenticate.

    from reset import reset_all
    reset_all(purge=True)
"""
from __future__ import annotations

import base64
import sys
import time

import setup as _cfg
from setup import PROJECT_ID, PROJECT_PATH, WORKSHOP_DIR, _get, _wait, api, branch_path

APP_YAML_TEMPLATE = """command: ["python", "app.py"]
env:
  - name: LAKEBASE_ENDPOINT
    value: "projects/<project>/branches/production/endpoints/primary"   # written by deploy_app()
  - name: LAKEBASE_DATABASE
    value: "databricks_postgres"
  - name: PG_SCHEMA
    value: "shop"
"""


def _gone(msg: str) -> bool:
    m = msg.lower()
    return "-> 404" in m or "not found" in m or "does not exist" in m or "not_found" in m


def _sync_config():
    """The project's CDF config for schema `shop` (dict) or None."""
    dbs = (api("GET", f"/api/2.0/postgres/{branch_path()}/databases") or {}).get("databases", [])
    db = next((d["name"] for d in dbs if (d.get("status") or {}).get("postgres_database") == _cfg.DATABASE), None)
    if db is None:
        return None
    cfgs = (api("GET", f"/api/2.0/postgres/{db}/cdf-configs") or {}).get("cdf_configs", [])
    return next((c for c in cfgs if c.get("postgres_schema") == _cfg.PG_SCHEMA), None)


def _clear_session_state():
    """Forget connections and caches that point at the deleted resources (modules stay loaded)."""
    _cfg.close_connections()
    _cfg._endpoints.clear()
    if "lakehouse_sync" in sys.modules:
        sys.modules["lakehouse_sync"]._cfg_cache.update(at=0.0, cfg=None)
    if "drill" in sys.modules:
        sys.modules["drill"]._key_cache.clear()


def reset_all(purge: bool = True, keep_project: bool = False, log=print) -> bool:
    """Delete the app, the drill answer key, Lakehouse Sync, the Unity Catalog schema and the Lakebase project.

    purge=True deletes the project permanently, so the next setup starts from an empty project (a soft-deleted
    project is restored by the setup, data included). Returns True if everything is gone.
    """
    ok = True

    def step(label, fn):
        nonlocal ok
        try:
            fn()
            log(f"✓ {label}")
            return True
        except Exception as e:
            msg = str(e).splitlines()[0][:200]
            if _gone(msg):
                log(f"✓ {label} (already gone)")
                return True
            log(f"✗ {label}: {msg}")
            ok = False
            return False

    if "traffic" in sys.modules:  # Section 6's simulated shoppers write to the project: stop them first
        t = sys.modules["traffic"]
        if t._state.get("thread") is not None and t._state["thread"].is_alive():
            t._state["stop"].set()
            t._state["thread"].join(timeout=10)
            log("✓ store traffic stopped")

    from app_deploy import APP_NAME
    step(f"app {APP_NAME}", lambda: api("DELETE", f"/api/2.0/apps/{APP_NAME}"))
    key_path = f"{WORKSHOP_DIR}/_resources/.drill_key.json"
    step("incident drill answer key", lambda: api("POST", "/api/2.0/workspace/delete", json={"path": key_path}))

    proj = _get(PROJECT_PATH)
    target = [_cfg.UC_CATALOG, _cfg.UC_SCHEMA]
    if proj is not None and not proj.get("delete_time"):  # the sync config lives in the project: stop it first
        def stop_sync():
            cfg = _sync_config()
            if cfg is not None:
                target[:] = [cfg.get("catalog") or target[0], cfg.get("schema") or target[1]]
                op = api("DELETE", f"/api/2.0/postgres/{cfg['name']}")
                if op and op.get("name"):
                    _wait(op)
        step("Lakehouse Sync", stop_sync)
    step(f"Unity Catalog schema {target[0]}.{target[1]} (change history and views)",
         lambda: api("DELETE", f"/api/2.1/unity-catalog/schemas/{target[0]}.{target[1]}", params={"force": "true"}))

    if keep_project:
        log(f"- Lakebase project {PROJECT_ID} kept")
    elif proj is None:
        log(f"✓ Lakebase project {PROJECT_ID} (already gone)")
    elif proj.get("delete_time") and not purge:
        log(f"✓ Lakebase project {PROJECT_ID} (already deleted, recoverable until {proj.get('purge_time')})")
    else:
        def delete_project():
            op = api("DELETE", f"/api/2.0/postgres/{PROJECT_PATH}", params={"purge": "true"} if purge else None)
            if op and op.get("name"):
                _wait(op, timeout=600)
        label = f"Lakebase project {PROJECT_ID} ({'purged' if purge else 'soft-deleted'})"
        before = ok
        for attempt in range(6):  # right after the sync stops, the project can still be busy
            if step(label, delete_project):
                ok = before   # an earlier failed attempt doesn't count once it went through
                break
            if attempt < 5:
                log("  retrying in 20 s...")
                time.sleep(20)
        if purge:  # wait until the project id is free again, so the next setup can create it
            t0 = time.time()
            while _get(PROJECT_PATH) is not None and time.time() - t0 < 180:
                time.sleep(5)
        proj = _get(PROJECT_PATH)
        if proj is None:
            log(f"Project {PROJECT_ID}: permanently deleted")
        elif proj.get("delete_time"):
            log(f"Project {PROJECT_ID}: deleted, recoverable until {proj.get('purge_time')}"
                + ("" if purge else " (purge it to start the next run from an empty project)"))
        else:
            log(f"Project {PROJECT_ID}: STILL EXISTS, see the error above")
            ok = False

    if not keep_project:  # app.yaml was rewritten with your project's endpoint by deploy_app()
        app_yaml = f"{WORKSHOP_DIR}/_resources/app/app.yaml"
        step("app.yaml back to its template", lambda: api("POST", "/api/2.0/workspace/import", json={
            "path": app_yaml, "format": "RAW", "overwrite": True,
            "content": base64.b64encode(APP_YAML_TEMPLATE.encode()).decode()}))
    _clear_session_state()
    return ok
