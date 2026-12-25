with source as (
    select * from {{ source('raw_olist', 'orders') }}
),

renamed as (
    select
        order_id,
        customer_id,
        order_status,
        {{ nanos_to_timestamp('order_purchase_timestamp') }} as order_purchased_at,
        {{ nanos_to_timestamp('order_approved_at') }} as order_approved_at,
        {{ nanos_to_timestamp('order_delivered_carrier_date') }} as order_delivered_carrier_at,
        {{ nanos_to_timestamp('order_delivered_customer_date') }} as order_delivered_customer_at,
        {{ nanos_to_timestamp('order_estimated_delivery_date') }} as order_estimated_delivery_at
    from source
    where order_id is not null
)

select * from renamed
