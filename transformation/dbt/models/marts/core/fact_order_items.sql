with items as (
    select * from {{ ref('stg_order_items') }}
)

select
    order_id,
    order_item_id,
    product_id      as product_key,
    seller_id       as seller_key,
    shipping_limit_at,
    price,
    freight_value,
    price + freight_value   as total_item_value
from items
