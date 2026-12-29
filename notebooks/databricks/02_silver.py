# Databricks notebook source
# MAGIC %md
# MAGIC # silver
# MAGIC Enveloppe mince autour du paquet `nordet` : la logique est dans `src/nordet`, où elle est testée.
# MAGIC Importer le dépôt comme dossier Git, puis exécuter ce carnet.

# COMMAND ----------

import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd().parents[1] / "src"))

dbutils.widgets.text("batch", "all")
dbutils.widgets.text("catalog", "main")
dbutils.widgets.text("data_root", "/Volumes/main/nordet_files/data")

# COMMAND ----------

from nordet.cli import main

main(
    [
        "silver",
        "--batch",
        dbutils.widgets.get("batch"),
        "--catalog",
        dbutils.widgets.get("catalog"),
        "--schema-prefix",
        "nordet_",
        "--data-root",
        dbutils.widgets.get("data_root"),
    ]
)

# COMMAND ----------

catalog = dbutils.widgets.get("catalog")
display(spark.sql(f"SHOW TABLES IN {catalog}.nordet_silver"))
