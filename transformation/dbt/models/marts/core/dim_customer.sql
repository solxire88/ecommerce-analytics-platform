with customers as (
    select * from {{ ref('stg_customers') }}
),
metrics as (
    select * from {{ ref('int_customer_metrics') }}
)

select
    c.customer_unique_id                        as customer_key,
    c.customer_id,
    c.customer_city,
    c.customer_state,
    coalesce(m.total_orders, 0)                 as total_orders,
    coalesce(m.total_spent, 0)                  as total_spent,
    coalesce(m.avg_order_value, 0)              as avg_order_value,
    m.first_order_at,
    m.last_order_at,
    coalesce(m.customer_lifetime_days, 0)       as customer_lifetime_days
from customers c
left join metrics m using (customer_unique_id)
