with source as (
    select * from {{ source('raw_olist', 'order_items') }}
),

renamed as (
    select
        order_id,
        order_item_id,
        product_id,
        seller_id,
        {{ nanos_to_timestamp('shipping_limit_date') }} as shipping_limit_at,
        cast(price as numeric)         as price,
        cast(freight_value as numeric) as freight_value
    from source
    where order_id is not null
)

select * from renamed
