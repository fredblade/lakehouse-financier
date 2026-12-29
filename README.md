# Financial lakehouse: Python, Databricks, Snowflake and SQL

End-to-end data platform for **Nordet, a fictional Québec financial institution**: ingestion of imperfect banking
data, quality control, customer history, star-schema warehouse, risk and profitability indicators, forecasting and
reporting.

All customer data is **synthetic**. Exchange and policy rates are real and come from the
[Bank of Canada Valet API](https://www.bankofcanada.ca/valet/docs).

[Version française](README.fr.md)

## The problem

Indicators built by hand from several systems do not agree (duplicates, late and malformed records), customer
history gets overwritten, and management has no forward-looking view. The full analysis (stakeholders, options,
user stories, product backlog) is in [`docs/analyse-affaires.md`](docs/analyse-affaires.md) (French).

## Architecture

```mermaid
flowchart LR
    subgraph Sources
        S1[Synthetic banking data<br/>CSV and JSON batches]
        S2[Valet API<br/>Bank of Canada]
    end
    subgraph Databricks["Databricks: prepare (PySpark, Delta Lake)"]
        B[Bronze<br/>raw data] --> Si[Silver<br/>validation, quarantine,<br/>MERGE, SCD type 2] --> G[Gold<br/>conformed tables in CAD]
    end
    subgraph Snowflake["Snowflake: serve (DuckDB locally)"]
        R[RAW] --> D[dbt: staging, star schema,<br/>KPIs, tests]
    end
    S1 --> B
    S2 --> G
    G -->|Parquet| R
    D --> F[Forecast<br/>statsmodels, scikit-learn]
    D --> X[Excel report]
    D --> P[Power BI export<br/>no personal information]
    F --> X
    F --> P
```

Each tool has one job. Choices and trade-offs are explained in [`docs/architecture.md`](docs/architecture.md)
(French).

## Run

Requires Docker Desktop. No Java or Spark installation needed.

```powershell
.\run.ps1             # everything: data, lakehouse, warehouse, forecast, reports
.\run.ps1 test        # pytest
.\run.ps1 lint        # ruff and sqlfluff
.\run.ps1 notebook    # re-run the exploration notebook (after a full run)
```

If PowerShell blocks the script: `powershell -ExecutionPolicy Bypass -File .\run.ps1`. Without PowerShell:
`docker compose build`, then `docker compose run --rm pipeline`.

Outputs are in `data/` (reports, Excel, Power BI files, DuckDB warehouse). Delta tables live in a Docker volume.
To start over: `docker compose down -v` and delete `data/`.

Replay a single batch on the existing tables:
`docker compose run --rm pipeline python -m nordet.cli lake --batch B005`.

Cloud deployment (Databricks bundle and Snowflake scripts): [`docs/deploiement.md`](docs/deploiement.md) (French).

## Measured results

A full run takes about 10 minutes on a Windows 11 PC with Docker.

### Quality and reliability (6 batches)

| Entity | Rows read | Quarantined | Duplicates | Loaded |
|---|---:|---:|---:|---:|
| Transactions | 598,376 | 2,398 | 2,102 | 593,876 |
| Customer versions | 6,040 | 24 | 6 | 6,010 |
| Accounts | 4,520 | 24 | 0 | 4,496 |
| Loans | 934 | 12 | 0 | 922 |
| Monthly loan statements | 17,015 | 24 | 6 | 16,985 |

- All six batches reconcile exactly (read = rejected + duplicates + inserted + updated).
- 911 late transactions were accepted and flagged.
- Replaying batch B005: 18,563 rows read, **0 inserted, 0 updated**.
- Tests check that the quarantine matches **exactly** the anomalies injected by the generator.
- `dbt build`: 51 of 51. `pytest`: 41 tests passing, and CI passes on GitHub.

Sample load report: [`docs/resultats/run_B001.md`](docs/resultats/run_B001.md).

### Indicators (synthetic data)

- 2,500 customers, 4,842 historised versions.
- Loan portfolio: $97.0M, of which 1.22% is in default (90 days or more); expected loss $846,000 (0.87%).
- Average retention: 97% after 6 months, 93% after 12, 85% after 24.
- Highly concentrated profitability: the top customer decile alone exceeds total contribution, and the bottom
  decile loses money.

### Daily volume forecast (28-day horizon, 12 rolling folds, synthetic data)

| Model | MAE | RMSE | MAPE | MASE |
|---|---:|---:|---:|---:|
| Seasonal naive (baseline) | 99.7 | 185.3 | 15.8% | 1.15 |
| Holt-Winters | 67.5 | 130.4 | 10.7% | 0.78 |
| **Ridge regression with calendar features** | **31.5** | **54.0** | **5.5%** | **0.36** |

![Forecast](docs/resultats/forecast.png)

Details and charts are in [the exploration notebook](notebooks/analyse/exploration.ipynb). Management report
produced by the pipeline: [`docs/resultats/rapport_gestion.xlsx`](docs/resultats/rapport_gestion.xlsx).

## Skills demonstrated

| Skill | Where |
|---|---|
| Needs analysis, solution definition | [`docs/analyse-affaires.md`](docs/analyse-affaires.md) |
| Quality of solutions and deliverables | `tests/`, `dbt/tests`, `pipeline/quality.py`, reconciliation |
| Tool and module design | `src/nordet` package, `nordet` command line |
| Data exploration and analysis | `notebooks/analyse/exploration.ipynb`, `dbt/models/marts/analytics` |
| Data flows and analytics platforms | `src/nordet/pipeline` (bronze, silver, gold) |
| Statistical models, comparing approaches | `src/nordet/analytics/forecast.py` |
| Python | The whole package |
| Databricks | `databricks.yml`, `resources/`, `notebooks/databricks/` |
| Snowflake | `snowflake/`, dbt `snowflake` target |
| SQL | dbt models: window functions, cohorts, vintages, as-of joins |
| Power BI | [`docs/powerbi.md`](docs/powerbi.md), [`powerbi/mesures.dax`](powerbi/mesures.dax) |
| Excel | `src/nordet/reporting/excel.py` |
| Process automation | `run.ps1`, Databricks job, `.github/workflows/ci.yml` |
| Security, reliability | Roles, masking, network policy, export without personal data, replayable loads |
| Git and GitHub | Small-step history, continuous integration |
| Agile and Scrum | User stories, acceptance criteria, sprint backlog |

## Layout

```
src/nordet/        Python package: generator, sources, Spark pipeline, forecast, reports
dbt/               SQL models, macros and tests (DuckDB and Snowflake)
snowflake/         Snowflake-specific scripts
resources/         Databricks job (bundle)
notebooks/         Databricks notebooks and exploration notebook
tests/             pytest
docs/              business analysis, architecture, deployment, Power BI, results
```

Rate source: Bank of Canada (Valet API), used under its
[terms of use](https://www.bankofcanada.ca/terms/); series are converted to daily values and carried forward on
days without publication. The Bank of Canada does not endorse this project.
