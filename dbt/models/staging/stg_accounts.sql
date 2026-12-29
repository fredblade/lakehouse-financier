select
    account_id,
    client_id,
    account_type,
    currency,
    cast(opened_date as date) as opened_date
from {{ source('raw', 'accounts') }}
