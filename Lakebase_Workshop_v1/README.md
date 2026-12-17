# Lakebase workshop: the orders and inventory backend of an online shop

Attendees build the operational backend of an online outdoor-gear shop on Lakebase Postgres: a transactional
schema that can't oversell, a least-privilege role, two features added in parallel by coding agents on database
branches, a Databricks App for the shop team, and real-time analytics on the full change history with Lakehouse Sync
(Lakebase's change data feed to Unity Catalog). Each section ends with a checkpoint that unlocks the next.

## Story
| Section | What attendees do | Lakebase feature |
|---|---|---|
| 2. Setup and primitives | create the project, seed 60 days of orders, place an order, try to oversell, then **write the SQL that creates the `shop_app` role** in an editor, with a live rights grid and hints | serverless Postgres, transactions + constraints, roles and grants |
| 3. Branching | two coding agents add **restocking** (`inventory.reorder_point`, `restock_orders`) and **returns** (`returns`, `orders.refunded_total`) on their own branches, each with a grant to `shop_app`; attendees merge both in one transaction | copy-on-write branches, schema diff |
| 4. App | deploy the shop operations app (orders, stock and restocks, returns) running as `shop_app`, use both new features | Databricks Apps + Lakebase resource |
| 6. Analytics | turn on Lakebase CDF, then run an analytical query with Databricks SQL on the synced Delta tables | Lakebase CDF (Lakehouse Sync) |
| 7. Incident drill | a migration without a `WHERE` sets every stock to 0; create a point-in-time branch in the Lakebase UI and copy the stock back to production | point-in-time branching |

## Files
| Path | What |
|---|---|
| `Lakebase_Workshop` | the only notebook attendees run |
| `Lakebase_Workshop_Cleanup` | deletes the app, the sync, the UC schema and the project for the current user (also the reset script) |
| `_resources/setup.py` | config, connections, project, roles and grants, branches, checkpoints |
| `_resources/seed_data.py` | the `shop` schema, seed data, guided queries |
| `_resources/app_role.py` | the Section 3 role task: runs the attendee's script in one transaction, the role's rights vs the spec, checks, automatic validation, reset, reference solution |
| `_resources/app/ops.py` | the shop's operations, one transaction each: shared by the notebook, the app and the traffic generator |
| `_resources/shop.py` | `ops.py` bound to the notebook's connection |
| `_resources/branching.py` | the two coding agents, expected schema, hints, solution |
| `_resources/app/`, `app_deploy.py` | the Databricks App (Flask) and its deployment |
| `_resources/lakehouse_sync.py` | CDF config, sync status, `_current` views, freshness |
| `_resources/traffic.py` | background store traffic (orders, fulfilment, cancellations, restocks, returns) |
| `_resources/drill.py` | the incident drill: timeline, ticket, branch list, outcome-based checks, hints, debrief, reference fix |
| `_resources/widgets/` | roadmap, setup progress, schema ERD, branch check, app role task, app repo and preview, coding agents, checkpoints, hints, recap (one shared style in `_base.py`) |
| `_resources/instructor.py` | autopilot and catch-up |

## Timing (about 2 hours)
| Section | Time | Checkpoint |
|---|---|---|
| 1. Introduction | 5 min | none |
| 2. Setup and primitives | 25 min | data seeded, stock can't go negative, `shop_app` has exactly the specified rights (diagnosed rule by rule) |
| 3. Branching | 20 min | production schema matches both agents' changes |
| 4. App | 15 min | app running as `shop_app`, a restock and a return created in it |
| 6. Analytics with Lakehouse Sync | 10 min | all `shop` tables streaming (no checkpoint cell: the roadmap tracks it) |
| 7. Incident drill | 10 min | all 30 products back to their pre-incident stock, the customer who signed up after it kept, the app still on production |

## Prerequisites
- Workspace with Lakebase (autoscaling projects, Postgres 17), serverless notebooks and Databricks Apps.
- Each attendee creates their own Lakebase project (`lbws-<user>`). Tables live in schema `shop` of the default
  `databricks_postgres` database (Lakehouse Sync only replicates that database).
- **Lakebase CDF (Lakehouse Sync)** enabled in the workspace, and a Unity Catalog catalog where attendees can create a schema.
  By default the workshop uses the attendee's own catalog, the one named after the local part of their email (what
  Vocareum provisions, e.g. `labuser18675687_1796004556`), and falls back to `main`, which is often read-only. Override
  it in the Section 6 cell with `use_catalog("<catalog>")` or with the job parameter `catalog`. The catalog must not
  use default storage. If it can't be used, `start_sync()` says why and lists the catalogs the attendee can use.
  Each attendee gets the schema `lbws_<user>` with one `lb_<table>_history` table per `shop` table, plus `<table>_current` views.
- No model serving endpoint, Lakebase Search or pipeline is needed.

## Design notes
- `ops.py` is the single source of the business logic: the notebook demo, the app and the traffic generator call
  the same functions, so what attendees test in Section 3 is what ships in Section 5 and what Section 6 analyzes.
- `place_order` takes stock with `UPDATE ... WHERE on_hand >= qty`: the row lock serializes concurrent orders for the
  same product and the transaction rolls back the whole order if one line can't be served. `CHECK (on_hand >= 0)` is
  the safety net.
- The attendee writes `shop_app` themselves. The reference solution is six statements: `CREATE ROLE shop_app
  NOLOGIN`, `USAGE` on the schema, `SELECT` on all tables, `INSERT, UPDATE` on `orders`, `INSERT` on `order_items`,
  `UPDATE` on `inventory`. No sequence grant is needed because every id is an `IDENTITY` column (a `SERIAL` would need
  `USAGE` on its sequence).
- The checkpoint reads the role's rights with `has_table_privilege` / `has_schema_privilege`, so the attendee does not
  need to be a member of the role. Each rule is a separate check with its own hint, and extra privileges are listed
  (worst first), so `GRANT ALL` is caught. Scripts run in one transaction; **Reset role** revokes everything and drops
  the role (`DROP OWNED BY` is not allowed without membership).
- Nothing in the workshop grants `shop_app` anything behind the attendee's back: each Section 4 migration ends with a
  `GRANT` on the table it creates (checked by the schema checkpoint), and `deploy_app()` only makes the app's service
  principal a member of the role.
- Agent B's `returns` has a 2-column foreign key to `order_items (order_id, sku)`: a return must match a line of the
  order. The notebook shows it rejecting a bad return right after the merge.
- All column types are supported by Lakehouse Sync (no arrays or UUIDs); `start_sync()` checks it, sets
  `REPLICA IDENTITY FULL` on every table and waits until every table streams. The schema is final before the sync
  starts (column changes would trigger a resnapshot).

## The incident drill
- **One widget** (`IncidentWidget`, backed by `_resources/drill.py`). **Run the bad migration** takes 1 to 2 1/2 minutes,
  timed on the database clock, because the Lakebase UI's point-in-time picker only takes hours and minutes:
  1. The store is busy: two orders at :42 and :46, then a delivery at :50 of minute A.
  2. Minute M = A + 1 is the safe one, whatever the picker means by "M" (M:00 or the end of M).
  3. At M+1:10, `UPDATE shop.inventory SET on_hand = 0` runs, with no `WHERE`. The next order is rejected, and a
     customer, Ana Costa, signs up.

  So "M" always works, "A" is too early (before the delivery), and M+1 is too late if the picker means the end of
  the minute.
- **The task**: find when the migration ran. The statement doesn't touch `updated_at`, so the answer is in the change
  history in Unity Catalog, or on the Monitoring page. Create a branch of production from a past point in time just
  before it, in the Lakebase UI. Read the stock on that branch and write it back to production yourself: only
  `on_hand`, in one statement. Then click **Check my fix**. The widget doesn't do the restore.
- **Hints** (one at a time): 1. the change history from Section 6; 2. when the `UPDATE` to 0 happened (Genie Code,
  or the history query grouped by `_pg_xid`); 3. a point-in-time branch a minute before; 4. the query that reads the
  values on that branch (`string_agg(format('(%L, %s)', sku, on_hand), ', ')`); 5. the `UPDATE ... FROM (VALUES ...)`
  to run on production, with a placeholder; 6. the whole fix, with the exact minute.
- **The check**: all 30 products at their stock from before the incident, Ana Costa still a customer (catches swapping
  production for the older copy), the app still on production. **Run it again** puts the stock back and resets the drill.
- **Answer key**: `_resources/.drill_key.json` in the workspace (outside the database, so a restore can't erase it),
  written and read over REST so the widget's buttons work.
- **Why not swap branches**: Lakebase never restores in place. Point-in-time branching creates a new branch, and
  swapping means re-pointing the app, the sync and the role membership, and losing everything after the restore point.

## Instructor tools
- **Autopilot / dry run:** run the notebook as a job with the parameter `autopilot=true` (and `catalog=<catalog>`).
  The app role, the migration, the app clicks and the drill fix are done automatically, so the whole notebook runs
  unattended.
- **Catch-up:** in a cell, `from instructor import catch_up; catch_up(6)` brings a late attendee to Section 6
  (data seeded, migration merged, a restock and a return created). Use `catch_up(5)` for the app.
- **Reset:** run `Lakebase_Workshop_Cleanup`. By default the project is soft-deleted and the next run restores it; set
  `PURGE = True` (or the job parameter `purge=true`) to delete it permanently and start from an empty project.
