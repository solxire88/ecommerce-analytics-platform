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
| `int_customer_metrics` | per `customer_unique_id`: orders, spend, AOV, first/last order, lifetime days. Excludes canceled and unavailable orders |

## mart_olist — core

### fact_orders (one row per order)
`order_id`, `customer_id`, `customer_key`, `order_date`, status and timestamps, `total_items`, `total_price`, `total_freight`, `total_order_value` (price + freight), `total_payment`, `payment_types`, `max_installments`, `delivery_days` (delivered, else estimated, minus purchase date).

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
| `mart_customer_intelligence` | person (`customer_key`), latest address | `recency_days`, `customer_segment`, `value_segment` |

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
