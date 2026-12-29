"""Create the Hopscotch tables and load the catalogue into Postgres.

Run once, from the repo root, after DATABASE_URL is set in .env:

    python -m memory5.seed

It runs ``memory5/schema.sql``, loads the 12 products from ``assistant/data.py``
and creates the store's table with ``make_store()``. Safe to run again: an
existing product is updated, not duplicated (``ON CONFLICT ... DO UPDATE``).
"""

from pathlib import Path

from assistant.data import PRODUCTS
from assistant.db import pool
from assistant.store import make_store

SCHEMA = Path(__file__).with_name("schema.sql").read_text()


def statements(sql: str) -> list[str]:
    """Split a .sql file into single statements (psycopg runs one statement per execute)."""
    parts = [part.strip() for part in sql.split(";")]
    # Keep the parts that hold SQL, not only "--" comment lines.
    return [p for p in parts if any(line.strip() and not line.strip().startswith("--") for line in p.splitlines())]


with pool.connection() as conn:
    for statement in statements(SCHEMA):
        conn.execute(statement)
    for p in PRODUCTS:
        # An "upsert": insert the product, or update it if the SKU is already there.
        conn.execute(
            """
            INSERT INTO products (sku, name, category, price, sizes)
            VALUES (%(sku)s, %(name)s, %(category)s, %(price)s, %(sizes)s)
            ON CONFLICT (sku) DO UPDATE
               SET name = EXCLUDED.name, category = EXCLUDED.category,
                   price = EXCLUDED.price, sizes = EXCLUDED.sizes
            """,
            p,  # psycopg turns the Python list in p["sizes"] into a Postgres array.
        )
    count = conn.execute("SELECT count(*) AS n FROM products").fetchone()["n"]

make_store()  # Creates the store table, so the first chat does not have to.
print(f"Tables ready. products: {count}. Store table ready.")
