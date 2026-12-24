-- =============================================================================
-- Brazilian E-Commerce Data Warehouse
-- Fact Table: fact_sales
-- =============================================================================

-- Run after create_dimensions.sql, against the same schema.

-- =============================================================================
-- Sales Fact Table
-- =============================================================================

CREATE TABLE IF NOT EXISTS fact_sales (
    sales_key BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT 'Warehouse surrogate key',
    order_id VARCHAR(50) NOT NULL COMMENT 'Degenerate dimension',
    order_item_id TINYINT UNSIGNED NOT NULL COMMENT 'Item number within the order',
    customer_key INT NOT NULL COMMENT 'FK -> dim_customer',
    product_key INT NOT NULL COMMENT 'FK -> dim_product',
    seller_key INT NOT NULL COMMENT 'FK -> dim_seller',
    purchase_date_key INT NOT NULL COMMENT 'FK -> dim_date',
    quantity SMALLINT UNSIGNED NOT NULL COMMENT 'Number of units sold',
    price DECIMAL(10,2) NOT NULL COMMENT 'Item price',
    freight_value DECIMAL(10,2) NOT NULL COMMENT 'Shipping cost',
    total_sales_amount DECIMAL(10,2) NOT NULL COMMENT 'price + freight_value',
    etl_created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Audit timestamp',
    etl_updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'Audit timestamp',

    -- Uniqueness Constraint on Business Grain
    CONSTRAINT uk_fact_sales_order_item UNIQUE (order_id, order_item_id),

    -- InnoDB indexes every foreign key column on its own.
    CONSTRAINT fk_sales_customer FOREIGN KEY (customer_key) 
        REFERENCES dim_customer(customer_key) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_sales_product FOREIGN KEY (product_key) 
        REFERENCES dim_product(product_key) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_sales_seller FOREIGN KEY (seller_key) 
        REFERENCES dim_seller(seller_key) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_sales_purchase_date FOREIGN KEY (purchase_date_key) 
        REFERENCES dim_date(date_key) ON UPDATE CASCADE ON DELETE RESTRICT,

    -- Business Rules
    CHECK (quantity > 0),
    CHECK (price >= 0),
    CHECK (freight_value >= 0),
    CHECK (total_sales_amount >= 0)
)
COMMENT='Sales fact table at order-item grain'
ENGINE = InnoDB
DEFAULT CHARSET = utf8mb4
COLLATE = utf8mb4_unicode_ci;
