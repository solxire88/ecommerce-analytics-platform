-- Customer segments by order count and spend
-- dim_customer has one row per customer_id. Keep one per person: the latest order's address.
with ranked as (
    select
        d.*,
        row_number() over (
            partition by d.customer_key
            order by o.order_purchased_at desc, d.customer_id
        ) as recency_rank
    from {{ ref('dim_customer') }} d
    left join {{ ref('fact_orders') }} o on d.customer_id = o.customer_id
),

customers as (
    select * from ranked where recency_rank = 1
),

last_order_date as (
    select max(order_date) as max_date from {{ ref('fact_orders') }}
)

select
    c.customer_key,
    c.customer_city,
    c.customer_state,
    c.total_orders,
    c.total_spent,
    c.avg_order_value,
    c.first_order_at,
    c.last_order_at,
    c.customer_lifetime_days,
    {{ dbt.datediff('date(c.last_order_at)', '(select max_date from last_order_date)', 'day') }} as recency_days,
    case
        when c.total_orders >= 5  then 'Champion'
        when c.total_orders >= 3  then 'Loyal'
        when c.total_orders >= 2  then 'Returning'
        else 'One-time'
    end                                     as customer_segment,
    case
        when c.total_spent >= 1000 then 'High Value'
        when c.total_spent >= 300  then 'Mid Value'
        else 'Low Value'
    end                                     as value_segment
from customers c
where c.customer_key is not null
