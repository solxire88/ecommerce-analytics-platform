with date_spine as (
    {{ date_spine_days('2016-01-01', '2019-12-31') }}
)

select
    date_actual,
    extract(year from date_actual)          as year,
    extract(quarter from date_actual)       as quarter,
    extract(month from date_actual)         as month,
    extract(week from date_actual)          as week_of_year,
    {{ day_of_week('date_actual') }}          as day_of_week,
    {{ format_day('date_actual', '%B') }}     as month_name,
    {{ format_day('date_actual', '%Y-%m') }}  as year_month
from date_spine
