with orders as (
    select * from {{ ref('int_order_enriched') }}
),
payments as (
    select * from {{ ref('int_payment_summary') }}
)

select
    o.order_id,
    o.customer_id,
    o.customer_unique_id                        as customer_key,
    date(o.order_purchased_at)                  as order_date,
    o.order_status,
    o.order_purchased_at,
    o.order_approved_at,
    o.order_delivered_customer_at,
    o.order_estimated_delivery_at,
    o.total_items,
    o.total_price,
    o.total_freight,
    o.total_price + o.total_freight             as total_order_value,
    coalesce(p.total_payment, 0)                as total_payment,
    coalesce(p.payment_types, 'unknown')        as payment_types,
    coalesce(p.max_installments, 0)             as max_installments,
    {{ dbt.datediff(
        'date(o.order_purchased_at)',
        'coalesce(date(o.order_delivered_customer_at), date(o.order_estimated_delivery_at))',
        'day'
    ) }}                                        as delivery_days
from orders o
left join payments p using (order_id)
