# Databricks notebook source
# DBTITLE 1,Welcome
# MAGIC %md
# MAGIC # Build Modern Applications on Databricks with Lakebase - Workshop
# MAGIC
# MAGIC **Version 1.0 - Dec 2026**
# MAGIC
# MAGIC 👋 Welcome. We're excited to have you here!
# MAGIC
# MAGIC Over the next 90 minutes, we'll explore **Lakebase Postgres**, a fully managed Postgres database built into Databricks, with autoscaling, scale-to-zero, and instant branching.
# MAGIC
# MAGIC Take your time, ask questions, and don't worry about breaking anything. Let's build. 🚀
# MAGIC
# MAGIC ### Heads up
# MAGIC
# MAGIC The workshop is split into sections, each ending with a validation checkpoints — a task or mini challenge you must complete to unlock the next. Allow about 90 minutes for the full workshop, including the opening presentation. Every cell is safe to re-run.

# COMMAND ----------

# DBTITLE 1,What is Lakebase
# MAGIC %md
# MAGIC ## 0. Prerequisites

# COMMAND ----------

# DBTITLE 1,Install libraries
# MAGIC %pip install "psycopg[binary]>=3.1" "databricks-sdk>=0.135" anywidget --quiet
# MAGIC dbutils.library.restartPython()

# COMMAND ----------

# DBTITLE 1,Lab steps
import sys, os
sys.path.insert(0, os.path.abspath("_resources"))
from instructor import enable_from_widget
enable_from_widget(dbutils)   # creates and reads the notebook parameters (job parameters override them)
from setup import *

# Everything the workshop uses, imported once here: the cells below only call it.
from widgets import (RoadmapWidget, SchemaERDWidget, BranchCheckWidget, RoleTaskWidget, AppPreviewWidget,
                     TerminalAgentsWidget, HintsWidget, MigrationCheckWidget, AgentBranchesWidget, DevLoopWidget, SyncLoopWidget, IncidentWidget,
                     RecapWidget, project_link, catalog_link)
from progress import progress, recap_done
from instructor import autopilot, use_app
from setup_flow import run_setup                                          # 1. Set up
from app_role import role_checks, solve as solve_role                     # 3. Data and permissions
from branching import (require_migration, cleanup_branches,                  # 4. Branching
                       HINTS as BRANCHING_HINTS)
from shop import request_return
from app_deploy import deploy_app, app_checks                             # 5. App
from lakehouse_sync import use_catalog, start_sync, sync_status, hist, cur, create_current_views  # 6. Lakehouse Sync
from drill import break_stock, drill_checks, solve as solve_drill                  # 7. Incident drill

roadmap = RoadmapWidget(progress=progress())   # "Reset workshop" deletes everything, to start again from scratch
display(roadmap)

# COMMAND ----------

# DBTITLE 1,About the setup
# MAGIC %md
# MAGIC ## 1. Set up
# MAGIC
# MAGIC Let's create our Lakebase project, and seed Lakebase with mock data.
# MAGIC
# MAGIC The next cell builds your environment behind a progress bar: your Lakebase project, its database, the shop's
# MAGIC tables and 60 days of data. Click any step of the bar to read what it does and why.
# MAGIC
# MAGIC

# COMMAND ----------

# DBTITLE 1,Set up your environment
run_setup()                     # project, database, tables and seed data, step by step
roadmap.progress = progress()   # refresh the lab steps above now that your shop exists

# COMMAND ----------

# DBTITLE 1,About the data
# MAGIC %md
# MAGIC ### The data you just created
# MAGIC Everything lives in schema `shop` of the default database, `databricks_postgres`.
# MAGIC
# MAGIC | Table | What it holds |
# MAGIC |---|---|
# MAGIC | `customers` | id (an `IDENTITY` column, like every id here), name, email, city |
# MAGIC | `products` | 30 products (sku, name, category, price) in 5 categories: tents, backpacks, footwear, clothing, accessories |
# MAGIC | `inventory` | units on hand per sku, with `CHECK (on_hand >= 0)` |
# MAGIC | `orders`, `order_items` | 60 days of orders, `placed` → `paid` → `shipped` → `delivered` (or `cancelled`), and their lines |
# MAGIC
# MAGIC Explore it in the diagram below, read live from Postgres' catalog: scroll to zoom, drag to pan, drag a table by its
# MAGIC header to move it, and click a table to see its columns, keys, the rules the database enforces, its indexes and
# MAGIC sample rows.

# COMMAND ----------

# DBTITLE 1,Schema explorer
display(SchemaERDWidget())   # SchemaERDWidget(branch="...") shows any branch of your project

# COMMAND ----------

# DBTITLE 1,About the Lakebase interface
# MAGIC %md
# MAGIC ## 2. Discovering the Lakebase interface
# MAGIC Everything this notebook does with code, you can also do in the **Lakebase UI**. Open your project with the button
# MAGIC below, and look around: **Branches**, **Monitoring**, **Backup & Restore**, **Settings**, and the **SQL editor**.

# COMMAND ----------

# DBTITLE 1,Open your project
display(project_link())

# COMMAND ----------

# DBTITLE 1,Your task: a branch by hand
# MAGIC %md
# MAGIC ### 📝 Your task: create a branch by hand
# MAGIC 1. Open your project with **Open your project in Lakebase** above, then go to **Branches**.
# MAGIC 2. Click **Create branch**. Give it any name, for example `my-first-branch`. Keep **Branch data and schema** (a copy of
# MAGIC    `production` as it is now) and set **Auto-delete** to **After 1 day**, so it cleans itself up.
# MAGIC 3. Open the new branch: it already has the shop's tables and data, without copying anything (copy-on-write).
# MAGIC 4. Type its name below and click **Check**: the notebook asks Lakebase whether that branch exists in your project.

# COMMAND ----------

# DBTITLE 1,Check your branch
display(BranchCheckWidget())

# COMMAND ----------

# DBTITLE 1,About transactions
# MAGIC %md
# MAGIC ## 3. Explore data and permissions
# MAGIC
# MAGIC
# MAGIC ### Take an order without overselling
# MAGIC An order touches two things that must change **together**: the stock goes down, and the order and its lines are
# MAGIC recorded. Wrapped in a **transaction** (`BEGIN` ... `COMMIT`), either everything happens or nothing does.
# MAGIC
# MAGIC The cells below talk to your database the way any application would: **psycopg**, the standard Postgres driver
# MAGIC for Python, with a short-lived OAuth token from the Databricks SDK instead of a password. Every statement is plain
# MAGIC SQL: you can paste it into the Lakebase SQL Editor and get the same result.

# COMMAND ----------

# DBTITLE 1,Connect to your database
import psycopg
from psycopg.rows import dict_row

endpoint = w.postgres.get_endpoint(name=endpoint_path())                       # the compute of your production branch
token = w.postgres.generate_database_credential(endpoint=endpoint_path()).token  # an OAuth token, valid for one hour

conn = psycopg.connect(host=endpoint.status.hosts.host, port=5432, dbname="databricks_postgres",
                       user=CURRENT_USER, password=token, sslmode="require",
                       autocommit=True,           # each statement commits on its own, unless you write BEGIN
                       row_factory=dict_row)      # rows come back as {column: value}, ready for a DataFrame
print(f"Connected to {conn.info.dbname} on {conn.info.host} as {conn.info.user}")

# COMMAND ----------

# DBTITLE 1,Look at the stock
rows = conn.execute("""
    SELECT i.sku, p.name, i.on_hand
    FROM shop.inventory i
    JOIN shop.products p USING (sku)
    WHERE i.sku IN ('TNT-01', 'ACC-01')
""").fetchall()
display(pd.DataFrame(rows))

# COMMAND ----------

# DBTITLE 1,About placing an order
# MAGIC %md
# MAGIC Customer 42 buys one tent and two headlamps. In one transaction: take the stock, then record the order with its
# MAGIC total and its lines at today's prices. The whole script goes to Postgres in one call.

# COMMAND ----------

# DBTITLE 1,Place an order
conn.execute("""
    BEGIN;

    -- 1. take the stock
    UPDATE shop.inventory SET on_hand = on_hand - 1, updated_at = now() WHERE sku = 'TNT-01';
    UPDATE shop.inventory SET on_hand = on_hand - 2, updated_at = now() WHERE sku = 'ACC-01';

    -- 2. record the order and its lines
    WITH lines (sku, qty) AS (VALUES ('TNT-01', 1), ('ACC-01', 2)),
    new_order AS (
        INSERT INTO shop.orders (customer_id, total)
        SELECT 42, sum(p.price * l.qty) FROM lines l JOIN shop.products p USING (sku)
        RETURNING id
    )
    INSERT INTO shop.order_items (order_id, sku, quantity, unit_price)
    SELECT o.id, l.sku, l.qty, p.price
    FROM new_order o, lines l JOIN shop.products p USING (sku);

    COMMIT;
""")

# the order that was just recorded, and the stock: one tent and two headlamps fewer
display(pd.DataFrame(conn.execute("""
    SELECT o.id AS order_id, o.status, o.total, oi.sku, oi.quantity, oi.unit_price
    FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.id
    WHERE o.id = (SELECT max(id) FROM shop.orders WHERE customer_id = 42)
""").fetchall()))
display(pd.DataFrame(conn.execute("SELECT sku, on_hand FROM shop.inventory WHERE sku IN ('TNT-01', 'ACC-01')").fetchall()))

# COMMAND ----------

# DBTITLE 1,About overselling
# MAGIC %md
# MAGIC Now an order the shop can't serve: one headlamp (in stock) and 10,000 tents (not in stock). Remember the
# MAGIC `CHECK (on_hand >= 0)` on `inventory`: the database itself refuses a negative stock. The second `UPDATE` fails, and
# MAGIC Postgres marks the transaction as failed: nothing more can run in it until you `ROLLBACK`, which undoes the
# MAGIC headlamp taken by the first `UPDATE` too.

# COMMAND ----------

# DBTITLE 1,Try to oversell
try:
    conn.execute("""
        BEGIN;
        UPDATE shop.inventory SET on_hand = on_hand - 1,     updated_at = now() WHERE sku = 'ACC-01';   -- in stock
        UPDATE shop.inventory SET on_hand = on_hand - 10000, updated_at = now() WHERE sku = 'TNT-01';   -- 10,000 tents: no
        COMMIT;
    """)
except psycopg.errors.CheckViolation as e:
    print("Rejected by the database:", e.diag.message_primary)
    conn.execute("ROLLBACK")   # end the failed transaction: everything in it is undone

# unchanged, headlamp included: nothing from the failed transaction was saved
display(pd.DataFrame(conn.execute("SELECT sku, on_hand FROM shop.inventory WHERE sku IN ('TNT-01', 'ACC-01')").fetchall()))

# COMMAND ----------

# DBTITLE 1,About concurrent orders
# MAGIC %md
# MAGIC **Two clerks, one last tent.** An `UPDATE` locks the row it changes until the transaction ends. If two orders want
# MAGIC the last tent at the same moment, the second waits for the first; when it runs, the stock is 0 and its `UPDATE`
# MAGIC would make it negative, so it fails like the order above. The app (`_resources/app/ops.py`, `place_order`) runs
# MAGIC this same transaction, with one refinement: `... WHERE on_hand >= qty`, so it can tell the clerk which item is
# MAGIC short instead of just failing.

# COMMAND ----------

# DBTITLE 1,About the app role
# MAGIC %md
# MAGIC ### 📝 Your task: create the app's role, `shop_app`
# MAGIC In Postgres, every identity that connects is a **role**, and a role can do nothing until it is **granted** a
# MAGIC privilege. On Lakebase, each Databricks identity (you, a group, an app's service principal) maps to a role with the
# MAGIC same name and logs in with a short-lived OAuth token, no password.
# MAGIC
# MAGIC The app should not run with your rights: you own everything. You will create a **group role** for it, `shop_app`,
# MAGIC that can't log in and only holds grants. In Section 5 the app's service principal becomes a member and inherits
# MAGIC exactly these rights, nothing more:
# MAGIC
# MAGIC | Spec | Tables |
# MAGIC |---|---|
# MAGIC | can't log in (a group role) | |
# MAGIC | read | every table in `shop` |
# MAGIC | take orders, move them through fulfilment | `orders`: insert and update |
# MAGIC | record what was ordered | `order_items`: insert |
# MAGIC | take and restore stock | `inventory`: update |
# MAGIC | **nothing else**: no price change, no delete, no truncate | |
# MAGIC
# MAGIC Write the SQL in the editor below and click **Run**. It runs on production as you, in one transaction: if a statement
# MAGIC fails, nothing is applied. Below it, the grid shows the rights the app needs as dashed cells: each one turns into
# MAGIC ✓ when you grant it, and a red **remove** appears if `shop_app` gets something it must not have. As soon as
# MAGIC everything is as specified, the step validates itself.

# COMMAND ----------

# DBTITLE 1,Create the app role
if autopilot() and not all(c[1] for c in role_checks()):
    solve_role()
display(RoleTaskWidget(roadmap=roadmap))   # once validated, it refreshes the lab steps at the top

# COMMAND ----------

# DBTITLE 1,4. Branch databases for coding agents
# MAGIC %md
# MAGIC ## 4. Branch databases for coding agents
# MAGIC **Goal:** the shop team asked for two features at once. Two coding agents built them at the same time, each on its
# MAGIC own branch of the database. Merge both into production.
# MAGIC
# MAGIC | Agent | Branch | Feature | Schema change |
# MAGIC |---|---|---|---|
# MAGIC | A | `agent-restock` | flag low stock, order more from the supplier | new column `inventory.reorder_point`, new table `restock_orders`, grant to `shop_app` |
# MAGIC | B | `agent-returns` | customers return an item and get refunded | new table `returns` (foreign key to the exact order line), new column `orders.refunded_total`, grant to `shop_app` |
# MAGIC
# MAGIC Each migration ends with a `GRANT`: `shop_app` only has what you gave it in Section 3, so a new table needs its own
# MAGIC grant before the app can use it.
# MAGIC
# MAGIC Below, the app the agents work on: its git repo on the left, and on the right a live preview on your production
# MAGIC data (read-only). Restocking and returns aren't there yet: production doesn't have their tables. Then click **Run both
# MAGIC agents**. The terminals are a simulation; the branches and the schema changes are real.

# COMMAND ----------

# DBTITLE 1,The app
display(AppPreviewWidget())   # click a file to read it; Refresh the preview after the merge to see the new features

# COMMAND ----------

# DBTITLE 1,Agents and their database branches
# MAGIC %md
# MAGIC ### How each agent gets its own database
# MAGIC Coding agents already isolate their **code**: each works in its own Git worktree, on its own Git branch. What they
# MAGIC usually share is the **database**. With Lakebase, a hook creates a matching database branch for every worktree, so
# MAGIC code and data are isolated together. Drag the slider to see how.

# COMMAND ----------

# DBTITLE 1,Agent branches
display(AgentBranchesWidget())

# COMMAND ----------

# DBTITLE 1,Coding agents
display(TerminalAgentsWidget())

# COMMAND ----------

# DBTITLE 1,Your task
# MAGIC %md
# MAGIC ### 📝 Your task: merge both agents' work into production, in the Lakebase UI
# MAGIC 1. Read each agent's migration in its terminal: the amber SQL block under *Writing migrations/...* (it has a **copy** button).
# MAGIC 2. Optional: open an agent branch (link under its terminal) and click **Schema diff** against `production` to see
# MAGIC    the same change the way the UI shows it.
# MAGIC 3. Open your project (the **Open in Lakebase** button of the setup progress bar), the **production** branch, then the **SQL editor**
# MAGIC    (database `databricks_postgres`). Combine both migrations into **one** script wrapped in `BEGIN; ... COMMIT;`
# MAGIC    and run it: if anything fails, nothing is applied.
# MAGIC 4. Come back and click **Check migration** below. It compares production's schema with the expected one, lists
# MAGIC    what is missing, and unlocks Section 5 when everything is there.

# COMMAND ----------

# DBTITLE 1,Hints
display(HintsWidget(BRANCHING_HINTS))

# COMMAND ----------

# DBTITLE 1,Checkpoint 4
# Checkpoint 4: production must match the expected schema. Click Check migration after each attempt.
display(MigrationCheckWidget(roadmap=roadmap))

# COMMAND ----------

# DBTITLE 1,The new constraint at work
# Agent B's foreign key in action: a return must point at a line of the order, not just at the order
require_migration()
in_order_1 = set(sql(f"SELECT sku FROM {PG_SCHEMA}.order_items WHERE order_id = 1")["sku"])
not_in_order_1 = next(s for s in sql(f"SELECT sku FROM {PG_SCHEMA}.products")["sku"] if s not in in_order_1)
try:
    request_return(order_id=1, sku=not_in_order_1, quantity=1, reason="other")
except Exception as e:
    print("Rejected by the database:", str(e).splitlines()[0])

# COMMAND ----------

# DBTITLE 1,The Lakebase development loop
# MAGIC %md
# MAGIC ### The Lakebase development loop
# MAGIC What you just did is one turn of a loop: each agent works on its own branch of production, each pull request gets
# MAGIC its own branch for preview and QA, and the tested migration is applied to production. Drag the slider to draw it.

# COMMAND ----------

# DBTITLE 1,Development loop
display(DevLoopWidget())

# COMMAND ----------

# DBTITLE 1,Delete agent branches
# Clean up: the agent branches are no longer needed (they also expire after 24h)
cleanup_branches()

# COMMAND ----------

# MAGIC %md
# MAGIC [Watch video to learn more](https://youtu.be/RPsyHKiWaPg?si=XKYFLsvP4efXGTAE).

# COMMAND ----------

# DBTITLE 1,5. Deploy the app
# MAGIC %md
# MAGIC ## 5. Deploy the shop operations app
# MAGIC **Goal:** the shop team's app, live, running as `shop_app`, using both new features.
# MAGIC
# MAGIC `_resources/app/` is a small Flask app with three tabs:
# MAGIC
# MAGIC | Tab | What the team does | Calls (in `ops.py`) |
# MAGIC |---|---|---|
# MAGIC | **Orders** | place an order, mark it paid, ship it, deliver it, cancel it (stock goes back) | `place_order`, `advance_order`, `cancel_order` |
# MAGIC | **Inventory** | see what is at or below its reorder point, order more, receive the delivery | `request_restock`, `receive_restock` |
# MAGIC | **Returns** | return an item from a delivered order, refund it (the item goes back in stock unless damaged) | `request_return`, `refund_return` |
# MAGIC
# MAGIC `ops.py` is the file you used in Section 3: what you tested is what ships. `deploy_app()` attaches your Lakebase
# MAGIC database as the app's only resource, then makes the app's service principal a member of `shop_app`: the app
# MAGIC gets exactly the rights you granted in Sections 3 and 4, nothing more.

# COMMAND ----------

# DBTITLE 1,Deploy the app
require_migration()
deploy_app()

# COMMAND ----------

# DBTITLE 1,Use the app
# MAGIC %md
# MAGIC ### 📝 Your task: Use it
# MAGIC Open the app (link above) and, as the shop team would:
# MAGIC 1. **Orders:** place an order, then click **mark paid** and **ship** on it. Try ordering more than is in stock.
# MAGIC 2. **Inventory:** the red rows are at or below their reorder point. Click **restock** on one, then **receive** in
# MAGIC    *Restock orders*: the stock goes up.
# MAGIC 3. **Returns:** pick a delivered order in the list, then one of its items, click **Create return**, then **refund** it.
# MAGIC
# MAGIC Then run the checkpoint.

# COMMAND ----------

# DBTITLE 1,Checkpoint 5
# Checkpoint 5: open the app, restock a product and refund a return, then run this
if autopilot() and not all(c[1] for c in app_checks()):
    use_app()
checkpoint("Section 5: app deployed and in use", app_checks, next_step="6. Analytics with Lakehouse Sync")

# COMMAND ----------

# DBTITLE 1,6. Analytics with Lakehouse Sync
# MAGIC %md
# MAGIC ## 6. Analytics with Lakebase CDF
# MAGIC **Goal:** run analytics on the shop's data without running them on the database that serves the app.
# MAGIC
# MAGIC The usual way is a nightly export, or a pipeline you build and run. **Lakebase CDF** is Lakebase's change data
# MAGIC feed: it streams every insert, update and delete from the `shop` schema to Unity Catalog, as one Delta table per
# MAGIC Postgres table. Each history table keeps every version of every row:
# MAGIC
# MAGIC | Column | Meaning |
# MAGIC |---|---|
# MAGIC | your columns | the row, as it was after (or before) the change |
# MAGIC | `_pg_change_type` | `insert`, `update_preimage` (the row before), `update_postimage` (the row after), `delete` |
# MAGIC | `_pg_lsn`, `_pg_xid` | position in the Postgres log, transaction id: changes from one transaction share them |
# MAGIC | `_timestamp`, `_sort_by` | when the change was synced, a sort key that orders every change |
# MAGIC
# MAGIC So you get two things: the **current state** of every table, and its **full history**, which Postgres itself
# MAGIC does not keep (it only stores the latest `on_hand`, not every movement).

# COMMAND ----------

# DBTITLE 1,Start Lakehouse Sync
use_catalog()   # your own catalog if you have one (Vocareum), else main. Or use_catalog("<catalog>")
display(start_sync())
display(catalog_link())   # the synced tables, in Catalog Explorer

# COMMAND ----------

# DBTITLE 1,About the analytics
# MAGIC %md
# MAGIC ### Analytics on the lakehouse
# MAGIC The history tables hold every version of every row. A view per table keeps only the latest version, which is the
# MAGIC table as it is in Postgres right now. The cell below creates those views (`<table>_current`), then runs an analytical
# MAGIC query on them with Databricks SQL: revenue by category over the last 30 days. It runs on the lakehouse engine, on
# MAGIC Delta tables in Unity Catalog, and never touches the database the app is using.

# COMMAND ----------

# DBTITLE 1,Analytics on the lakehouse
create_current_views()   # one view per table: the latest version of each row, rebuilt from its history
display(spark.sql(f"""
  SELECT p.category,
         count(DISTINCT o.id)                       AS orders,
         round(sum(oi.quantity * oi.unit_price), 2) AS revenue
  FROM {cur('orders')} o
  JOIN {cur('order_items')} oi ON oi.order_id = o.id
  JOIN {cur('products')} p     ON p.sku = oi.sku
  WHERE o.status <> 'cancelled'
    AND o.created_at > current_timestamp() - INTERVAL 30 DAYS
  GROUP BY p.category
  ORDER BY revenue DESC"""))

# COMMAND ----------

# DBTITLE 1,The full loop
# MAGIC %md
# MAGIC ### The full loop: from the app to the lakehouse, and back
# MAGIC Lakebase CDF is one half of the loop. The other half brings what the lakehouse computes back into the app: a
# MAGIC pipeline turns the changes into results, and a **synced table** puts them in Lakebase as a read-only Postgres table,
# MAGIC kept up to date. Drag the slider.

# COMMAND ----------

# DBTITLE 1,Sync loop
display(SyncLoopWidget())

# COMMAND ----------

# DBTITLE 1,7. Incident drill
# MAGIC %md
# MAGIC ## 7. Incident drill
# MAGIC **Goal:** a bad migration hits production. Get the data back, and lose nothing else.
# MAGIC
# MAGIC Lakebase keeps the history of every branch (7 days by default), so you can create a branch of production **as it
# MAGIC was at any past moment**, in seconds. That's your undo. You don't swap production for the old copy, though: that
# MAGIC would also undo everything that happened since. You read the right values from the old copy, and write back only
# MAGIC what was damaged.
# MAGIC
# MAGIC ### 📝 Your task: repair production
# MAGIC Click **Run the bad migration**, then follow the task in the widget: the fix is yours to write. Click **Check my fix**
# MAGIC when you think production is repaired.

# COMMAND ----------

# DBTITLE 1,The incident
if autopilot() and not all(c[1] for c in drill_checks()):   # job runs: break it, then repair it from the answer key
    break_stock()
    solve_drill()
display(IncidentWidget(roadmap=roadmap))

# COMMAND ----------

# DBTITLE 1,Recap
display(RecapWidget(done=recap_done()))

# COMMAND ----------

# DBTITLE 1,Clean up
# MAGIC %md
# MAGIC ### Clean up
# MAGIC Run `Lakebase_Workshop_Cleanup` to
# MAGIC delete the app, stop Lakehouse Sync, drop the Unity Catalog schema and delete the Lakebase project. The takeaway:
# MAGIC **one database for the app, with transactions, branches and least privilege, its full change history in the
# MAGIC lakehouse with no pipeline in between, and any moment of its past one branch away when something goes wrong.**