-- Revenue and volume per category and product
with items as (
    select * from {{ ref('fact_order_items') }}
),
products as (
    select * from {{ ref('dim_product') }}
),
orders as (
    select order_id, order_status, order_date
    from {{ ref('fact_orders') }}
)

select
    p.product_category,
    p.product_key,
    extract(year from o.order_date)             as year,
    count(distinct i.order_id)                  as total_orders,
    sum(i.price)                                as total_revenue,
    sum(i.freight_value)                        as total_freight,
    sum(i.total_item_value)                     as total_gmv,
    avg(i.price)                                as avg_price,
    count(i.order_item_id)                      as units_sold
from items i
left join products p on i.product_key = p.product_key
left join orders o on i.order_id = o.order_id
where o.order_status = 'delivered'
group by 1, 2, 3
