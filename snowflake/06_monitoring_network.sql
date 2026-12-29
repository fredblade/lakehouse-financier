-- SNOWFLAKE ONLY. Not executed yet (no Snowflake account): see snowflake/README.md.
-- 06. Cost and access controls. Run as ACCOUNTADMIN.
use role accountadmin;

create resource monitor if not exists nordet_monitor with
    credit_quota = 10
    frequency = monthly
    start_timestamp = immediately
    triggers
        on 80 percent do notify
        on 100 percent do suspend;

alter warehouse nordet_transform_wh set resource_monitor = nordet_monitor;
alter warehouse nordet_report_wh set resource_monitor = nordet_monitor;

-- Network policy: replace the address range with the institution's egress range before running.
create network rule if not exists nordet.security.office_network
    type = ipv4
    mode = ingress
    value_list = ('203.0.113.0/24');

create network policy if not exists nordet_service_policy
    allowed_network_rule_list = ('NORDET.SECURITY.OFFICE_NETWORK');

alter user nordet_dbt set network_policy = nordet_service_policy;
