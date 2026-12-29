-- Memory 5: SQL warm-up on the Hopscotch tables.
-- Run after python -m memory5.seed. Open a SQL prompt with:
--     psql "<your DATABASE_URL>"
-- then paste one query at a time. \dt lists the tables, \d products describes one, \q quits.

-- 1. Every jacket, cheapest first.
SELECT sku, name, price FROM products WHERE category = 'jacket' ORDER BY price;

-- 2. What search_products runs for "jackets in 5-6Y under 1,500".
--    ANY(sizes) is true when '5-6Y' is one of the values in the sizes array.
SELECT sku, name, price, sizes
FROM products
WHERE category = 'jacket' AND '5-6Y' = ANY(sizes) AND price <= 1500
ORDER BY price;

-- 3. How many products, and the average price, per category.
SELECT category, count(*) AS products, round(avg(price)) AS avg_price
FROM products
GROUP BY category
ORDER BY products DESC;

-- 4. One parent's orders with their items: a JOIN across three tables.
SELECT o.order_id, o.created_at::date AS date, p.name, i.size, i.quantity, i.price
FROM orders o
JOIN order_items i ON i.order_id = o.order_id
JOIN products p    ON p.sku = i.sku
WHERE o.user_id = 'user_42'
ORDER BY o.created_at DESC;

-- 5. Long-term memory is a table too. The namespace is saved as text, joined with dots.
SELECT prefix, key, value, updated_at FROM store ORDER BY prefix, key;

-- 6. Read one field from the JSON value: ->> returns it as text.
SELECT key AS child, value ->> 'size' AS size
FROM store
WHERE prefix = 'user_42.children';

-- 7. A transaction: both changes happen, or neither does.
--    Try it, then ROLLBACK instead of COMMIT and check that nothing changed.
BEGIN;
UPDATE products SET price = price - 100 WHERE sku = 'JK-101';
SELECT sku, price FROM products WHERE sku = 'JK-101';
ROLLBACK;
SELECT sku, price FROM products WHERE sku = 'JK-101';
