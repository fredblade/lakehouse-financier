select
    d.date_day,
    d.iso_day_of_week,
    d.is_holiday,
    count(f.transaction_id) as transaction_count,
    coalesce(sum(case when f.amount_cad < 0 then -f.amount_cad else 0 end), 0) as outflow_cad
from {{ ref('dim_date') }} as d
inner join {{ ref('fct_transaction') }} as f
    on d.date_key = f.date_key
group by 1, 2, 3
