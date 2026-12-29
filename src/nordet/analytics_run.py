"""Everything downstream of the lakehouse: warehouse, forecast, Power BI export and Excel report."""

from __future__ import annotations

from nordet import warehouse
from nordet.config import Paths

STEPS = ("warehouse", "forecast", "report")


def run(paths: Paths, only: str | None = None) -> None:
    from nordet.analytics import run_forecast
    from nordet.reporting import excel, powerbi

    steps = STEPS if only is None else (only,)
    if "warehouse" in steps:
        print(f"Chargement DuckDB : {warehouse.load_export(paths)}", flush=True)
        warehouse.run_dbt(paths)
    if "forecast" in steps:
        run_forecast.run(paths)
    if "report" in steps:
        print(f"Export Power BI : {powerbi.export(paths)}")
        print(f"Rapport Excel : {excel.build_report(paths)}")
