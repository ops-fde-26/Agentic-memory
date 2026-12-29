"""Show what the store keeps about one parent. Run: python -m memory5.show_memories [user_id]

It prints the parent's memories twice:
1. Through the store API (``store.search``), the way the agent reads them.
2. Straight from the ``store`` table with SQL, to show the store is an ordinary
   Postgres table: one row per memory, the namespace saved as text in ``prefix``.

user_id defaults to user_42 (asha@example.com).
"""

import json
import sys

from assistant.db import pool
from assistant.memories import load_memories
from assistant.store import make_store

user_id = sys.argv[1] if len(sys.argv) > 1 else "user_42"
store = make_store()

print(f"1. store.search(('{user_id}',))")
memories = load_memories(store, user_id)
for m in memories:
    print(f"   {m['kind']:<12} {m['key']:<10} {json.dumps(m['value'])}")
if not memories:
    print("   (nothing saved yet)")

print("\n2. SELECT prefix, key, value, updated_at FROM store WHERE prefix LIKE '<user_id>.%'")
with pool.connection() as conn:
    rows = conn.execute(
        "SELECT prefix, key, value, updated_at FROM store WHERE prefix LIKE %s ORDER BY prefix, key",
        (f"{user_id}.%",),
    ).fetchall()
for r in rows:
    print(f"   {r['prefix']:<20} {r['key']:<10} {json.dumps(r['value'])}  updated {r['updated_at']:%Y-%m-%d %H:%M}")
