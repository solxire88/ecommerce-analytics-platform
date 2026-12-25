"""Every dashboard and card. Change this file, then run build_dashboard.py again."""
from cards import (AMBER, BLUE, COUNT, GREY, MONEY, MONEY_CENTS, ONE_DECIMAL, PERCENT, RED, TEAL,
                   TWO_DECIMALS, Card, Dashboard, chart, columns, table)

# Shared FROM and WHERE clauses. BigQuery field filters need the backticks and no table alias.

ORDERS = "from `mart_olist.mart_orders`\nwhere is_valid = 1 [[and {{order_date}}]] [[and {{customer_state}}]]"
DELIVERED = ORDERS.replace("is_valid", "is_delivered")
ITEMS = ("from `mart_olist.mart_order_items`\nwhere is_valid = 1 [[and {{order_date}}]] "
         "[[and {{customer_state}}]] [[and {{product_category}}]]")
PAYMENTS = "from `mart_olist.mart_payments`\nwhere is_valid = 1 [[and {{order_date}}]] [[and {{customer_state}}]]"
SELLERS = "from `mart_olist.mart_seller_scorecard`\nwhere true [[and {{seller_state}}]]"
BY_MONTH = "\ngroup by order_month\norder by order_month"

EXECUTIVE = Dashboard(
    "1. Executive overview", "Is the marketplace growing, and is service keeping up?",
    ["order_date", "customer_state"],
    [
        Card("GMV (R$ million)", "scalar", (0, 0, 4, 3), f"select sum(gmv) / 1000000 as gmv\n{ORDERS}", columns(gmv=TWO_DECIMALS)),
        Card("Valid orders", "scalar", (0, 4, 4, 3), f"select count(*) as orders\n{ORDERS}", columns(orders=COUNT)),
        Card("Average order value", "scalar", (0, 8, 4, 3), f"select avg(gmv) as order_value\n{ORDERS}",
             columns(order_value=MONEY)),
        Card("Repeat order share", "scalar", (0, 12, 4, 3),
             f"select avg(case when customer_order_number > 1 then 1.0 else 0 end) as repeat_share\n{ORDERS}",
             columns(repeat_share=PERCENT)),
        Card("On-time delivery rate", "scalar", (0, 16, 4, 3), f"select 1 - avg(is_late) as on_time_rate\n{DELIVERED}",
             columns(on_time_rate=PERCENT)),
        Card("Average review score (1 to 5)", "scalar", (0, 20, 4, 3), f"select avg(review_score) as score\n{ORDERS}",
             columns(score=TWO_DECIMALS)),
        Card("GMV by month (R$)", "bar", (3, 0, 12, 7), f"select order_month, sum(gmv) as gmv\n{ORDERS}{BY_MONTH}",
             chart("order_month", {"gmv": ("GMV", BLUE)}, "Order month", "GMV (R$)", MONEY)),
        Card("January to August, 2018 against 2017 (all states)", "table", (3, 12, 12, 7), """with yearly as (
    select
        extract(year from order_date) as year,
        sum(gmv) / 1000 as gmv,
        count(*) as orders,
        avg(gmv) as order_value,
        1 - avg(is_late) as on_time,
        avg(review_score) as score
    from `mart_olist.mart_orders`
    where is_valid = 1
      and extract(year from order_date) in (2017, 2018)
      and extract(month from order_date) <= 8
    group by 1
),
metrics as (
    select year, 1 as position, 'GMV (R$ thousand)' as metric, gmv as value from yearly
    union all select year, 2, 'Valid orders', orders from yearly
    union all select year, 3, 'Average order value (R$)', order_value from yearly
    union all select year, 4, 'On-time delivery (%)', on_time * 100 from yearly
    union all select year, 5, 'Average review score', score from yearly
),
compared as (
    select
        position,
        metric,
        max(case when year = 2017 then value end) as value_2017,
        max(case when year = 2018 then value end) as value_2018
    from metrics
    group by position, metric
)
select metric, value_2017, value_2018, value_2018 / value_2017 - 1 as relative_change
from compared
order by position""",
             table({"metric": "Metric", "value_2017": "Jan-Aug 2017", "value_2018": "Jan-Aug 2018",
                    "relative_change": "Change"},
                   value_2017=ONE_DECIMAL, value_2018=ONE_DECIMAL, relative_change=PERCENT)),
        Card("Late delivery rate by order month (%)", "line", (10, 0, 12, 6),
             f"select order_month, avg(is_late) as late_rate\n{DELIVERED}{BY_MONTH}",
             chart("order_month", {"late_rate": ("Late rate", RED)}, "Order month", "Delivered orders that were late", PERCENT)),
        Card("Average review score by order month (axis from 3 to 5)", "line", (10, 12, 12, 6),
             f"select order_month, avg(review_score) as score\n{ORDERS}{BY_MONTH}",
             chart("order_month", {"score": ("Average score", BLUE)}, "Order month", "Score", TWO_DECIMALS)
             | {"graph.y_axis.auto_range": False, "graph.y_axis.min": 3, "graph.y_axis.max": 5}),
    ],
    "**Definitions.** GMV = item price + freight. A valid order is not canceled or unavailable and has at least one item. "
    "Late = delivered after the promised date. GMV is customer spend, not Olist revenue: the data has no commission, cost or margin.")

SALES = Dashboard(
    "2. Sales and products", "What sells, where is growth coming from, and which categories need attention?",
    ["order_date", "customer_state", "product_category"],
    [
        Card("Product GMV (R$ million)", "scalar", (0, 0, 6, 3), f"select sum(gmv) / 1000000 as gmv\n{ITEMS}", columns(gmv=TWO_DECIMALS)),
        Card("Items sold", "scalar", (0, 6, 6, 3), f"select count(*) as items\n{ITEMS}", columns(items=COUNT)),
        Card("Average item price", "scalar", (0, 12, 6, 3), f"select avg(item_value) as price\n{ITEMS}", columns(price=MONEY_CENTS)),
        Card("Freight as a share of item value", "scalar", (0, 18, 6, 3),
             f"select sum(freight_value) / sum(item_value) as freight_share\n{ITEMS}", columns(freight_share=PERCENT)),
        Card("Items sold by month", "bar", (3, 0, 24, 6), f"select order_month, count(*) as items\n{ITEMS}{BY_MONTH}",
             chart("order_month", {"items": ("Items", BLUE)}, "Order month", "Items", COUNT)),
        Card("Top 10 categories by GMV (R$)", "row", (9, 0, 12, 8),
             f"select product_category, sum(gmv) as gmv\n{ITEMS}\ngroup by product_category\norder by gmv desc\nlimit 10",
             chart("product_category", {"gmv": ("GMV", BLUE)}, "Category", "GMV (R$)", MONEY)),
        Card("Category GMV growth, Jan-Aug 2018 against 2017 (R$)", "row", (9, 12, 12, 8),
             """select
    product_category,
    sum(case when extract(year from order_date) = 2018 then gmv else -gmv end) as growth
from `mart_olist.mart_order_items`
where is_valid = 1
  and extract(year from order_date) in (2017, 2018)
  and extract(month from order_date) <= 8
  [[and {{customer_state}}]] [[and {{product_category}}]]
group by product_category
order by growth desc
limit 10""",
             chart("product_category", {"growth": ("GMV growth", TEAL)}, "Category", "Change in GMV (R$)", MONEY)),
        Card("Category scorecard (at least 100 orders)", "table", (17, 0, 24, 9), f"""select
    product_category,
    sum(gmv) as gmv,
    count(distinct order_id) as orders,
    avg(item_value) as price,
    sum(freight_value) / sum(item_value) as freight_share,
    avg(is_late) as late_rate,
    avg(review_score) as score
{ITEMS}
group by product_category
having count(distinct order_id) >= 100
order by gmv desc""",
             table({"product_category": "Category", "gmv": "GMV", "orders": "Orders", "price": "Average item price",
                    "freight_share": "Freight / item value", "late_rate": "Late rate", "score": "Review score"},
                   gmv=MONEY, orders=COUNT, price=MONEY_CENTS, freight_share=PERCENT, late_rate=PERCENT, score=TWO_DECIMALS)),
    ],
    "**Reading this page.** Rates in the scorecard are averages over items. Product names are not in the source data, so analysis stops at category.")

CUSTOMERS = Dashboard(
    "3. Customers and marketing", "Who buys, do they come back, and where and when should we spend?",
    ["order_date", "customer_state"],
    [
        Card("New customers", "scalar", (0, 0, 8, 3), f"select count(*) as customers\n{ORDERS}\n  and customer_order_number = 1", columns(customers=COUNT)),
        Card("Orders from returning customers", "scalar", (0, 8, 8, 3), f"select count(*) as orders\n{ORDERS}\n  and customer_order_number > 1", columns(orders=COUNT)),
        Card("GMV per customer", "scalar", (0, 16, 8, 3), f"select sum(gmv) / count(distinct customer_key) as gmv_per_customer\n{ORDERS}",
             columns(gmv_per_customer=MONEY_CENTS)),
        Card("New customers by month", "bar", (3, 0, 12, 6),
             f"select order_month, count(*) as customers\n{ORDERS}\n  and customer_order_number = 1{BY_MONTH}",
             chart("order_month", {"customers": ("New customers", BLUE)}, "First order month", "Customers", COUNT)),
        Card("Repeat rate within 90 days, by first order month (%)", "line", (3, 12, 12, 6),
             "select cohort_month, repeat_90d\nfrom `mart_olist.mart_customer_cohorts`\n"
             "where cohort_month >= date '2017-01-01' and repeat_90d is not null\norder by cohort_month",
             chart("cohort_month", {"repeat_90d": ("Ordered again", TEAL)}, "First order month", "Share of new customers", PERCENT)),
        Card("Customer value segments (all time)", "table", (9, 0, 12, 6), """select
    value_segment,
    count(*) as customers,
    count(*) / sum(count(*)) over () as customer_share,
    sum(total_spent) / sum(sum(total_spent)) over () as spend_share,
    avg(total_spent) as avg_spent
from `mart_olist.mart_customer_intelligence`
where true [[and {{customer_state}}]]
group by value_segment
order by avg_spent desc""",
             table({"value_segment": "Segment", "customers": "Customers", "customer_share": "% customers",
                    "spend_share": "% spend", "avg_spent": "Avg spend"},
                   customers=COUNT, customer_share=PERCENT, spend_share=PERCENT, avg_spent=MONEY)),
        Card("High and mid value customers by time since last order (all time)", "bar", (9, 12, 12, 6), """select
    case
        when recency_days <= 90 then '0-90 days'
        when recency_days <= 180 then '91-180 days'
        when recency_days <= 365 then '181-365 days'
        else 'Over 365 days'
    end as last_order,
    count(*) as customers
from `mart_olist.mart_customer_intelligence`
where value_segment in ('High Value', 'Mid Value') [[and {{customer_state}}]]
group by last_order
order by min(recency_days)""",
             chart("last_order", {"customers": ("Customers", BLUE)}, "Time since last order", "Customers", COUNT, labels=True)),
        Card("Customer states: demand and cost to serve", "table", (15, 0, 12, 8), f"""select
    customer_state,
    count(distinct customer_key) as customers,
    sum(gmv) as gmv,
    avg(gmv) as order_value,
    sum(freight_value) / sum(item_value) as freight_share
{ORDERS}
group by customer_state
order by gmv desc""",
             table({"customer_state": "State", "customers": "Customers", "gmv": "GMV", "order_value": "Avg order",
                    "freight_share": "Freight %"},
                   customers=COUNT, gmv=MONEY, order_value=MONEY, freight_share=PERCENT)),
        Card("Orders by hour of purchase", "bar", (15, 12, 12, 8),
             f"select purchase_hour, count(*) as orders\n{ORDERS}\ngroup by purchase_hour\norder by purchase_hour",
             {**chart("purchase_hour", {"orders": ("Orders", BLUE)}, "Hour of day", "Orders", COUNT), "graph.x_axis.scale": "ordinal"}),
    ],
    "**Definitions.** High value = R$ 1,000 or more spent on items, mid value = R$ 300 or more. Only about 3% of customers ever return, "
    "so loyalty tiers say little. The data has no traffic, campaign or acquisition cost, so conversion, CAC and ROAS cannot be shown. The repeat rate chart covers all states and dates.")

DELIVERY = Dashboard(
    "4. Delivery operations", "Are we keeping delivery promises, and which step or region breaks them?",
    ["order_date", "customer_state"],
    [
        Card("Late delivery rate", "scalar", (0, 0, 6, 3), f"select avg(is_late) as late_rate\n{DELIVERED}", columns(late_rate=PERCENT)),
        Card("Late orders", "scalar", (0, 6, 6, 3), f"select sum(is_late) as late_orders\n{DELIVERED}", columns(late_orders=COUNT)),
        Card("Average delivery time (days)", "scalar", (0, 12, 6, 3), f"select avg(delivery_days) as days\n{DELIVERED}", columns(days=ONE_DECIMAL)),
        Card("Average promised time (days)", "scalar", (0, 18, 6, 3), f"select avg(promised_days) as days\n{DELIVERED}", columns(days=ONE_DECIMAL)),
        Card("Delivery time by stage and order month (days)", "bar", (3, 0, 12, 7), f"""select
    order_month,
    avg(approval_days) as approval,
    avg(handling_days) as handling,
    avg(transit_days) as transit
{DELIVERED}{BY_MONTH}""",
             chart("order_month", {"approval": ("Payment approval", GREY), "handling": ("Seller handling", AMBER),
                                   "transit": ("Carrier transit", BLUE)}, "Order month", "Average days", ONE_DECIMAL, stack="stacked")),
        Card("Late orders by who missed the deadline", "bar", (3, 12, 12, 7), f"""select
    order_month,
    sum(is_shipped_late) as seller_late,
    sum(1 - is_shipped_late) as seller_on_time
{DELIVERED}
  and is_late = 1{BY_MONTH}""",
             chart("order_month", {"seller_late": ("Seller shipped late", AMBER), "seller_on_time": ("Seller on time, delivery late", BLUE)},
                   "Order month", "Late orders", COUNT, stack="stacked")),
        Card("States with the highest late rate (at least 100 deliveries, %)", "row", (10, 0, 12, 8),
             f"select customer_state, avg(is_late) as late_rate\n{DELIVERED}\ngroup by customer_state\nhaving count(*) >= 100\norder by late_rate desc\nlimit 10",
             chart("customer_state", {"late_rate": ("Late rate", RED)}, "Customer state", "Late rate", PERCENT)),
        Card("Orders without a delivery, by status", "table", (10, 12, 12, 8), """select
    order_status,
    count(*) as orders,
    sum(paid_value) as paid_value,
    max(order_date) as latest_order
from `mart_olist.mart_orders`
where order_status in ('created', 'approved', 'processing', 'invoiced', 'shipped')
  [[and {{order_date}}]] [[and {{customer_state}}]]
group by order_status
order by orders desc""",
             table({"order_status": "Status", "orders": "Orders", "paid_value": "Paid by customers", "latest_order": "Latest order"},
                   orders=COUNT, paid_value=MONEY)),
    ],
    "**Definitions.** Late = delivered after the promised date. A seller ships late when the carrier gets the parcel after the shipping limit. "
    "Stage times are averages; a few source timestamps are out of order and are left as they are.")

EXPERIENCE = Dashboard(
    "5. Customer experience", "How satisfied are customers, and what drives bad reviews?",
    ["order_date", "customer_state"],
    [
        Card("Average review score", "scalar", (0, 0, 8, 3), f"select avg(review_score) as score\n{ORDERS}", columns(score=TWO_DECIMALS)),
        Card("Low review share (1 or 2 stars)", "scalar", (0, 8, 8, 3),
             f"select avg(case when review_score <= 2 then 1.0 else 0 end) as low_share\n{ORDERS}\n  and review_score is not null", columns(low_share=PERCENT)),
        Card("Orders with a review", "scalar", (0, 16, 8, 3),
             f"select avg(case when review_score is not null then 1.0 else 0 end) as review_rate\n{ORDERS}", columns(review_rate=PERCENT)),
        Card("Average review score by delivery against promise (1 to 5)", "bar", (3, 0, 12, 7), f"""select
    case
        when days_after_promise <= -8 then '8+ early'
        when days_after_promise <= -1 then '1-7 early'
        when days_after_promise = 0 then 'On the day'
        when days_after_promise <= 3 then '1-3 late'
        when days_after_promise <= 7 then '4-7 late'
        else '8+ late'
    end as delivery,
    avg(review_score) as score
{DELIVERED}
group by delivery
order by min(days_after_promise)""",
             chart("delivery", {"score": ("Average score", BLUE)}, "Days against the promised date", "Score", TWO_DECIMALS, labels=True)),
        Card("Low review share by order month (%)", "line", (3, 12, 12, 7),
             f"select order_month, avg(case when review_score <= 2 then 1.0 else 0 end) as low_share\n{ORDERS}\n  and review_score is not null{BY_MONTH}",
             chart("order_month", {"low_share": ("1 or 2 stars", RED)}, "Order month", "Share of reviews", PERCENT)),
        Card("Orders by review score", "bar", (10, 0, 12, 7),
             f"select review_score, count(*) as orders\n{ORDERS}\n  and review_score is not null\ngroup by review_score\norder by review_score",
             {**chart("review_score", {"orders": ("Orders", BLUE)}, "Stars", "Orders", COUNT, labels=True), "graph.x_axis.scale": "ordinal"}),
        Card("Lowest rated categories (at least 200 reviewed items, 1 to 5)", "row", (10, 12, 12, 7), """select product_category, avg(review_score) as score
from `mart_olist.mart_order_items`
where is_valid = 1 [[and {{order_date}}]] [[and {{customer_state}}]]
group by product_category
having count(review_score) >= 200
order by score
limit 10""",
             chart("product_category", {"score": ("Average score", RED)}, "Category", "Score", TWO_DECIMALS, labels=True)),
    ],
    "**Reading this page.** One review per order (the latest). Reviews rate the whole order, so a category or seller score also reflects delivery. "
    "A link between late delivery and low scores is not proof of cause, but it is large and steady.")

SELLER = Dashboard(
    "6. Sellers", "Which sellers carry the business, and which need help or a warning?",
    ["seller_state"],
    [
        Card("Sellers with an order in the last 90 days", "scalar", (0, 0, 8, 3),
             f"select count(*) as sellers\n{SELLERS}\n  and days_since_last_order <= 90", columns(sellers=COUNT)),
        Card("Sellers that need action", "scalar", (0, 8, 8, 3),
             f"select count(*) as sellers\n{SELLERS}\n  and seller_status = 'Needs action'", columns(sellers=COUNT)),
        Card("GMV share of sellers that need action", "scalar", (0, 16, 8, 3),
             f"select sum(case when seller_status = 'Needs action' then gmv else 0 end) / sum(gmv) as gmv_share\n{SELLERS}", columns(gmv_share=PERCENT)),
        Card("Active sellers by month", "line", (3, 0, 12, 6), """select order_month, count(distinct seller_key) as sellers
from `mart_olist.mart_order_items`
where is_valid = 1 and order_date between date '2017-01-01' and date '2018-08-31' [[and {{seller_state}}]]
group by order_month
order by order_month""",
             chart("order_month", {"sellers": ("Active sellers", BLUE)}, "Order month", "Sellers with a valid order", COUNT)),
        Card("GMV concentration by seller tier", "table", (3, 12, 12, 6), f"""select
    gmv_tier,
    count(*) as sellers,
    sum(gmv) as gmv,
    sum(gmv) / sum(sum(gmv)) over () as gmv_share,
    avg(orders) as avg_orders
{SELLERS}
group by gmv_tier
order by gmv_tier""",
             table({"gmv_tier": "Tier", "sellers": "Sellers", "gmv": "GMV", "gmv_share": "% GMV", "avg_orders": "Avg orders"},
                   sellers=COUNT, gmv=MONEY, gmv_share=PERCENT, avg_orders=COUNT)),
        Card("Sellers that need action, largest first", "table", (9, 0, 24, 9), f"""select
    seller_code, seller_state, orders, gmv, avg_review_score, late_shipping_rate, late_delivery_rate, days_since_last_order
{SELLERS}
  and seller_status = 'Needs action'
order by gmv desc
limit 50""",
             table({"seller_code": "Seller", "seller_state": "State", "orders": "Orders", "gmv": "GMV", "avg_review_score": "Review score",
                    "late_shipping_rate": "Shipped late", "late_delivery_rate": "Delivered late", "days_since_last_order": "Days since last order"},
                   orders=COUNT, gmv=MONEY, avg_review_score=TWO_DECIMALS, late_shipping_rate=PERCENT, late_delivery_rate=PERCENT)),
    ],
    "**Definitions.** All time, valid orders. Needs action = active in the last 90 days, at least 30 orders, and a review score under 3.8 or more than 15% "
    "of orders shipped late. These limits are a starting point to agree with the seller team. Sellers are anonymous codes in the source.")

FINANCE = Dashboard(
    "7. Finance and payments", "How do customers pay, and how much money is tied to orders that failed?",
    ["order_date", "customer_state"],
    [
        Card("Payments for valid orders (R$ million)", "scalar", (0, 0, 6, 3),
             f"select sum(payment_value) / 1000000 as paid\n{PAYMENTS}", columns(paid=TWO_DECIMALS)),
        Card("Freight charged to customers", "scalar", (0, 6, 6, 3), f"select sum(freight_value) as freight\n{ORDERS}", columns(freight=MONEY)),
        Card("Credit card share of payments", "scalar", (0, 12, 6, 3),
             f"select sum(case when payment_type = 'credit card' then payment_value else 0 end) / sum(payment_value) as card_share\n{PAYMENTS}", columns(card_share=PERCENT)),
        Card("Paid on canceled or unavailable orders", "scalar", (0, 18, 6, 3), """select sum(paid_value) as paid
from `mart_olist.mart_orders`
where order_status in ('canceled', 'unavailable') [[and {{order_date}}]] [[and {{customer_state}}]]""", columns(paid=MONEY)),
        Card("Payment mix by month (% of value)", "bar", (3, 0, 12, 7), f"""select
    order_month,
    sum(case when payment_type = 'credit card' then payment_value else 0 end) as credit_card,
    sum(case when payment_type = 'boleto' then payment_value else 0 end) as boleto,
    sum(case when payment_type = 'voucher' then payment_value else 0 end) as voucher,
    sum(case when payment_type = 'debit card' then payment_value else 0 end) as debit_card
{PAYMENTS}{BY_MONTH}""",
             chart("order_month", {"credit_card": ("Credit card", BLUE), "boleto": ("Boleto", AMBER), "voucher": ("Voucher", TEAL),
                                   "debit_card": ("Debit card", GREY)}, "Order month", "Share of payment value", stack="normalized")),
        Card("Paid on canceled or unavailable orders by month (R$)", "bar", (3, 12, 12, 7), """select
    order_month,
    sum(case when order_status = 'canceled' then paid_value else 0 end) as canceled,
    sum(case when order_status = 'unavailable' then paid_value else 0 end) as unavailable
from `mart_olist.mart_orders`
where order_status in ('canceled', 'unavailable') [[and {{order_date}}]] [[and {{customer_state}}]]
group by order_month
order by order_month""",
             chart("order_month", {"canceled": ("Canceled", RED), "unavailable": ("Unavailable", GREY)}, "Order month", "Paid (R$)", MONEY, stack="stacked")),
        Card("Average credit card payment by number of installments (R$)", "bar", (10, 0, 12, 9), f"""select
    case
        when installments <= 1 then '1'
        when installments <= 3 then '2-3'
        when installments <= 6 then '4-6'
        when installments <= 9 then '7-9'
        else '10+'
    end as installment_group,
    avg(payment_value) as avg_payment
{PAYMENTS}
  and payment_type = 'credit card'
group by installment_group
order by min(installments)""",
             chart("installment_group", {"avg_payment": ("Average payment", BLUE)}, "Installments", "Average payment (R$)", MONEY, labels=True)),
        Card("Order value against payments, by order status", "table", (10, 12, 12, 9), """select
    order_status,
    count(*) as orders,
    sum(gmv) as order_value,
    sum(paid_value) as paid,
    sum(paid_value) - sum(gmv) as difference
from `mart_olist.mart_orders`
where true [[and {{order_date}}]] [[and {{customer_state}}]]
group by order_status
order by orders desc""",
             table({"order_status": "Status", "orders": "Orders", "order_value": "Items + freight", "paid": "Paid", "difference": "Difference"},
                   orders=COUNT, order_value=MONEY, paid=MONEY, difference=MONEY)),
    ],
    "**Reading this page.** Canceled and unavailable orders often have no item lines, so their paid value is higher than their item value. "
    "The data does not say whether they were refunded. It has no commission, fees, cost or tax, so revenue and margin cannot be shown.")

DASHBOARDS = [EXECUTIVE, SALES, CUSTOMERS, DELIVERY, EXPERIENCE, SELLER, FINANCE]
