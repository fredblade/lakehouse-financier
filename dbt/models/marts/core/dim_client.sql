{{ config(post_hook="{{ apply_masking_policies() }}") }}

-- One row per client version. The first version is valid from the day the client joined, so that
-- activity on that day is attached to it.
with versions as (
    select
        stg.*,
        row_number() over (partition by stg.client_id order by stg.valid_from) as version_number
    from {{ ref('stg_clients') }} as stg
)

select
    client_key,
    client_id,
    version_number,
    first_name,
    last_name,
    email,
    birth_date,
    city,
    region,
    segment,
    risk_rating,
    client_since,
    case
        when version_number = 1 then cast(client_since as timestamp)
        else valid_from
    end as valid_from,
    valid_to,
    is_current
from versions
