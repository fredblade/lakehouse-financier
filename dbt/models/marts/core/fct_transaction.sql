-- Grain: one transaction. The client version is the one that was valid when it was posted.
select
    t.transaction_id,
    {{ date_key('t.posted_date') }} as date_key,
    t.posted_date,
    t.posted_at,
    c.client_key,
    a.client_id,
    t.account_id,
    t.category,
    t.channel,
    t.currency,
    t.amount,
    t.fx_rate,
    t.amount_cad,
    case when t.amount_cad >= 0 then 'entree' else 'sortie' end as direction,
    t.is_late
from {{ ref('stg_transactions') }} as t
inner join {{ ref('dim_account') }} as a
    on t.account_id = a.account_id
left join {{ ref('dim_client') }} as c
    on
        a.client_id = c.client_id
        and t.posted_at >= c.valid_from
        and (t.posted_at < c.valid_to or c.valid_to is null)
