"""The long-term memory store: PostgresStore (Memory 5).

A checkpointer remembers one chat (a thread). A store remembers a user, across
all their chats. LangGraph keeps each memory as a JSON document under a
namespace (like a folder) and a key (like a file name):

    namespace ("user_42", "children")     key "aarav"     value {"name": "Aarav", "size": "5-6Y"}
    namespace ("user_42", "preferences")  key "budget"    value {"value": "under 1,500 per item"}

``PostgresStore`` saves these rows in a ``store`` table in Postgres. It uses the
same connection pool as the app's tables (``db.py``).
"""

from langgraph.store.postgres import PostgresStore

from assistant.db import pool


def make_store() -> PostgresStore:
    """Create the PostgresStore on the shared pool and create its tables if needed.

    Returns:
        A ready-to-use store, to pass to ``graph.compile(store=...)``.
    """
    store = PostgresStore(conn=pool)
    # Creates the store's tables and indexes (the "migrations"). Safe to call on every start.
    store.setup()
    return store


# ---------------------------------------------------------------------------
# Self-test: python -m assistant.store
# Expected: one memory written, read back, then found by a prefix search.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uuid

    store = make_store()
    user_id = f"user_test_{uuid.uuid4().hex[:6]}"  # A new parent on every run.
    store.put((user_id, "children"), "aarav", {"name": "Aarav", "size": "5-6Y"})
    print("get:", store.get((user_id, "children"), "aarav").value)
    print("search:", [item.value for item in store.search((user_id,))])
