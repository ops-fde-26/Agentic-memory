-- Memory 5: the Hopscotch tables in Postgres.
-- Run with: python -m memory5.seed   (it runs this file, then loads the catalogue)
-- Safe to run again: IF NOT EXISTS skips tables that are already there.
--
-- The store's own table ("store") is created by PostgresStore.setup(), and the
-- checkpointer's tables by PostgresSaver.setup(). Do not create them here.

-- The winter sale catalogue: one row per product.
CREATE TABLE IF NOT EXISTS products (
    sku       TEXT PRIMARY KEY,                 -- 'JK-101', the primary key: unique and indexed
    name      TEXT    NOT NULL,
    category  TEXT    NOT NULL,                 -- jacket, sweater, thermals, accessories, footwear
    price     INTEGER NOT NULL CHECK (price > 0), -- sale price in INR
    sizes     TEXT[]  NOT NULL                  -- an array, such as {'5-6Y','6-7Y'}
);

-- One row per order. The order ID is made by the database (an identity column).
CREATE TABLE IF NOT EXISTS orders (
    order_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    TEXT        NOT NULL,            -- from the sign-in token, never from the model
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    total      INTEGER     NOT NULL DEFAULT 0
);

-- One row per product line in an order.
-- REFERENCES makes each row point at a real order and a real product (a foreign key).
-- ON DELETE CASCADE: deleting an order deletes its items too.
CREATE TABLE IF NOT EXISTS order_items (
    order_id  BIGINT  NOT NULL REFERENCES orders (order_id) ON DELETE CASCADE,
    sku       TEXT    NOT NULL REFERENCES products (sku),
    size      TEXT    NOT NULL,
    quantity  INTEGER NOT NULL CHECK (quantity > 0),
    price     INTEGER NOT NULL,                 -- the price paid, copied at order time
    PRIMARY KEY (order_id, sku, size)
);

-- past_orders looks up orders by user, newest first. This index makes that fast
-- once the table holds millions of rows.
CREATE INDEX IF NOT EXISTS orders_user_created ON orders (user_id, created_at DESC);
