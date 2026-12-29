select
    a.client_id,
    a.valid_from
from {{ ref('dim_client') }} as a
inner join {{ ref('dim_client') }} as b
    on
        a.client_id = b.client_id
        and a.client_key <> b.client_key
        and a.valid_from < coalesce(b.valid_to, cast('9999-12-31' as timestamp))
        and b.valid_from < coalesce(a.valid_to, cast('9999-12-31' as timestamp))
