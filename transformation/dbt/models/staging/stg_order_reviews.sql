with source as (
    select * from {{ source('raw_olist', 'order_reviews') }}
),

renamed as (
    select
        review_id,
        order_id,
        cast(review_score as int64)                                             as review_score,
        review_comment_title,
        review_comment_message,
        timestamp_micros(cast(review_creation_date / 1000 as int64))            as review_created_at,
        timestamp_micros(cast(review_answer_timestamp / 1000 as int64))         as review_answered_at
    from source
    where review_id is not null
      and order_id is not null
)

select * from renamed
