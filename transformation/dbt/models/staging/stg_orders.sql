with source as (
    select * from {{ source('raw_olist', 'orders') }}
),

renamed as (
    select
        order_id,
        customer_id,
        order_status,
        timestamp_micros(cast(order_purchase_timestamp / 1000 as int64))    as order_purchased_at,
        timestamp_micros(cast(order_approved_at / 1000 as int64))           as order_approved_at,
        timestamp_micros(cast(order_delivered_carrier_date / 1000 as int64))  as order_delivered_carrier_at,
        timestamp_micros(cast(order_delivered_customer_date / 1000 as int64)) as order_delivered_customer_at,
        timestamp_micros(cast(order_estimated_delivery_date / 1000 as int64)) as order_estimated_delivery_at
    from source
    where order_id is not null
)

select * from renamed
