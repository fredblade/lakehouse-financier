select
    loan_id,
    client_id,
    product,
    principal,
    annual_rate,
    term_months,
    origination_date,
    {{ month_of('origination_date') }} as origination_month,
    extract(year from origination_date) as vintage_year
from {{ ref('stg_loans') }}
