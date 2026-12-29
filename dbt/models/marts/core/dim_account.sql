select
    account_id,
    client_id,
    account_type,
    currency,
    opened_date
from {{ ref('stg_accounts') }}
