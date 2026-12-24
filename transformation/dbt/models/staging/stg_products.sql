with source as (
    select * from {{ source('raw_olist', 'products') }}
),
translation as (
    select * from {{ source('raw_olist', 'product_category_translation') }}
),

renamed as (
    select
        p.product_id,
        coalesce(t.product_category_name_english, p.product_category_name, 'unknown') as product_category,
        p.product_name_lenght      as product_name_length,
        p.product_description_lenght as product_description_length,
        p.product_photos_qty,
        cast(p.product_weight_g as numeric)    as product_weight_g,
        cast(p.product_length_cm as numeric)   as product_length_cm,
        cast(p.product_height_cm as numeric)   as product_height_cm,
        cast(p.product_width_cm as numeric)    as product_width_cm
    from source p
    left join translation t using (product_category_name)
    where p.product_id is not null
)

select * from renamed
