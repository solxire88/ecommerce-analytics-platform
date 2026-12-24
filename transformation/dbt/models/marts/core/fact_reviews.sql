-- One row per review
select
    review_id,
    order_id,
    review_score,
    review_created_at,
    review_answered_at,
    review_comment_message is not null as has_comment
from {{ ref('stg_order_reviews') }}
