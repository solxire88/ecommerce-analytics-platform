-- Order metrics per unique customer
with orders as (
    select * from {{ ref('int_order_enriched') }}
),

metrics as (
    select
        customer_unique_id,
        customer_city,
        customer_state,
        count(distinct order_id)                        as total_orders,
        sum(total_price)                                as total_spent,
        avg(total_price)                                as avg_order_value,
        min(order_purchased_at)                         as first_order_at,
        max(order_purchased_at)                         as last_order_at,
        date_diff(
            date(max(order_purchased_at)),
            date(min(order_purchased_at)),
            day
        )                                               as customer_lifetime_days
    from orders
    where order_status not in ('canceled', 'unavailable')
    group by customer_unique_id, customer_city, customer_state
)

select * from metrics
