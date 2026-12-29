-- SNOWFLAKE ONLY. Not executed yet (no Snowflake account): see snowflake/README.md.
-- 02. Roles and grants (least privilege). Run as SECURITYADMIN.
use role securityadmin;

create role if not exists nordet_loader comment = 'Copies staged files into RAW';
create role if not exists nordet_transformer comment = 'Runs dbt';
create role if not exists nordet_analyst comment = 'Reads marts, personal data masked';
create role if not exists nordet_pii_reader comment = 'May see personal data; granted case by case';

grant role nordet_loader to role sysadmin;
grant role nordet_transformer to role sysadmin;
grant role nordet_analyst to role sysadmin;
grant role nordet_pii_reader to role sysadmin;

grant usage on database nordet to role nordet_loader;
grant usage on database nordet to role nordet_transformer;
grant usage on database nordet to role nordet_analyst;

grant usage, operate on warehouse nordet_transform_wh to role nordet_loader;
grant usage, operate on warehouse nordet_transform_wh to role nordet_transformer;
grant usage on warehouse nordet_report_wh to role nordet_analyst;

-- Loader: writes RAW only.
grant usage, create table, create stage, create file format on schema nordet.raw to role nordet_loader;

-- Transformer: reads RAW, owns what dbt builds.
grant usage on schema nordet.raw to role nordet_transformer;
grant select on all tables in schema nordet.raw to role nordet_transformer;
grant select on future tables in schema nordet.raw to role nordet_transformer;
grant usage, create view, create table on schema nordet.staging to role nordet_transformer;
grant usage, create view, create table on schema nordet.core to role nordet_transformer;
grant usage, create view, create table on schema nordet.analytics to role nordet_transformer;

-- Analyst: read only on the marts. No access to RAW or STAGING, where data is not masked.
grant usage on schema nordet.core to role nordet_analyst;
grant usage on schema nordet.analytics to role nordet_analyst;
grant select on future tables in schema nordet.core to role nordet_analyst;
grant select on future tables in schema nordet.analytics to role nordet_analyst;

-- Service user for dbt: key pair only, no password. Replace the public key before running.
use role useradmin;
create user if not exists nordet_dbt
    type = service
    default_role = nordet_transformer
    default_warehouse = nordet_transform_wh
    rsa_public_key = '<PUBLIC_KEY_BASE64>';
use role securityadmin;
grant role nordet_transformer to user nordet_dbt;
grant role nordet_loader to user nordet_dbt;
