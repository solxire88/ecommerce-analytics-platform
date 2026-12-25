-- One row per payment, with the order attributes needed for filtering
with payments as (
    select * from {{ ref('fact_payments') }}
),

orders as (
    select * from {{ ref('mart_orders') }}
)

select
    p.order_id,
    p.payment_sequential,
    o.order_date,
    o.order_month,
    o.order_status,
    o.is_valid,
    o.customer_state,
    replace(p.payment_type, '_', ' ')   as payment_type,
    p.payment_installments              as installments,
    p.payment_value
from payments p
inner join orders o on p.order_id = o.order_id
