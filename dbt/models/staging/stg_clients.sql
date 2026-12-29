select
    client_key,
    client_id,
    first_name,
    last_name,
    email,
    cast(birth_date as date) as birth_date,
    city,
    region,
    segment,
    risk_rating,
    cast(client_since as date) as client_since,
    cast(valid_from as timestamp) as valid_from,
    cast(valid_to as timestamp) as valid_to,
    is_current
from {{ source('raw', 'clients') }}
