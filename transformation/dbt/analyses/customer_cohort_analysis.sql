-- Customers grouped by the month of their first order, with how many ordered again
with customers as (
    select
        customer_key,
        date_trunc(date(first_order_at), month) as cohort_month,
        total_orders
    from {{ ref('dim_customer') }}
    where first_order_at is not null
)

select
    cohort_month,
    count(*)                                        as customers,
    countif(total_orders > 1)                       as repeat_customers,
    {{ safe_divide('countif(total_orders > 1)', 'count(*)') }} * 100 as repeat_rate_pct
from customers
group by 1
order by 1
