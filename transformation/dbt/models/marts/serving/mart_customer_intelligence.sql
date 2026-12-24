-- Customer segments by order count and spend
with customers as (
    select * from {{ ref('dim_customer') }}
),

last_order_date as (
    select max(order_date) as max_date from {{ ref('fact_orders') }}
)

select
    c.customer_key,
    c.customer_city,
    c.customer_state,
    c.total_orders,
    c.total_spent,
    c.avg_order_value,
    c.first_order_at,
    c.last_order_at,
    c.customer_lifetime_days,
    date_diff(date((select max_date from last_order_date)), date(c.last_order_at), day) as recency_days,
    case
        when c.total_orders >= 5  then 'Champion'
        when c.total_orders >= 3  then 'Loyal'
        when c.total_orders >= 2  then 'Returning'
        else 'One-time'
    end                                     as customer_segment,
    case
        when c.total_spent >= 1000 then 'High Value'
        when c.total_spent >= 300  then 'Mid Value'
        else 'Low Value'
    end                                     as value_segment
from customers c
where c.customer_key is not null
