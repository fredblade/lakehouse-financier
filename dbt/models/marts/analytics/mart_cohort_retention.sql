-- Cohort = month of a client's first transaction; retention = still transacting N months later.
with activity as (
    select distinct
        client_id,
        {{ month_of('posted_date') }} as activity_month
    from {{ ref('fct_transaction') }}
),

cohorts as (
    select
        client_id,
        activity_month,
        min(activity_month) over (partition by client_id) as cohort_month
    from activity
),

counts as (
    select
        cohort_month,
        {{ dbt.datediff('cohort_month', 'activity_month', 'month') }} as months_since_first,
        count(*) as active_clients
    from cohorts
    group by 1, 2
)

select
    cohort_month,
    months_since_first,
    active_clients,
    first_value(active_clients) over (partition by cohort_month order by months_since_first) as cohort_size,
    active_clients * 1.0
    / first_value(active_clients) over (partition by cohort_month order by months_since_first)
        as retention_rate
from counts
