with days as (
    {{ date_spine_days(var('calendar_start'), var('calendar_end')) }}
)

select
    {{ date_key('days.date_day') }} as date_key,
    days.date_day,
    extract(year from days.date_day) as year_number,
    extract(quarter from days.date_day) as quarter_number,
    extract(month from days.date_day) as month_number,
    {{ month_of('days.date_day') }} as month_start,
    {{ iso_weekday('days.date_day') }} as iso_day_of_week,
    {{ iso_weekday('days.date_day') }} in (6, 7) as is_weekend,
    holidays.holiday_date is not null as is_holiday,
    holidays.holiday_name
from days
left join {{ ref('quebec_holidays') }} as holidays
    on days.date_day = holidays.holiday_date
