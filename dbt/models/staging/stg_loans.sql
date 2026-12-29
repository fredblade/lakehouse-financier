select
    loan_id,
    client_id,
    product,
    principal,
    annual_rate,
    term_months,
    cast(origination_date as date) as origination_date
from {{ source('raw', 'loans') }}
