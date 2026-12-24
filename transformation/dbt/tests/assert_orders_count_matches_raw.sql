-- Fails (returns one row) when the order fact has a different count from the raw table.
with raw_count as (
    select count(distinct order_id) as n
    from {{ source('raw_olist', 'orders') }}
    where order_id is not null
),

fact_count as (
    select count(*) as n
    from {{ ref('fact_orders') }}
)

select
    r.n as raw_orders,
    f.n as fact_orders
from raw_count r
cross join fact_count f
where r.n != f.n
