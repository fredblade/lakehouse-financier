select
    transaction_id,
    account_id,
    cast(posted_at as timestamp) as posted_at,
    cast(posted_date as date) as posted_date,
    amount,
    currency,
    fx_rate,
    amount_cad,
    category,
    channel,
    is_late
from {{ source('raw', 'transactions') }}
