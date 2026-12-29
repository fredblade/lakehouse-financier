# Snowflake scripts

Snowflake-specific setup, linted with sqlfluff. Run order and required roles are in
[`docs/deploiement.md`](../docs/deploiement.md) (French).

| Script | Content |
|---|---|
| `01_database_warehouses.sql` | Database, schemas, two auto-suspending warehouses |
| `02_roles_grants.sql` | Least-privilege roles, key-pair service user |
| `03_masking.sql` | Masking policies for names and emails |
| `04_stage_and_raw.sql` | File format, internal stage, RAW tables |
| `05_copy_into.sql` | File upload and transactional reload |
| `06_monitoring_network.sql` | Credit monitor and network policy |
| `07_checks.sql` | Freshness, load history, costs, masking |

The star-schema models and analytical queries are in `dbt/models` and also run on DuckDB.
