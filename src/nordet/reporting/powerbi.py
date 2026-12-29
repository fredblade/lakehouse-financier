"""Export the star schema for Power BI, without any directly identifying information."""

from __future__ import annotations

import duckdb

from nordet.config import Paths

# table name in Power BI -> query. Names, emails and birth dates never leave the warehouse.
EXPORTS = {
    "dim_date": "select * from core.dim_date",
    "dim_client": """
        select
            client_key, client_id, version_number, city, region, segment, risk_rating,
            client_since, valid_from, valid_to, is_current,
            case
                when date_diff('year', birth_date, date '2026-11-30') < 30 then '18-29'
                when date_diff('year', birth_date, date '2026-11-30') < 45 then '30-44'
                when date_diff('year', birth_date, date '2026-11-30') < 65 then '45-64'
                else '65+'
            end as age_band
        from core.dim_client
    """,
    "dim_account": "select * from core.dim_account",
    "dim_loan": "select * from core.dim_loan",
    "fct_transaction": "select * from core.fct_transaction",
    "fct_loan_monthly": "select * from core.fct_loan_monthly",
    "forecast_daily_volume": "select * from analytics.forecast_daily_volume",
}


def export(paths: Paths) -> dict[str, int]:
    paths.powerbi.mkdir(parents=True, exist_ok=True)
    counts = {}
    with duckdb.connect(str(paths.warehouse), read_only=True) as db:
        for name, query in EXPORTS.items():
            target = (paths.powerbi / f"{name}.parquet").as_posix()
            db.execute(f"copy ({query}) to '{target}' (format parquet)")
            counts[name] = db.execute(f"select count(*) from read_parquet('{target}')").fetchone()[0]
    return counts
