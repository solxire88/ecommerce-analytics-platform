-- Customers grouped by the month of their first order, with how many ordered again
with customers as (
    select distinct
        customer_key,
        {{ month_start('date(first_order_at)') }} as cohort_month,
        total_orders
    from {{ ref('dim_customer') }}
    where first_order_at is not null
)

select
    cohort_month,
    count(*)                                        as customers,
    sum(case when total_orders > 1 then 1 else 0 end) as repeat_customers,
    {{ safe_divide('sum(case when total_orders > 1 then 1 else 0 end)', 'count(*)') }} * 100
                                                    as repeat_rate_pct
from customers
group by 1
order by 1
