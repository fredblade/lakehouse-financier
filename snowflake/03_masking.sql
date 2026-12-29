-- SNOWFLAKE ONLY. Not executed yet (no Snowflake account): see snowflake/README.md.
-- 03. Dynamic data masking for personal data (needs Enterprise edition or higher).
-- The dbt post-hook on dim_client attaches these policies after each rebuild.
use role securityadmin;
grant create masking policy on schema nordet.security to role sysadmin;
grant apply masking policy on account to role nordet_transformer;

use role sysadmin;
grant usage on database nordet to role nordet_transformer;
grant usage on schema nordet.security to role nordet_transformer;

create masking policy if not exists nordet.security.mask_email as (value string) returns string ->
    case
        when is_role_in_session('NORDET_PII_READER') then value
        else regexp_replace(value, '^[^@]+', '*****')
    end;

create masking policy if not exists nordet.security.mask_name as (value string) returns string ->
    case
        when is_role_in_session('NORDET_PII_READER') then value
        else left(value, 1) || '.'
    end;
