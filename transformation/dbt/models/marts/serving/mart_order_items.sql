-- One row per order item, with the order, product and seller attributes needed for filtering
with items as (
    select * from {{ ref('fact_order_items') }}
),

orders as (
    select * from {{ ref('mart_orders') }}
),

products as (
    select product_key, product_category from {{ ref('dim_product') }}
),

sellers as (
    select seller_key, seller_state from {{ ref('dim_seller') }}
)

select
    i.order_id,
    i.order_item_id,
    o.order_date,
    o.order_month,
    o.order_status,
    o.is_valid,
    o.customer_state,
    i.product_key,
    replace(coalesce(p.product_category, 'unknown'), '_', ' ') as product_category,
    i.seller_key,
    s.seller_state,
    i.price             as item_value,
    i.freight_value,
    i.total_item_value  as gmv,
    o.is_late,
    o.is_shipped_late,
    o.review_score
from items i
inner join orders o on i.order_id = o.order_id
left join products p on i.product_key = p.product_key
left join sellers s on i.seller_key = s.seller_key
