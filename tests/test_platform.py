"""Warehouse to deliverables. The fixture runs ``dbt build``, which also runs every dbt test."""

import re
from pathlib import Path

import duckdb
import openpyxl

from nordet.analytics.forecast import NAIVE
from nordet.reporting.powerbi import EXPORTS

ROOT = Path(__file__).resolve().parents[1]
PERSONAL = {"first_name", "last_name", "email", "birth_date"}


def _query(platform, sql):
    with duckdb.connect(str(platform["paths"].warehouse), read_only=True) as db:
        return db.execute(sql).fetchall()


def test_every_loaded_transaction_reaches_the_fact_table(platform):
    loaded = platform["lake"].read("gold", "transactions").count()
    assert _query(platform, "select count(*) from core.fct_transaction") == [(loaded,)]


def test_marts_are_populated(platform):
    for mart in (
        "mart_monthly_cashflow",
        "mart_cohort_retention",
        "mart_loan_vintage",
        "mart_portfolio_risk",
        "mart_client_profitability",
        "mart_daily_volume",
    ):
        assert _query(platform, f"select count(*) from analytics.{mart}")[0][0] > 0, mart


def test_forecast_is_compared_with_the_baseline(platform):
    result = platform["forecast_metrics"]
    models = result["models"]
    assert len(models) == 3
    assert models[result["best_model"]]["mae"] <= models[NAIVE]["mae"]


def test_power_bi_export_has_no_personal_data(platform):
    for name in EXPORTS:
        file = platform["paths"].powerbi / f"{name}.parquet"
        columns = {row[0] for row in duckdb.sql(f"describe select * from '{file.as_posix()}'").fetchall()}
        assert not columns & PERSONAL, name


def test_dax_measures_only_use_exported_columns(platform):
    dax = (ROOT / "powerbi" / "mesures.dax").read_text("utf-8")
    references = re.findall(r"\b((?:dim|fct|forecast)_\w+)\[(\w+)\]", dax)
    assert references
    for table, column in set(references):
        file = (platform["paths"].powerbi / f"{table}.parquet").as_posix()
        columns = {row[0] for row in duckdb.sql(f"describe select * from '{file}'").fetchall()}
        assert column in columns, f"{table}[{column}]"


def test_excel_report_has_sheets_and_native_charts(platform):
    book = openpyxl.load_workbook(platform["paths"].reports / "rapport_gestion.xlsx")
    assert book.sheetnames == [
        "Sommaire",
        "Flux mensuels",
        "Risque",
        "Rentabilité",
        "Cohortes",
        "Prévision",
        "Qualité",
    ]
    assert book["Sommaire"]["B3"].value.startswith("=SUM(")
    total = sum(row[1].value for row in book["Flux mensuels"].iter_rows(min_row=2))
    assert total == platform["lake"].read("gold", "transactions").count()
