-- Returns payments with a negative value. Passes when empty.
select order_id, payment_sequential, payment_value
from {{ ref('fact_payments') }}
where payment_value < 0
