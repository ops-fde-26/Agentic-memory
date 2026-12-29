"""The long-term memory store: PostgresStore (Memory 5), with forgetting by time (Memory 6).

A checkpointer remembers one chat (a thread). A store remembers a user, across
all their chats. LangGraph keeps each memory as a JSON document under a
namespace (like a folder) and a key (like a file name):

    namespace ("user_42", "children")     key "riya"      value {"name": "Riya", "size": "5-6Y"}
    namespace ("user_42", "preferences")  key "budget"    value {"value": "under 1,500 per item"}

Memory 6 adds a TTL (forgetting by time) to the same store. An item written with
``ttl=`` minutes gets an ``expires_at`` time, and ``refresh_on_read`` restarts the
clock every time the item is read. A background sweeper deletes expired items.
Until the sweeper runs, an expired item is still in the table and can still be read.
"""

from langgraph.store.postgres import PostgresStore

from assistant.db import pool


def make_store() -> PostgresStore:
    """Create the PostgresStore on the shared pool, with TTL.

    Returns:
        A ready-to-use store, to pass to ``graph.compile(store=...)``.
    """
    store = PostgresStore(
        conn=pool,
        # Memory 6: forgetting by time. Items written without ttl= never expire.
        ttl={"refresh_on_read": True, "sweep_interval_minutes": 5},
    )
    # Creates the store's tables and indexes (the "migrations"). Safe to call on every start.
    store.setup()
    # A background thread that deletes expired items every sweep_interval_minutes.
    store.start_ttl_sweeper()
    return store


# ---------------------------------------------------------------------------
# Self-test: python -m assistant.store
# Expected: one memory written, read back, then found by a prefix search.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uuid

    store = make_store()
    user_id = f"user_test_{uuid.uuid4().hex[:6]}"  # A new parent on every run.
    store.put((user_id, "children"), "riya", {"name": "Riya", "size": "5-6Y"})
    print("get:", store.get((user_id, "children"), "riya").value)
    print("search:", [item.value for item in store.search((user_id,))])
    store.stop_ttl_sweeper()
