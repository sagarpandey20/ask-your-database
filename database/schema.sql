-- Ask Your Database: e-commerce schema
-- WARNING: running this file deletes and recreates all six tables.

BEGIN;

DROP TABLE IF EXISTS payments, order_items, orders, products, customers, categories CASCADE;

CREATE TABLE categories (
    id    INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name  TEXT NOT NULL UNIQUE
);

CREATE TABLE customers (
    id           INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name    TEXT NOT NULL,
    email        TEXT NOT NULL UNIQUE,
    city         TEXT NOT NULL,
    signup_date  DATE NOT NULL
);

CREATE TABLE products (
    id           INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_id  INTEGER NOT NULL REFERENCES categories (id),
    name         TEXT NOT NULL UNIQUE,
    price        NUMERIC(10, 2) NOT NULL CHECK (price > 0),
    cost         NUMERIC(10, 2) NOT NULL CHECK (cost > 0)
);

CREATE TABLE orders (
    id           INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  INTEGER NOT NULL REFERENCES customers (id),
    order_date   DATE NOT NULL,
    status       TEXT NOT NULL
                 CHECK (status IN ('pending', 'completed', 'cancelled', 'returned'))
);

-- Junction table: connects orders and products (many-to-many).
CREATE TABLE order_items (
    order_id    INTEGER NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
    product_id  INTEGER NOT NULL REFERENCES products (id),
    quantity    INTEGER NOT NULL CHECK (quantity > 0),
    unit_price  NUMERIC(10, 2) NOT NULL CHECK (unit_price > 0),
    unit_cost   NUMERIC(10, 2) NOT NULL CHECK (unit_cost > 0),
    PRIMARY KEY (order_id, product_id)
);

-- One order can have several payment attempts (for example, failed then paid).
CREATE TABLE payments (
    id            INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id      INTEGER NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
    amount        NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    method        TEXT NOT NULL
                  CHECK (method IN ('upi', 'card', 'net_banking', 'cash_on_delivery')),
    status        TEXT NOT NULL
                  CHECK (status IN ('pending', 'paid', 'failed', 'refunded')),
    payment_date  DATE NOT NULL
);

-- PostgreSQL indexes primary keys and UNIQUE columns automatically,
-- but NOT foreign keys, so we add those ourselves.
CREATE INDEX idx_products_category_id   ON products (category_id);
CREATE INDEX idx_orders_customer_id     ON orders (customer_id);
CREATE INDEX idx_orders_order_date      ON orders (order_date);
CREATE INDEX idx_order_items_product_id ON order_items (product_id);
CREATE INDEX idx_payments_order_id      ON payments (order_id);

-- Descriptions stored inside the database. In Phase 4 the LLM will read these.
COMMENT ON TABLE  orders                 IS 'One row per order. Count only completed orders as sales.';
COMMENT ON COLUMN products.price         IS 'Current selling price in INR. For past sales use order_items.unit_price.';
COMMENT ON COLUMN order_items.unit_price IS 'Selling price in INR at the time of the order. Revenue = quantity * unit_price.';
COMMENT ON COLUMN order_items.unit_cost  IS 'Cost in INR at the time of the order. Profit = quantity * (unit_price - unit_cost).';
COMMENT ON TABLE  payments               IS 'Payment attempts. An order can have more than one.';

COMMIT;
