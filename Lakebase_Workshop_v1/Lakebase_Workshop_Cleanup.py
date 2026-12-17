# Databricks notebook source
# DBTITLE 1,Clean up / reset
# MAGIC %md
# MAGIC # Lakebase workshop: clean up / reset
# MAGIC Deletes everything the workshop created for **you**: the app, the Lakehouse Sync config, the Unity Catalog schema
# MAGIC with the change history, and the Lakebase project. Run it at the end, or to start over from scratch.
# MAGIC
# MAGIC - `KEEP_PROJECT = True`: delete the app and the analytics, keep your Lakebase data.
# MAGIC - `PURGE = True`: delete the project permanently. By default it is soft-deleted: recoverable for 7 days, and
# MAGIC   the next workshop run restores it. Purge to start the next run from an empty project.

# COMMAND ----------

# DBTITLE 1,Install libraries
# MAGIC %pip install "psycopg[binary]>=3.1" "databricks-sdk>=0.135" anywidget --quiet

# COMMAND ----------

# DBTITLE 1,Restart Python
dbutils.library.restartPython()

# COMMAND ----------

# DBTITLE 1,Delete everything
KEEP_PROJECT = False
PURGE = False   # True: permanent delete, next run starts from an empty project

import os, sys, time
for _p in ("keep_project", "purge"):  # optional job parameters
    try:
        globals()[_p.upper()] = dbutils.widgets.get(_p) == "true"
    except Exception:
        pass
sys.path.insert(0, os.path.abspath("_resources"))
from instructor import enable_from_widget
enable_from_widget(dbutils)   # same parameters as the workshop notebook: set them to the same values
from reset import reset_all

# Same steps as the Reset button of the workshop's roadmap (which always purges)
reset_all(purge=PURGE, keep_project=KEEP_PROJECT)
