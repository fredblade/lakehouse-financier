-- Grain: one loan per month. Income and funding cost are monthly estimates on the closing balance.
select
    s.loan_id,
    l.client_id,
    c.client_key,
    l.product,
    s.snapshot_month,
    {{ date_key('s.snapshot_month') }} as date_key,
    s.balance,
    s.days_past_due,
    case
        when s.days_past_due >= 90 then 'defaut'
        when s.days_past_due >= 30 then 'surveillance'
        else 'sain'
    end as loan_stage,
    s.balance * l.annual_rate / 12 as interest_income,
    s.balance * r.policy_rate / 12 as funding_cost
from {{ ref('stg_loan_snapshots') }} as s
inner join {{ ref('dim_loan') }} as l
    on s.loan_id = l.loan_id
left join {{ ref('stg_daily_rates') }} as r
    on s.snapshot_month = r.rate_date
left join {{ ref('dim_client') }} as c
    on
        l.client_id = c.client_id
        and cast(s.snapshot_month as timestamp) >= c.valid_from
        and (cast(s.snapshot_month as timestamp) < c.valid_to or c.valid_to is null)
