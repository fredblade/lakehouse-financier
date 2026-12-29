# Financial lakehouse: Python, Databricks, Snowflake and SQL

End-to-end data platform for **a fictional Québec financial institution**. All customer data is synthetic;
exchange and policy rates come from the Bank of Canada Valet API (attribution: Bank of Canada).

- **Databricks (PySpark, Delta Lake)** prepares data: bronze, silver (quality rules, quarantine, idempotent
  MERGE, SCD type 2), gold. Runs locally in Docker; a Declarative Automation Bundle defines the job.
- **Snowflake + dbt** serve data: star schema, KPI marts (cash flow, cohorts, loan vintages, expected loss,
  profitability), masking and roles. The same dbt models run locally on DuckDB.
- **Analytics and delivery**: volume forecast backtested against a naive baseline, exploration notebook,
  Excel report with native charts, Power BI-ready export with DAX measures.

Run (Docker Desktop required): `.\run.ps1`, tests with `.\run.ps1 test`, linters with `.\run.ps1 lint`.

Measured: 598,376 transaction rows read over 6 batches, 2,398 quarantined, 2,102 duplicates, 593,876 loaded,
all batches reconciled; replaying a batch inserts and updates nothing. Forecast MAE 31.5 (ridge) vs 67.5
(Holt-Winters) vs 99.7 (seasonal naive). The synthetic data contains the calendar effects the ridge model
uses, which favours it.

**Not yet run against the real services**: Databricks, Snowflake, Power BI Desktop and GitHub Actions. Steps
are in [`docs/deploiement.md`](docs/deploiement.md). Full documentation is in French: [`README.md`](README.md).
