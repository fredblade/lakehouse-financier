-- SNOWFLAKE ONLY. Not executed yet (no Snowflake account): see snowflake/README.md.
-- 01. Database, schemas and warehouses. Run as SYSADMIN.
use role sysadmin;

create database if not exists nordet comment = 'Fictional financial institution: serving warehouse';

create schema if not exists nordet.raw comment = 'Gold files copied as-is from the lakehouse';
create schema if not exists nordet.staging;
create schema if not exists nordet.core comment = 'Star schema';
create schema if not exists nordet.analytics comment = 'KPI marts';
create schema if not exists nordet.security with managed access comment = 'Masking policies';

-- Separate compute for loading/transforming and for reporting, so one never slows the other.
create warehouse if not exists nordet_transform_wh
    warehouse_size = 'XSMALL'
    auto_suspend = 60
    auto_resume = true
    initially_suspended = true;

create warehouse if not exists nordet_report_wh
    warehouse_size = 'XSMALL'
    auto_suspend = 60
    auto_resume = true
    initially_suspended = true
    statement_timeout_in_seconds = 600;
