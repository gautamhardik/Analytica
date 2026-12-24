-- Analytica warehouse, PostgreSQL 15 or newer: dimension tables.
-- Applied by "python -m ETL.seed" and "python -m ETL.pipeline"; safe to run again.
-- Surrogate keys are assigned by the ETL, so they are plain integers here.

CREATE TABLE IF NOT EXISTS dim_geography (
    geography_key   INTEGER PRIMARY KEY,
    zip_code_prefix INTEGER NOT NULL UNIQUE CHECK (zip_code_prefix >= 0),
    city_name       VARCHAR(100) NOT NULL,
    state_code      VARCHAR(2) NOT NULL CHECK (state_code ~ '^[A-Z]{2}$'),
    latitude        NUMERIC(10, 8),
    longitude       NUMERIC(11, 8),
    etl_updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Olist issues a new customer_id per order; customer_unique_id identifies the person.
CREATE TABLE IF NOT EXISTS dim_customer (
    customer_key       INTEGER PRIMARY KEY,
    customer_id        VARCHAR(50) NOT NULL UNIQUE,
    customer_unique_id VARCHAR(50) NOT NULL,
    geography_key      INTEGER REFERENCES dim_geography (geography_key),
    etl_updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_customer_unique_id ON dim_customer (customer_unique_id);
CREATE INDEX IF NOT EXISTS idx_customer_geography ON dim_customer (geography_key);

CREATE TABLE IF NOT EXISTS dim_seller (
    seller_key     INTEGER PRIMARY KEY,
    seller_id      VARCHAR(50) NOT NULL UNIQUE,
    geography_key  INTEGER REFERENCES dim_geography (geography_key),
    etl_updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_key                   INTEGER PRIMARY KEY,
    product_id                    VARCHAR(50) NOT NULL UNIQUE,
    product_category_name         VARCHAR(255),
    product_category_name_english VARCHAR(255),
    product_name_length           INTEGER,
    product_description_length    INTEGER,
    product_photos_qty            INTEGER,
    product_weight_g              INTEGER,
    product_length_cm             INTEGER,
    product_height_cm             INTEGER,
    product_width_cm              INTEGER,
    product_volume_cm3            INTEGER,
    etl_updated_at                TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- date_key is YYYYMMDD.
CREATE TABLE IF NOT EXISTS dim_date (
    date_key         INTEGER PRIMARY KEY,
    full_date        DATE NOT NULL UNIQUE,
    day_number       SMALLINT NOT NULL,
    day_name         VARCHAR(15) NOT NULL,
    week_number      SMALLINT NOT NULL,
    month_number     SMALLINT NOT NULL,
    month_name       VARCHAR(15) NOT NULL,
    month_short_name VARCHAR(3) NOT NULL,
    month_year       VARCHAR(7) NOT NULL,
    quarter_number   SMALLINT NOT NULL,
    quarter_name     VARCHAR(2) NOT NULL,
    quarter_label    VARCHAR(6) NOT NULL,
    year_number      SMALLINT NOT NULL,
    day_of_year      SMALLINT,
    is_weekend       BOOLEAN NOT NULL,
    is_month_start   BOOLEAN NOT NULL,
    is_month_end     BOOLEAN NOT NULL,
    etl_updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
