-- One row per order, with delivery, review and repeat-purchase facts
-- 1/0 flags are integers so that avg(flag) is a rate. They are null when the question does not apply.
with orders as (
    select
        *,
        case
            when order_status not in ('canceled', 'unavailable') and total_items > 0 then 1
            else 0
        end as is_valid
    from {{ ref('fact_orders') }}
),

customers as (
    select customer_id, customer_state from {{ ref('dim_customer') }}
),

items as (
    select
        order_id,
        count(distinct seller_key)  as seller_count,
        max(shipping_limit_at)      as shipping_limit_at
    from {{ ref('fact_order_items') }}
    group by order_id
),

-- 547 orders have more than one review: keep the latest answer
reviews as (
    select
        order_id,
        review_score,
        row_number() over (
            partition by order_id
            order by review_answered_at desc, review_id
        ) as recency_rank
    from {{ ref('fact_reviews') }}
),

joined as (
    select
        o.*,
        c.customer_state,
        i.seller_count,
        i.shipping_limit_at,
        r.review_score,
        case
            when o.order_status = 'delivered' and o.order_delivered_customer_at is not null then 1
            else 0
        end as is_delivered,
        row_number() over (
            partition by o.customer_key, o.is_valid
            order by o.order_purchased_at, o.order_id
        ) as order_number
    from orders o
    left join customers c on o.customer_id = c.customer_id
    left join items i on o.order_id = i.order_id
    left join reviews r on o.order_id = r.order_id and r.recency_rank = 1
)

select
    order_id,
    customer_key,
    customer_state,
    order_date,
    {{ month_start('order_date') }}         as order_month,
    extract(hour from order_purchased_at)   as purchase_hour,
    order_status,
    is_valid,
    is_delivered,
    case when is_valid = 1 then order_number end as customer_order_number,
    total_items,
    coalesce(seller_count, 0)               as seller_count,
    total_price                             as item_value,
    total_freight                           as freight_value,
    total_order_value                       as gmv,
    total_payment                           as paid_value,
    review_score,

    -- Delivery: only for delivered orders
    case when is_delivered = 1 then delivery_days end as delivery_days,
    case when is_delivered = 1 then
        {{ dbt.datediff('date(order_purchased_at)', 'date(order_estimated_delivery_at)', 'day') }}
    end                                     as promised_days,
    case when is_delivered = 1 then
        {{ dbt.datediff('date(order_estimated_delivery_at)', 'date(order_delivered_customer_at)', 'day') }}
    end                                     as days_after_promise,
    case
        when is_delivered = 0 then null
        when date(order_delivered_customer_at) > date(order_estimated_delivery_at) then 1
        else 0
    end                                     as is_late,
    case
        when is_delivered = 0 or order_delivered_carrier_at is null then null
        when order_delivered_carrier_at > shipping_limit_at then 1
        else 0
    end                                     as is_shipped_late,

    -- Stage durations. A few source timestamps are out of order, so a stage can be negative.
    case when is_delivered = 1 then
        {{ dbt.datediff('order_purchased_at', 'order_approved_at', 'hour') }} / 24.0
    end                                     as approval_days,
    case when is_delivered = 1 then
        {{ dbt.datediff('order_approved_at', 'order_delivered_carrier_at', 'hour') }} / 24.0
    end                                     as handling_days,
    case when is_delivered = 1 then
        {{ dbt.datediff('order_delivered_carrier_at', 'order_delivered_customer_at', 'hour') }} / 24.0
    end                                     as transit_days
from joined
