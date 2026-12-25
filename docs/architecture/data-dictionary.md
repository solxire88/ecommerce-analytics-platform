# Data dictionary

Datasets in BigQuery project `olist-platform` (region `asia-southeast1`).

## raw_olist
Parquet loaded as-is. Timestamps arrive as epoch nanoseconds. Source typos `product_name_lenght` and `product_description_lenght` are kept here and fixed in staging.

## stg_olist (views)

| Model | Grain | Notes |
|---|---|---|
| `stg_orders` | order | `order_id`, `customer_id`, `order_status`, `order_purchased_at`, `order_approved_at`, `order_delivered_carrier_at`, `order_delivered_customer_at`, `order_estimated_delivery_at` |
| `stg_customers` | customer_id | `customer_unique_id`, `customer_zip_code_prefix`, `customer_city`, `customer_state` |
| `stg_order_items` | order item | `order_id`, `order_item_id`, `product_id`, `seller_id`, `shipping_limit_at`, `price`, `freight_value` |
| `stg_payments` | payment | `order_id`, `payment_sequential`, `payment_type`, `payment_installments`, `payment_value` |
| `stg_products` | product | `product_category` = English name, else original, else `unknown`; length typos fixed; photos qty, weight, dimensions |
| `stg_sellers` | seller | zip prefix, city, state |
| `stg_order_reviews` | review | `review_id`, `order_id`, `review_score`, comment title and message, `review_created_at`, `review_answered_at` |

Timestamp conversion: `timestamp_micros(cast(x / 1000 as int64))`.

## Intermediate (ephemeral, no tables)

| Model | Content |
|---|---|
| `int_order_enriched` | orders + customers + per-order item totals (`total_items`, `total_price`, `total_freight`) |
| `int_payment_summary` | per order `total_payment`, `payment_type_count`, `max_installments`, `payment_types` |
| `int_customer_metrics` | per `customer_unique_id`: orders, spend, AOV, first/last order, lifetime days. Valid orders only (see [definitions](#definitions)) |

## mart_olist — core

### fact_orders (one row per order)
`order_id`, `customer_id`, `customer_key`, `order_date`, status and timestamps, `total_items`, `total_price`, `total_freight`, `total_order_value` (price + freight), `total_payment`, `payment_types`, `max_installments`, `delivery_days` (delivery date minus purchase date; null when there is no delivery date). Also carries `order_delivered_carrier_at`.

### fact_order_items
`order_id`, `order_item_id`, `product_key`, `seller_key`, `shipping_limit_at`, `price`, `freight_value`, `total_item_value`.

### fact_payments
`order_id`, `payment_sequential`, `payment_type`, `payment_installments`, `payment_value`.

### fact_reviews (one row per review)
`review_id`, `order_id`, `review_score`, `review_created_at`, `review_answered_at`, `has_comment`.

### Dimensions
| Table | Key | Attributes |
|---|---|---|
| `dim_customer` | `customer_id` | `customer_key` (= `customer_unique_id`), city, state, lifetime metrics of the person |
| `dim_product` | `product_key` | category, photos, weight, dimensions |
| `dim_seller` | `seller_key` (= `seller_id`) | city, state, zip prefix |
| `dim_date` | `date_actual` | year, quarter, month, week_of_year, day_of_week, month_name, year_month. Range 2016-01-01 to 2019-12-31 |

## mart_olist — serving

| Table | Grain | Key measures |
|---|---|---|
| `mart_sales_summary` | month | `total_orders`, `unique_customers`, `gross_revenue`, `total_freight`, `total_payment_received`, `avg_order_value`, `avg_delivery_days`, `delivered_orders`, `canceled_orders`, `delivery_rate_pct` |
| `mart_product_performance` | category × product × year, delivered orders only | `total_orders`, `total_revenue`, `total_freight`, `total_gmv`, `avg_price`, `units_sold` |
| `mart_customer_intelligence` | person (`customer_key`) with a valid order, latest address | `recency_days` (days before the last valid order in the data), `customer_segment`, `value_segment` |
| `mart_orders` | order | `is_valid`, `is_delivered`, `is_late`, `is_shipped_late`, `gmv`, `paid_value`, `review_score`, `customer_order_number`, `delivery_days`, `promised_days`, `days_after_promise`, `approval_days`, `handling_days`, `transit_days`, `purchase_hour` |
| `mart_order_items` | order item | `item_value`, `freight_value`, `gmv`, `product_category`, `seller_state`, `customer_state`, order flags and review score |
| `mart_payments` | payment | `payment_type`, `installments`, `payment_value`, order date, status and state |
| `mart_seller_scorecard` | seller with a valid order | `orders`, `gmv`, `gmv_share`, `gmv_tier`, `avg_review_score`, `late_delivery_rate`, `late_shipping_rate`, `days_since_last_order`, `seller_status` |
| `mart_customer_cohorts` | first-order month | `new_customers`, `repeat_30d`, `repeat_90d`, `repeat_180d` (null until the whole cohort has had the full window) |

The dashboard tables are not partitioned: BigQuery sandbox partitions expire 60 days after the partition date, which would remove the 2017 and 2018 data at once.

## Definitions

| Term | Rule |
|---|---|
| Valid order | Not `canceled` or `unavailable`, and at least one item |
| GMV | Item price + freight on valid orders. Customer spend, not Olist revenue |
| Delivered | Status `delivered` with a delivery date |
| Late | Delivered on a later date than promised |
| Seller shipped late | The carrier received the parcel after the latest shipping limit of the order's items |
| Review score | Latest review of the order |
| New / repeat order | First / later valid order of the same person (`customer_unique_id`) |
| Recency | Counted from the last valid order in the data, never from the current date |

| `seller_status` | Rule (first match) |
|---|---|
| Inactive | no order in the last 90 days |
| Too few orders | under 30 orders |
| Needs action | review score under 3.8, or more than 15% of orders shipped late |
| Healthy | otherwise |

Segment rules:

| `customer_segment` | Rule |
|---|---|
| Champion | ≥ 5 orders |
| Loyal | ≥ 3 |
| Returning | ≥ 2 |
| One-time | otherwise |

| `value_segment` | Rule |
|---|---|
| High Value | total spent ≥ 1000 |
| Mid Value | ≥ 300 |
| Low Value | otherwise |
