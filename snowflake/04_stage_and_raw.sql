-- SNOWFLAKE ONLY. Not executed yet (no Snowflake account): see snowflake/README.md.
-- 04. File format, internal stage and RAW tables. Run as NORDET_LOADER.
use role nordet_loader;
use schema nordet.raw;

create file format if not exists parquet_format type = parquet;

create stage if not exists gold_stage
    encryption = (type = 'SNOWFLAKE_SSE')
    file_format = (format_name = 'parquet_format');

create table if not exists clients (
    client_key varchar not null,
    client_id varchar not null,
    first_name varchar,
    last_name varchar,
    email varchar,
    birth_date date,
    city varchar,
    region varchar,
    segment varchar,
    risk_rating varchar,
    client_since date,
    valid_from timestamp_ntz,
    valid_to timestamp_ntz,
    is_current boolean
);

create table if not exists accounts (
    account_id varchar not null,
    client_id varchar not null,
    account_type varchar,
    currency varchar,
    opened_date date
);

create table if not exists loans (
    loan_id varchar not null,
    client_id varchar not null,
    product varchar,
    principal number(14, 2),
    annual_rate number(7, 4),
    term_months integer,
    origination_date date
);

create table if not exists loan_snapshots (
    loan_id varchar not null,
    snapshot_month date not null,
    balance number(14, 2),
    days_past_due integer
);

create table if not exists transactions (
    transaction_id varchar not null,
    account_id varchar not null,
    posted_at timestamp_ntz,
    amount number(18, 2),
    currency varchar,
    category varchar,
    channel varchar,
    is_late boolean,
    posted_date date,
    fx_rate float,
    amount_cad number(18, 2)
);

create table if not exists daily_rates (
    rate_date date not null,
    usd_cad float,
    eur_cad float,
    policy_rate float
);

-- The analyst role never gets access to this schema: it holds unmasked personal data.
