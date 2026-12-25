-- Orders joined with customers and item totals
-- Ephemeral: inlined as a CTE, no table
with orders as (
    select * from {{ ref('stg_orders') }}
),

customers as (
    select * from {{ ref('stg_customers') }}
),

order_items as (
    select
        order_id,
        count(*)                    as total_items,
        sum(price)                  as total_price,
        sum(freight_value)          as total_freight
    from {{ ref('stg_order_items') }}
    group by order_id
),

enriched as (
    select
        o.order_id,
        o.customer_id,
        o.order_status,
        o.order_purchased_at,
        o.order_approved_at,
        o.order_delivered_carrier_at,
        o.order_delivered_customer_at,
        o.order_estimated_delivery_at,
        c.customer_unique_id,
        c.customer_city,
        c.customer_state,
        coalesce(i.total_items, 0)   as total_items,
        coalesce(i.total_price, 0)   as total_price,
        coalesce(i.total_freight, 0) as total_freight
    from orders o
    left join customers c using (customer_id)
    left join order_items i using (order_id)
)

select * from enriched
