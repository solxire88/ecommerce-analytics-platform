-- Share of each first-purchase month's customers who order again within 30, 90 and 180 days
-- A rate is null until every customer in the cohort has had the full window.
with orders as (
    select customer_key, order_date, customer_order_number
    from {{ ref('mart_orders') }}
    where is_valid = 1
),

last_day as (
    select max(order_date) as as_of_date from orders
),

customers as (
    select
        customer_key,
        min(order_date) as first_date,
        min(case when customer_order_number = 2 then order_date end) as second_date
    from orders
    group by customer_key
),

gaps as (
    select
        {{ month_start('first_date') }} as cohort_month,
        first_date,
        {{ dbt.datediff('first_date', 'second_date', 'day') }} as days_to_second
    from customers
),

cohorts as (
    select
        cohort_month,
        max(first_date)                                         as last_first_date,
        count(*)                                                as new_customers,
        avg(case when days_to_second <= 30 then 1.0 else 0 end)  as repeat_30d,
        avg(case when days_to_second <= 90 then 1.0 else 0 end)  as repeat_90d,
        avg(case when days_to_second <= 180 then 1.0 else 0 end) as repeat_180d
    from gaps
    group by cohort_month
)

select
    c.cohort_month,
    c.new_customers,
    case when {{ dbt.datediff('c.last_first_date', 'd.as_of_date', 'day') }} >= 30 then c.repeat_30d end as repeat_30d,
    case when {{ dbt.datediff('c.last_first_date', 'd.as_of_date', 'day') }} >= 90 then c.repeat_90d end as repeat_90d,
    case when {{ dbt.datediff('c.last_first_date', 'd.as_of_date', 'day') }} >= 180 then c.repeat_180d end as repeat_180d
from cohorts c
cross join last_day d
