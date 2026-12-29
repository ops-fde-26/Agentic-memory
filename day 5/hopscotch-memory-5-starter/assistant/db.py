"""The Postgres connection pool, shared by the tables and the store (Memory 5).

Memory 1 opened one Redis pool per running copy of the app. Postgres follows the
same rule: one pool per copy, created when the copy starts, reused by every
request. Opening a new Postgres connection costs a network round trip, a TLS
handshake and a login, so a request must never open its own connection.

The pool settings are the ones ``PostgresStore`` needs, so the store and the
app's own queries share one pool:

- ``autocommit=True``: each statement commits by itself. Code that needs several
  statements to succeed or fail together opens a transaction with
  ``conn.transaction()`` (see ``place_order`` in ``tools.py``).
- ``row_factory=dict_row``: rows come back as dicts, such as ``{"sku": "JK-101", ...}``.
- ``prepare_threshold=0``: no server-side prepared statements. PostgresStore
  sets the same value; it avoids errors behind a connection pooler such as PgBouncer.
"""

import atexit

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from assistant.config import DATABASE_URL

# One pool per running copy. max_size caps how many connections this copy may hold,
# so ten copies of the app cannot exhaust a small database's connection limit.
pool = ConnectionPool(
    DATABASE_URL,
    min_size=1,
    max_size=5,
    kwargs={"autocommit": True, "row_factory": dict_row, "prepare_threshold": 0},
    open=True,
)
# Close the pool's connections cleanly when the program exits.
atexit.register(pool.close)


def get_product(sku: str) -> dict | None:
    """Read one product from the ``products`` table.

    Args:
        sku: The product's SKU, such as ``"JK-101"``. Case does not matter.

    Returns:
        The product as a dict (sku, name, category, price, sizes), or None if no
        product has that SKU.
    """
    with pool.connection() as conn:
        # %s is a parameter: psycopg sends the value separately from the SQL text,
        # so a value can never change the query (no SQL injection).
        return conn.execute(
            "SELECT sku, name, category, price, sizes FROM products WHERE sku = %s",
            (sku.upper(),),
        ).fetchone()


# ---------------------------------------------------------------------------
# Self-test: python -m assistant.db
# Expected: the Postgres version, then the product count (12 after memory5.seed).
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    with pool.connection() as conn:
        print(conn.execute("SELECT version()").fetchone()["version"])
        print("products:", conn.execute("SELECT count(*) AS n FROM products").fetchone()["n"])
    print(get_product("jk-102"))
