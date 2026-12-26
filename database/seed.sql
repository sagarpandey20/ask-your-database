-- Ask Your Database: generated SAMPLE data. All customers and sales are fictional.
-- Dates are relative to today, so "last month" always has data after seeding.
-- WARNING: running this file replaces all existing rows.

BEGIN;

SELECT setseed(0.42);

TRUNCATE payments, order_items, orders, products, customers, categories RESTART IDENTITY;

INSERT INTO categories (name) VALUES
    ('Electronics'), ('Fashion'), ('Home & Kitchen'),
    ('Books'), ('Sports & Fitness'), ('Beauty');

-- popularity is used only while generating orders, so it lives in a temporary table.
CREATE TEMP TABLE product_seed (
    category TEXT, name TEXT, price NUMERIC, cost NUMERIC, popularity NUMERIC
) ON COMMIT DROP;

INSERT INTO product_seed VALUES
    ('Electronics',      'Wireless Earbuds',        1999, 1250, 9),
    ('Electronics',      'Smart Watch',             3499, 2380, 6),
    ('Electronics',      'Bluetooth Speaker',       2499, 1650, 5),
    ('Electronics',      'Power Bank 20000mAh',     1599, 1090, 7),
    ('Electronics',      'Mechanical Keyboard',     4299, 3010, 3),
    ('Fashion',          'Cotton T-Shirt',           599,  240, 10),
    ('Fashion',          'Denim Jeans',             1799,  860, 6),
    ('Fashion',          'Running Shoes',           2999, 1650, 6),
    ('Fashion',          'Leather Wallet',           899,  380, 4),
    ('Fashion',          'Winter Jacket',           3299, 1780, 3),
    ('Home & Kitchen',   'Non-stick Pan',           1299,  720, 5),
    ('Home & Kitchen',   'Electric Kettle',         1499,  930, 5),
    ('Home & Kitchen',   'Bedsheet Set',            1199,  610, 6),
    ('Home & Kitchen',   'LED Desk Lamp',            999,  540, 5),
    ('Home & Kitchen',   'Air Fryer',               5999, 4380, 2),
    ('Books',            'Python for Beginners',     549,  310, 7),
    ('Books',            'Database Design Basics',   649,  370, 4),
    ('Books',            'Mystery Novel',            349,  180, 6),
    ('Books',            'Personal Finance Guide',   399,  210, 5),
    ('Books',            'Science Stories',          299,  160, 3),
    ('Sports & Fitness', 'Yoga Mat',                 799,  390, 6),
    ('Sports & Fitness', 'Dumbbell Set 10kg',       2199, 1480, 3),
    ('Sports & Fitness', 'Cricket Bat',             2599, 1690, 3),
    ('Sports & Fitness', 'Resistance Bands',         499,  190, 5),
    ('Sports & Fitness', 'Steel Water Bottle',       699,  340, 8),
    ('Beauty',           'Face Wash',                299,  130, 8),
    ('Beauty',           'Sunscreen SPF 50',         499,  220, 8),
    ('Beauty',           'Hair Oil',                 349,  160, 5),
    ('Beauty',           'Perfume',                 1299,  590, 4),
    ('Beauty',           'Moisturiser',              449,  200, 6);

INSERT INTO products (category_id, name, price, cost)
SELECT c.id, s.name, s.price, s.cost
FROM product_seed s
JOIN categories c ON c.name = s.category
ORDER BY c.id, s.name;

-- 200 customers who signed up between about 3 years and 1 month ago.
WITH picks AS (
    SELECT
        n,
        (ARRAY['Aarav','Priya','Rohan','Ananya','Vikram','Sneha','Karan','Meera','Arjun','Isha',
               'Rahul','Divya','Aditya','Kavya','Nikhil','Pooja','Siddharth','Neha','Manav','Riya']
        )[1 + (n - 1) % 20] AS first_name,
        (ARRAY['Sharma','Patel','Reddy','Iyer','Khan','Gupta','Nair','Singh','Das','Joshi']
        )[1 + (n - 1) / 20] AS last_name,
        (ARRAY['Mumbai','Delhi','Bengaluru','Hyderabad','Chennai','Pune','Kolkata','Jaipur']
        )[1 + floor(power(random(), 1.4) * 8)::int] AS city,
        CURRENT_DATE - (30 + floor(random() * 1060))::int AS signup_date
    FROM generate_series(1, 200) AS n
)
INSERT INTO customers (full_name, email, city, signup_date)
SELECT first_name || ' ' || last_name,
       lower(first_name || '.' || last_name) || '@example.com',
       city, signup_date
FROM picks
ORDER BY n;

-- 3000 orders over about 2 years. No order is placed before its customer signed up.
WITH picks AS (
    SELECT 1 + floor(power(random(), 1.5) * 200)::int AS customer_id,
           power(random(), 0.8) AS date_position,
           random() AS status_roll
    FROM generate_series(1, 3000)
),
dated AS (
    SELECT p.customer_id, p.status_roll,
           w.first_day + floor(p.date_position * (CURRENT_DATE - w.first_day + 1))::int AS order_date
    FROM picks p
    JOIN customers c ON c.id = p.customer_id
    CROSS JOIN LATERAL (SELECT GREATEST(c.signup_date, CURRENT_DATE - 730) AS first_day) w
)
INSERT INTO orders (customer_id, order_date, status)
SELECT customer_id, order_date,
       CASE WHEN order_date > CURRENT_DATE - 4 THEN 'pending'
            WHEN status_roll < 0.90 THEN 'completed'
            WHEN status_roll < 0.96 THEN 'cancelled'
            ELSE 'returned' END
FROM dated
ORDER BY order_date;

-- 1 to 4 different products per order; popular products are picked more often.
WITH basket AS MATERIALIZED (
    SELECT id AS order_id, order_date, 1 + floor(power(random(), 1.5) * 4)::int AS item_count
    FROM orders
),
ranked AS (
    SELECT b.order_id, b.order_date, b.item_count, p.id AS product_id, p.price, p.cost,
           random() AS quantity_roll,
           row_number() OVER (
               PARTITION BY b.order_id ORDER BY -ln(1 - random()) / s.popularity
           ) AS pick
    FROM basket b
    CROSS JOIN products p
    JOIN product_seed s ON s.name = p.name
)
INSERT INTO order_items (order_id, product_id, quantity, unit_price, unit_cost)
SELECT order_id, product_id,
       CASE WHEN price < 1000 AND quantity_roll < 0.10 THEN 3
            WHEN price < 1000 AND quantity_roll < 0.35 THEN 2
            ELSE 1 END,
       -- Prices were 8% lower more than a year ago, which is why we store unit_price.
       round(price * CASE WHEN order_date < CURRENT_DATE - 365 THEN 0.92 ELSE 1 END, 2),
       round(cost  * CASE WHEN order_date < CURRENT_DATE - 365 THEN 0.95 ELSE 1 END, 2)
FROM ranked
WHERE pick <= item_count;

-- One final payment per order, plus an earlier failed attempt for a few of them.
CREATE TEMP TABLE payment_seed ON COMMIT DROP AS
SELECT o.id AS order_id, o.order_date, o.status AS order_status, t.amount,
       (ARRAY['upi','upi','upi','card','card','net_banking','cash_on_delivery']
       )[1 + floor(random() * 7)::int] AS method,
       random() AS retry_roll
FROM orders o
JOIN (SELECT order_id, SUM(quantity * unit_price) AS amount
      FROM order_items GROUP BY order_id) t ON t.order_id = o.id;

INSERT INTO payments (order_id, amount, method, status, payment_date)
SELECT order_id, amount, method, status, order_date
FROM (
    SELECT order_id, amount, method, 'failed' AS status, order_date, 1 AS attempt
    FROM payment_seed
    WHERE order_status = 'completed' AND method <> 'cash_on_delivery' AND retry_roll < 0.06
    UNION ALL
    SELECT order_id, amount, method,
           CASE order_status WHEN 'completed' THEN 'paid'
                             WHEN 'returned'  THEN 'refunded'
                             WHEN 'cancelled' THEN 'failed'
                             ELSE 'pending' END,
           order_date, 2
    FROM payment_seed
) attempts
ORDER BY order_id, attempt;

COMMIT;

ANALYZE categories, customers, products, orders, order_items, payments;

SELECT 'categories' AS table_name, COUNT(*) AS row_count FROM categories
UNION ALL SELECT 'customers',   COUNT(*) FROM customers
UNION ALL SELECT 'products',    COUNT(*) FROM products
UNION ALL SELECT 'orders',      COUNT(*) FROM orders
UNION ALL SELECT 'order_items', COUNT(*) FROM order_items
UNION ALL SELECT 'payments',    COUNT(*) FROM payments;
