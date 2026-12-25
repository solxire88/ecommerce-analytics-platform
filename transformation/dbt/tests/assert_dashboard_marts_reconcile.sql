-- The dashboard marts must agree with the core facts and with each other. Passes when no rows come back.
with totals as (
    select
        (select count(*) from {{ ref('fact_orders') }})                             as fact_orders,
        (select count(*) from {{ ref('mart_orders') }})                             as mart_orders,
        (select count(*) from {{ ref('fact_order_items') }})                        as fact_items,
        (select count(*) from {{ ref('mart_order_items') }})                        as mart_items,
        (select count(*) from {{ ref('fact_payments') }})                           as fact_payments,
        (select count(*) from {{ ref('mart_payments') }})                           as mart_payments,
        (select sum(gmv) from {{ ref('mart_orders') }} where is_valid = 1)          as order_gmv,
        (select sum(gmv) from {{ ref('mart_order_items') }} where is_valid = 1)     as item_gmv,
        (select sum(gmv) from {{ ref('mart_seller_scorecard') }})                   as seller_gmv,
        (select count(distinct customer_key) from {{ ref('mart_orders') }} where is_valid = 1) as buyers,
        (select count(*) from {{ ref('mart_customer_intelligence') }})              as customers,
        (select sum(new_customers) from {{ ref('mart_customer_cohorts') }})         as cohort_customers
)

select *
from totals
where fact_orders != mart_orders
   or fact_items != mart_items
   or fact_payments != mart_payments
   or abs(order_gmv - item_gmv) > 0.01
   or abs(order_gmv - seller_gmv) > 0.01
   or buyers != customers
   or buyers != cohort_customers
