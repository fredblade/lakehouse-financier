-- SNOWFLAKE ONLY. Not executed yet (no Snowflake account): see snowflake/README.md.
-- 07. Checks to run after a load (availability, freshness, cost, access).
use role sysadmin;
use warehouse nordet_report_wh;

-- Freshness: newest transaction loaded.
select max(posted_date) as last_posted_date, count(*) as transaction_count
from nordet.core.fct_transaction;

-- Load history of the last day.
select table_name, status, row_count, error_count, last_load_time
from table(nordet.information_schema.copy_history(
    table_name => 'NORDET.RAW.TRANSACTIONS',
    start_time => dateadd(hour, -24, current_timestamp())
));

-- Credits used per warehouse over 30 days.
select warehouse_name, sum(credits_used) as credits
from snowflake.account_usage.warehouse_metering_history
where start_time >= dateadd(day, -30, current_timestamp()) and warehouse_name like 'NORDET%'
group by warehouse_name;

-- Masking check: the analyst must see masked values.
use role nordet_analyst;
select client_id, first_name, last_name, email
from nordet.core.dim_client
limit 5;
