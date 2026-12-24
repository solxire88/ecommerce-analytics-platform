-- Runs once, when the olist-postgres container first starts.
-- To run it again: docker compose down -v && docker compose up -d olist-postgres

CREATE SCHEMA IF NOT EXISTS olist;

CREATE TABLE IF NOT EXISTS olist.orders (
    order_id                        VARCHAR(50) PRIMARY KEY,
    customer_id                     VARCHAR(50),
    order_status                    VARCHAR(20),
    order_purchase_timestamp        TIMESTAMP,
    order_approved_at               TIMESTAMP,
    order_delivered_carrier_date    TIMESTAMP,
    order_delivered_customer_date   TIMESTAMP,
    order_estimated_delivery_date   TIMESTAMP,
    ingestion_date                  DATE DEFAULT CURRENT_DATE
);

CREATE TABLE IF NOT EXISTS olist.customers (
    customer_id                 VARCHAR(50) PRIMARY KEY,
    customer_unique_id          VARCHAR(50),
    customer_zip_code_prefix    VARCHAR(10),
    customer_city               VARCHAR(100),
    customer_state              VARCHAR(5),
    ingestion_date              DATE DEFAULT CURRENT_DATE
);

CREATE TABLE IF NOT EXISTS olist.order_items (
    order_id            VARCHAR(50),
    order_item_id       INTEGER,
    product_id          VARCHAR(50),
    seller_id           VARCHAR(50),
    shipping_limit_date TIMESTAMP,
    price               NUMERIC(10,2),
    freight_value       NUMERIC(10,2),
    ingestion_date      DATE DEFAULT CURRENT_DATE,
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE IF NOT EXISTS olist.order_payments (
    order_id                VARCHAR(50),
    payment_sequential      INTEGER,
    payment_type            VARCHAR(30),
    payment_installments    INTEGER,
    payment_value           NUMERIC(10,2),
    ingestion_date          DATE DEFAULT CURRENT_DATE,
    PRIMARY KEY (order_id, payment_sequential)
);

CREATE TABLE IF NOT EXISTS olist.products (
    product_id                      VARCHAR(50) PRIMARY KEY,
    product_category_name           VARCHAR(100),
    product_name_lenght             INTEGER,
    product_description_lenght      INTEGER,
    product_photos_qty              INTEGER,
    product_weight_g                NUMERIC(10,2),
    product_length_cm               NUMERIC(10,2),
    product_height_cm               NUMERIC(10,2),
    product_width_cm                NUMERIC(10,2),
    ingestion_date                  DATE DEFAULT CURRENT_DATE
);

CREATE TABLE IF NOT EXISTS olist.sellers (
    seller_id               VARCHAR(50) PRIMARY KEY,
    seller_zip_code_prefix  VARCHAR(10),
    seller_city             VARCHAR(100),
    seller_state            VARCHAR(5),
    ingestion_date          DATE DEFAULT CURRENT_DATE
);

CREATE TABLE IF NOT EXISTS olist.order_reviews (
    review_id               VARCHAR(50),
    order_id                VARCHAR(50),
    review_score            INTEGER,
    review_comment_title    TEXT,
    review_comment_message  TEXT,
    review_creation_date    TIMESTAMP,
    review_answer_timestamp TIMESTAMP,
    ingestion_date          DATE DEFAULT CURRENT_DATE,
    PRIMARY KEY (review_id, order_id)
);

CREATE TABLE IF NOT EXISTS olist.product_category_translation (
    product_category_name           VARCHAR(100) PRIMARY KEY,
    product_category_name_english   VARCHAR(100),
    ingestion_date                  DATE DEFAULT CURRENT_DATE
);

-- No primary key: a zip code can have many coordinates
CREATE TABLE IF NOT EXISTS olist.geolocation (
    geolocation_zip_code_prefix VARCHAR(10),
    geolocation_lat             NUMERIC(18,15),
    geolocation_lng             NUMERIC(18,15),
    geolocation_city            VARCHAR(100),
    geolocation_state           VARCHAR(5),
    ingestion_date              DATE DEFAULT CURRENT_DATE
);

-- Lookup by zip code
CREATE INDEX IF NOT EXISTS idx_geolocation_zip
    ON olist.geolocation (geolocation_zip_code_prefix);