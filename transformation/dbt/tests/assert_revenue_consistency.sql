-- Returns rows that break the money rules. The test passes when no rows come back.
-- 1. Order value must equal item price plus freight.
-- 2. Order totals must match the sum of their order items.
with orders as (
    select order_id, total_price, total_freight, total_order_value
    from {{ ref('fact_orders') }}
),

items as (
    select
        order_id,
        sum(price)          as item_price,
        sum(freight_value)  as item_freight
    from {{ ref('fact_order_items') }}
    group by order_id
)

select
    o.order_id
from orders o
left join items i using (order_id)
where abs(o.total_order_value - (o.total_price + o.total_freight)) > 0.01
   or abs(o.total_price   - coalesce(i.item_price, 0))   > 0.01
   or abs(o.total_freight - coalesce(i.item_freight, 0)) > 0.01
