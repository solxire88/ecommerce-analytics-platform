-- One row per seller with at least one valid order
with items as (
    select * from {{ ref('mart_order_items') }}
    where is_valid = 1
),

-- One row per seller and order, so that orders with many items do not weigh more
seller_orders as (
    select
        seller_key,
        seller_state,
        order_id,
        order_date,
        max(is_late)            as is_late,
        max(is_shipped_late)    as is_shipped_late,
        max(review_score)       as review_score,
        sum(gmv)                as gmv
    from items
    group by seller_key, seller_state, order_id, order_date
),

last_day as (
    select max(order_date) as as_of_date from seller_orders
),

totals as (
    select
        seller_key,
        seller_state,
        min(order_date)                             as first_order_date,
        max(order_date)                             as last_order_date,
        count(*)                                    as orders,
        sum(gmv)                                    as gmv,
        avg(review_score)                           as avg_review_score,
        avg(is_late)                                as late_delivery_rate,
        avg(is_shipped_late)                        as late_shipping_rate
    from seller_orders
    group by seller_key, seller_state
),

ranked as (
    select
        t.*,
        {{ dbt.datediff('t.last_order_date', 'd.as_of_date', 'day') }} as days_since_last_order,
        row_number() over (order by t.gmv desc, t.seller_key)           as gmv_rank,
        count(*) over ()                                                as seller_count,
        sum(t.gmv) over ()                                              as all_gmv
    from totals t
    cross join last_day d
)

select
    seller_key,
    substr(seller_key, 1, 8)    as seller_code,
    seller_state,
    first_order_date,
    last_order_date,
    days_since_last_order,
    orders,
    gmv,
    gmv / all_gmv               as gmv_share,
    gmv_rank,
    case
        when gmv_rank <= seller_count * 0.01 then '1. Top 1%'
        when gmv_rank <= seller_count * 0.10 then '2. Next 9%'
        when gmv_rank <= seller_count * 0.50 then '3. Next 40%'
        else '4. Bottom 50%'
    end                         as gmv_tier,
    avg_review_score,
    late_delivery_rate,
    late_shipping_rate,
    case
        when days_since_last_order > 90 then 'Inactive'
        when orders < 30 then 'Too few orders'
        -- rounded: BigQuery's avg can return 0.15000000000000002 for exactly 15%
        when round(avg_review_score, 6) < 3.8 or round(late_shipping_rate, 6) > 0.15 then 'Needs action'
        else 'Healthy'
    end                         as seller_status
from ranked
