"""Check the Postgres connection before the session. Run: python -m memory5.check_postgres

It checks, in order: DATABASE_URL is set, the server answers, and which of the
Hopscotch tables exist yet. It stops at the first failure with a hint.
"""

import psycopg

from assistant.config import DATABASE_URL

try:
    # One plain connection, outside the app's pool, so a failure here is easy to read.
    with psycopg.connect(DATABASE_URL, connect_timeout=10) as conn:
        version = conn.execute("SHOW server_version").fetchone()[0]
        print(f"1. Connected: PostgreSQL {version}")
        tables = [row[0] for row in conn.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY 1"
        )]
except psycopg.OperationalError as e:
    raise SystemExit(
        "1. Connection FAILED.\n"
        f"   {str(e).strip().splitlines()[0]}\n"
        "   Check DATABASE_URL in .env: user, password, host, port and database name.\n"
        "   Local: is the Postgres service running? Neon: does the URL end with ?sslmode=require?"
    )

needed = ["products", "orders", "order_items", "store"]
missing = [t for t in needed if t not in tables]
print("2. Tables:", ", ".join(tables) or "(none yet)")
if missing:
    print("   Missing:", ", ".join(missing), "-> run: python -m memory5.seed")
else:
    print("\nAll set.")
