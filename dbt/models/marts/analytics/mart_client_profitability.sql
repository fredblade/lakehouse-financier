-- Risk-adjusted contribution per client over the last 12 months of data.
with bounds as (
    select {{ dbt.dateadd('month', -12, 'max(posted_date)') }} as since
    from {{ ref('fct_transaction') }}
),

card as (
    select
        f.client_id,
        sum(case when f.category = 'frais' then -f.amount_cad else 0 end) as fee_income,
        sum(case when f.channel = 'carte' then -f.amount_cad else 0 end)
        * {{ var('interchange_rate') }} as interchange_income
    from {{ ref('fct_transaction') }} as f
    cross join bounds as b
    where f.posted_date > b.since
    group by 1
),

lending as (
    select
        m.client_id,
        sum(m.interest_income) as interest_income,
        sum(m.funding_cost) as funding_cost
    from {{ ref('fct_loan_monthly') }} as m
    cross join bounds as b
    where m.snapshot_month > b.since
    group by 1
),

risk as (
    select
        m.client_id,
        sum(
            m.balance
            * case l.product
                {% for product, lgd in var('lgd_by_product').items() %}
                    when '{{ product }}' then {{ lgd }}
                {% endfor %}
            end
            * case
                when m.days_past_due >= 90 then 1.0
                when m.days_past_due >= 30 then {{ var('pd_watch') }}
                {% for rating, pd in var('pd_by_rating').items() %}
                    when c.risk_rating = '{{ rating }}' then {{ pd }}
                {% endfor %}
            end
        ) as expected_loss
    from {{ ref('fct_loan_monthly') }} as m
    inner join {{ ref('dim_loan') }} as l
        on m.loan_id = l.loan_id
    inner join {{ ref('dim_client') }} as c
        on m.client_id = c.client_id and c.is_current
    where m.snapshot_month = (select max(x.snapshot_month) from {{ ref('fct_loan_monthly') }} as x)
    group by 1
),

combined as (
    select
        c.client_id,
        c.segment,
        c.risk_rating,
        c.region,
        coalesce(lending.interest_income, 0) as interest_income,
        coalesce(lending.funding_cost, 0) as funding_cost,
        coalesce(card.fee_income, 0) as fee_income,
        coalesce(card.interchange_income, 0) as interchange_income,
        coalesce(risk.expected_loss, 0) as expected_loss
    from {{ ref('dim_client') }} as c
    left join card on c.client_id = card.client_id
    left join lending on c.client_id = lending.client_id
    left join risk on c.client_id = risk.client_id
    where c.is_current
),

scored as (
    select
        combined.*,
        interest_income - funding_cost + fee_income + interchange_income - expected_loss as profit_cad
    from combined
)

select
    scored.*,
    ntile(10) over (order by profit_cad desc, client_id) as profit_decile,
    sum(profit_cad) over (order by profit_cad desc, client_id rows between unbounded preceding and current row)
    / nullif(sum(profit_cad) over (), 0) as cumulative_profit_share
from scored
