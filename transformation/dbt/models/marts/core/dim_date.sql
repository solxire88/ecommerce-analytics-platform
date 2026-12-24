with date_spine as (
    select date_day as date_actual
    from unnest(
        generate_date_array('2016-01-01', '2019-12-31', interval 1 day)
    ) as date_day
)

select
    date_actual,
    extract(year from date_actual)          as year,
    extract(quarter from date_actual)       as quarter,
    extract(month from date_actual)         as month,
    extract(week from date_actual)          as week_of_year,
    extract(dayofweek from date_actual)     as day_of_week,
    format_date('%B', date_actual)          as month_name,
    format_date('%Y-%m', date_actual)       as year_month
from date_spine
