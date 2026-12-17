"""Section 5: deploy the shop operations app as a Databricks App running as shop_app."""
from __future__ import annotations

from databricks.sdk.service.apps import App, AppDeployment, AppResource, AppResourcePostgres, AppResourcePostgresPostgresPermission
from databricks.sdk.errors import NotFound
from databricks.sdk.service.postgres import Role, RoleIdentityType, RoleRoleSpec

from setup import (APP_ROLE, DATABASE, PG_SCHEMA, USER_SLUG, WORKSHOP_DIR,
                   branch_path, database_resource, endpoint_path, scalar, sql, w)

APP_NAME = f"shop-ops-{USER_SLUG}"[:30].rstrip("-")
APP_DIR = f"{WORKSHOP_DIR}/_resources/app"

APP_YAML = """command: ["python", "app.py"]
env:
  - name: LAKEBASE_ENDPOINT
    value: "{endpoint}"
  - name: LAKEBASE_DATABASE
    value: "{database}"
  - name: PG_SCHEMA
    value: "{schema}"
"""


def _write_app_yaml():
    """app.yaml with your project's values."""
    import base64
    from databricks.sdk.service.workspace import ImportFormat
    content = APP_YAML.format(endpoint=endpoint_path(), database=DATABASE, schema=PG_SCHEMA)
    w.workspace.import_(path=f"{APP_DIR}/app.yaml", content=base64.b64encode(content.encode()).decode(),
                        format=ImportFormat.RAW, overwrite=True)


def create_app() -> App:
    """Create the app with one resource: your Lakebase database."""
    try:
        app = w.apps.get(APP_NAME)
        print(f"✓ App {APP_NAME} already exists")
    except NotFound:
        print(f"Creating app {APP_NAME} (2-4 min, it provisions compute)...")
        app = w.apps.create_and_wait(app=App(
            name=APP_NAME, description="Lakebase workshop: shop operations",
            resources=[AppResource(name="lakebase", postgres=AppResourcePostgres(
                branch=branch_path(), database=database_resource(),
                permission=AppResourcePostgresPostgresPermission.CAN_CONNECT_AND_CREATE))]))
    return app


def grant_app_role(app: App):
    """The app's service principal gets a Postgres role; make it a member of support_agent_app."""
    sp = app.service_principal_client_id
    if not scalar("SELECT count(*) FROM pg_roles WHERE rolname = %s", (sp,)):
        try:
            w.postgres.create_role(parent=branch_path(), role_id=f"app-{USER_SLUG}"[:63],
                                   role=Role(spec=RoleRoleSpec(postgres_role=sp,
                                                               identity_type=RoleIdentityType.SERVICE_PRINCIPAL))).wait()
        except Exception as e:
            if "exist" not in str(e).lower():
                raise
    sql(f'GRANT {APP_ROLE} TO "{sp}"')  # the app gets exactly the rights you gave shop_app, nothing more
    print(f"✓ Service principal {sp} is a member of {APP_ROLE}")


def deploy_app() -> str:
    """Create the app, give its identity the shop_app role, deploy the code."""
    app = create_app()
    grant_app_role(app)
    _write_app_yaml()
    print("Deploying the code...")
    w.apps.deploy_and_wait(app_name=APP_NAME, app_deployment=AppDeployment(source_code_path=f"/Workspace{APP_DIR}"))
    url = w.apps.get(APP_NAME).url
    print(f"✓ App running: {url}")
    return url


def get_app_json(name: str = APP_NAME):
    """The app over REST: works from widget buttons too, where the SDK can fail to authenticate.
    None only when the app really doesn't exist (404); any other error is raised, never read as "missing"."""
    from setup import HOST, session
    r = session.get(f"{HOST}/api/2.0/apps/{name}", timeout=60)
    if r.status_code == 404:
        return None
    if r.status_code >= 300:
        raise RuntimeError(f"GET app {name} -> {r.status_code}: {r.text[:300]}")
    return r.json()


def app_checks() -> list:
    app = get_app_json()
    if app is None:
        return [("app exists", False, "run deploy_app()")]
    sp = app.get("service_principal_client_id")
    running = "RUNNING" in str((app.get("app_status") or {}).get("state") or "")
    member = bool(scalar("SELECT pg_has_role(%s, %s, 'MEMBER')", (sp, APP_ROLE))) if scalar(
        "SELECT count(*) FROM pg_roles WHERE rolname = %s", (sp,)) else False
    restocks = scalar(f"SELECT count(*) FROM {PG_SCHEMA}.restock_orders") or 0
    returns = scalar(f"SELECT count(*) FROM {PG_SCHEMA}.returns") or 0
    return [("app is running", running, "check the app logs in the Apps UI"),
            (f"app identity is a member of {APP_ROLE}", member, "run grant_app_role(create_app())"),
            (f"restock orders: {restocks}", restocks > 0, "Inventory tab: click restock on a red row, then receive"),
            (f"returns: {returns}", returns > 0, "Returns tab: enter a delivered order number, create a return, refund it")]
