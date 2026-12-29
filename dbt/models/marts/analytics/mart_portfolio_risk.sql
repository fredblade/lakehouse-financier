-- Expected loss = PD x LGD x exposure, on the latest month. Loans in default have PD = 1.
with latest as (
    select f.*
    from {{ ref('fct_loan_monthly') }} as f
    where f.snapshot_month = (select max(m.snapshot_month) from {{ ref('fct_loan_monthly') }} as m)
),

scored as (
    select
        l.loan_id,
        l.product,
        c.risk_rating,
        l.balance,
        l.days_past_due,
        case
            when l.days_past_due >= 90 then 1.0
            when l.days_past_due >= 30 then {{ var('pd_watch') }}
            {% for rating, pd in var('pd_by_rating').items() %}
                when c.risk_rating = '{{ rating }}' then {{ pd }}
            {% endfor %}
        end as probability_default,
        case l.product
            {% for product, lgd in var('lgd_by_product').items() %}
                when '{{ product }}' then {{ lgd }}
            {% endfor %}
        end as loss_given_default
    from latest as l
    inner join {{ ref('dim_client') }} as c
        on l.client_id = c.client_id and c.is_current
    where l.balance > 0
)

select
    product,
    risk_rating,
    count(*) as loan_count,
    sum(balance) as exposure_cad,
    sum(case when days_past_due >= 30 then balance else 0 end) as exposure_30_plus_cad,
    sum(case when days_past_due >= 90 then balance else 0 end) as exposure_90_plus_cad,
    sum(probability_default * loss_given_default * balance) as expected_loss_cad,
    sum(probability_default * loss_given_default * balance) / nullif(sum(balance), 0) as expected_loss_rate
from scored
group by 1, 2
