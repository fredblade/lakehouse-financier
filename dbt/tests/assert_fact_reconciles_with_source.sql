-- No transaction lost or duplicated by the joins, and the total amount is unchanged.
with source_totals as (
    select
        count(*) as rows_count,
        sum(amount_cad) as total
    from {{ ref('stg_transactions') }}
),

fact_totals as (
    select
        count(*) as rows_count,
        sum(amount_cad) as total
    from {{ ref('fct_transaction') }}
)

select *
from source_totals as s
cross join fact_totals as f
where s.rows_count <> f.rows_count or s.total <> f.total
