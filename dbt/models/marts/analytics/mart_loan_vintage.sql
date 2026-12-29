-- Share of each origination year's loans that have ever been 90+ days late, by months on book.
with history as (
    select
        f.loan_id,
        l.vintage_year,
        f.product,
        {{ dbt.datediff('l.origination_month', 'f.snapshot_month', 'month') }} as months_on_book,
        max(case when f.days_past_due >= 90 then 1 else 0 end) over (
            partition by f.loan_id order by f.snapshot_month rows between unbounded preceding and current row
        ) as ever_defaulted
    from {{ ref('fct_loan_monthly') }} as f
    inner join {{ ref('dim_loan') }} as l
        on f.loan_id = l.loan_id
)

select
    vintage_year,
    product,
    months_on_book,
    count(*) as loans_observed,
    sum(ever_defaulted) as loans_ever_defaulted,
    avg(ever_defaulted * 1.0) as cumulative_default_rate
from history
group by 1, 2, 3
