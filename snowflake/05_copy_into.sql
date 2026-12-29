-- SNOWFLAKE ONLY. Not executed yet (no Snowflake account): see snowflake/README.md.
-- 05. Upload the gold export with SnowSQL (or Snowflake CLI), then reload RAW in one transaction.
-- PUT runs from the client machine: adjust the local path to the data/export folder.
use role nordet_loader;
use warehouse nordet_transform_wh;
use schema nordet.raw;

remove @gold_stage/clients/;
put 'file://data/export/clients/*.parquet' @gold_stage/clients/ auto_compress = false overwrite = true;
remove @gold_stage/accounts/;
put 'file://data/export/accounts/*.parquet' @gold_stage/accounts/ auto_compress = false overwrite = true;
remove @gold_stage/loans/;
put 'file://data/export/loans/*.parquet' @gold_stage/loans/ auto_compress = false overwrite = true;
remove @gold_stage/loan_snapshots/;
put 'file://data/export/loan_snapshots/*.parquet' @gold_stage/loan_snapshots/ auto_compress = false overwrite = true;
remove @gold_stage/transactions/;
put 'file://data/export/transactions/*.parquet' @gold_stage/transactions/ auto_compress = false overwrite = true;
remove @gold_stage/daily_rates/;
put 'file://data/export/daily_rates/*.parquet' @gold_stage/daily_rates/ auto_compress = false overwrite = true;

-- DELETE (not TRUNCATE) keeps the reload atomic: readers see the old data until COMMIT.
begin;

delete from clients;
copy into clients
    from @gold_stage/clients/
    match_by_column_name = case_insensitive
    force = true
    on_error = abort_statement;

delete from accounts;
copy into accounts
    from @gold_stage/accounts/
    match_by_column_name = case_insensitive
    force = true
    on_error = abort_statement;

delete from loans;
copy into loans
    from @gold_stage/loans/
    match_by_column_name = case_insensitive
    force = true
    on_error = abort_statement;

delete from loan_snapshots;
copy into loan_snapshots
    from @gold_stage/loan_snapshots/
    match_by_column_name = case_insensitive
    force = true
    on_error = abort_statement;

delete from transactions;
copy into transactions
    from @gold_stage/transactions/
    match_by_column_name = case_insensitive
    force = true
    on_error = abort_statement;

delete from daily_rates;
copy into daily_rates
    from @gold_stage/daily_rates/
    match_by_column_name = case_insensitive
    force = true
    on_error = abort_statement;

commit;
