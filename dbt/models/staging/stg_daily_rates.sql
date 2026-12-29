select
    cast(rate_date as date) as rate_date,
    usd_cad,
    eur_cad,
    policy_rate / 100.0 as policy_rate
from {{ source('raw', 'daily_rates') }}
