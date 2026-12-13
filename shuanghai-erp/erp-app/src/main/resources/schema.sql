CREATE TABLE IF NOT EXISTS erp_user_account (
    username VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
    password_hash VARCHAR(255) NOT NULL,
    administrator BOOLEAN NOT NULL DEFAULT FALSE,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    must_change_password BOOLEAN NOT NULL DEFAULT TRUE,
    credential_version BIGINT NOT NULL DEFAULT 1
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS erp_partner (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    kind VARCHAR(12) NOT NULL,
    name VARCHAR(120) NOT NULL,
    contact VARCHAR(80) NOT NULL,
    phone VARCHAR(40) NOT NULL,
    address VARCHAR(255) NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (kind, name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS erp_product (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(48) NOT NULL UNIQUE,
    name VARCHAR(120) NOT NULL,
    spec VARCHAR(120) NOT NULL,
    base_unit VARCHAR(12) NOT NULL,
    case_units INT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS erp_product_purchase_price (
    product_id BIGINT PRIMARY KEY,
    unit_price DECIMAL(12, 2) NOT NULL,
    FOREIGN KEY (product_id) REFERENCES erp_product(id),
    CHECK (unit_price >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS erp_stock (
    warehouse VARCHAR(16) NOT NULL,
    product_id BIGINT NOT NULL,
    quantity BIGINT NOT NULL,
    PRIMARY KEY (warehouse, product_id),
    FOREIGN KEY (product_id) REFERENCES erp_product(id),
    CHECK (quantity >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS erp_stock_order (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    request_id CHAR(36) NOT NULL UNIQUE,
    request_hash CHAR(64) NOT NULL,
    kind VARCHAR(12) NOT NULL,
    entity_code VARCHAR(16) NOT NULL,
    entity_name VARCHAR(120) NOT NULL,
    warehouse VARCHAR(16) NOT NULL,
    partner_id BIGINT NOT NULL,
    partner_name VARCHAR(120) NOT NULL,
    total DECIMAL(18, 2) NOT NULL,
    note VARCHAR(255) NOT NULL,
    created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    voided_at TIMESTAMP(6) NULL,
    FOREIGN KEY (partner_id) REFERENCES erp_partner(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS erp_stock_order_line (
    order_id BIGINT NOT NULL,
    line_no INT NOT NULL,
    product_id BIGINT NOT NULL,
    sku VARCHAR(48) NOT NULL,
    product_name VARCHAR(120) NOT NULL,
    spec VARCHAR(120) NOT NULL,
    unit_label VARCHAR(12) NOT NULL,
    base_unit VARCHAR(12) NOT NULL,
    case_units INT NOT NULL,
    quantity INT NOT NULL,
    base_quantity BIGINT NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES erp_stock_order(id),
    FOREIGN KEY (product_id) REFERENCES erp_product(id),
    INDEX (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
