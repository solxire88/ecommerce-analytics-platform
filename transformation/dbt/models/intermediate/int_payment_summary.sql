-- Payments summed per order
with payments as (
    select * from {{ ref('stg_payments') }}
),

summary as (
    select
        order_id,
        sum(payment_value)                              as total_payment,
        count(distinct payment_type)                    as payment_type_count,
        max(payment_installments)                       as max_installments,
        string_agg(distinct payment_type, ', ')         as payment_types
    from payments
    group by order_id
)

select * from summary
