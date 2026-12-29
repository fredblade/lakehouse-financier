with monthly as (
    select
        {{ month_of('f.posted_date') }} as month_start,
        c.segment,
        count(*) as transaction_count,
        sum(case when f.amount_cad > 0 then f.amount_cad else 0 end) as inflow_cad,
        sum(case when f.amount_cad < 0 then -f.amount_cad else 0 end) as outflow_cad,
        sum(f.amount_cad) as net_cad
    from {{ ref('fct_transaction') }} as f
    inner join {{ ref('dim_client') }} as c
        on f.client_key = c.client_key
    group by 1, 2
)

select
    month_start,
    segment,
    transaction_count,
    inflow_cad,
    outflow_cad,
    net_cad,
    avg(net_cad) over (
        partition by segment order by month_start rows between 2 preceding and current row
    ) as net_cad_rolling_3m,
    sum(net_cad) over (partition by segment order by month_start) as net_cad_cumulative,
    outflow_cad / nullif(lag(outflow_cad) over (partition by segment order by month_start), 0) - 1
        as outflow_change_mom,
    outflow_cad / nullif(lag(outflow_cad, 12) over (partition by segment order by month_start), 0) - 1
        as outflow_change_yoy
from monthly
