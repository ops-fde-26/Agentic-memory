"""Forgetting by time: watch a store item expire.

Run: python -m memory6.ttl_demo

A preference is written with ttl=0.05 minutes (3 seconds). The script shows the
expires_at column in Postgres, waits, and reads the item before and after one sweep.
Lesson: an expired item is only deleted when the sweeper runs. In the app the
sweeper runs by itself every 5 minutes (store.py), so "forgotten" can lag by up to
that long. For erasure on request, delete at once (forget_child, DELETE /me).
"""

import time
import uuid

from assistant.db import pool
from assistant.memories import preferences_ns
from assistant.store import make_store

store = make_store()
user_id = f"user_test_{uuid.uuid4().hex[:6]}"
ns = preferences_ns(user_id)

store.put(ns, "colours", {"value": "avoids pink"}, ttl=0.05)  # 3 seconds
store.put(ns, "budget", {"value": "under 1,500"})               # no ttl: never expires

with pool.connection() as conn:
    rows = conn.execute(
        "SELECT key, expires_at FROM store WHERE prefix = %s ORDER BY key", (".".join(ns),)
    ).fetchall()
print("in Postgres now:")
for row in rows:
    print(f"  {row['key']:8} expires_at={row['expires_at']}")

print("\nwaiting 5 seconds...")
time.sleep(5)
# Expired is not the same as deleted: until the sweeper runs, the row is still there.
item = store.get(ns, "colours")
print("get colours before the sweep:", item.value if item else None)
print("sweep deleted", store.sweep_ttl(), "expired row(s)")
item = store.get(ns, "colours")
print("get colours after the sweep: ", item.value if item else None)
print("get budget:                  ", store.get(ns, "budget").value)
store.stop_ttl_sweeper()
