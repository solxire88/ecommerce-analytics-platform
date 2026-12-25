-- Order metrics per unique customer
with orders as (
    select * from {{ ref('int_order_enriched') }}
),

metrics as (
    select
        customer_unique_id,
        count(distinct order_id)                        as total_orders,
        sum(total_price)                                as total_spent,
        avg(total_price)                                as avg_order_value,
        min(order_purchased_at)                         as first_order_at,
        max(order_purchased_at)                         as last_order_at,
        {{ dbt.datediff('date(min(order_purchased_at))', 'date(max(order_purchased_at))', 'day') }}
                                                        as customer_lifetime_days
    from orders
    where order_status not in ('canceled', 'unavailable')
      and total_items > 0
    group by customer_unique_id
)

select * from metrics
