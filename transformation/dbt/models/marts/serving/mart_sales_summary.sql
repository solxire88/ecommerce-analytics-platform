-- Sales per month, for dashboards
with fact_orders as (
    select * from {{ ref('fact_orders') }}
)

select
    {{ month_start('order_date') }}         as order_month,
    extract(year from order_date)           as year,
    extract(month from order_date)          as month,
    count(distinct order_id)                as total_orders,
    count(distinct customer_key)            as unique_customers,
    sum(total_order_value)                  as gross_revenue,
    sum(total_freight)                      as total_freight,
    sum(total_payment)                      as total_payment_received,
    avg(total_order_value)                  as avg_order_value,
    avg(delivery_days)                      as avg_delivery_days,
    sum(case when order_status = 'delivered' then 1 else 0 end) as delivered_orders,
    sum(case when order_status = 'canceled' then 1 else 0 end)  as canceled_orders,
    {{ safe_divide(
        "sum(case when order_status = 'delivered' then 1 else 0 end)",
        'count(distinct order_id)'
    ) }} * 100                                 as delivery_rate_pct
from fact_orders
where order_date is not null
group by 1, 2, 3
order by 1
