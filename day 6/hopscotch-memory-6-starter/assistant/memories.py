"""Long-term memory for one parent: what is kept and how it is read (Memory 5).

The layout comes from the Memory 4 design exercise:

- ``(user_id, "children")``: one item per child, key = the child's name in lower
  case. Value ``{"name": "Aarav", "size": "5-6Y", "note": "..."}``. Semantic memory.
- ``(user_id, "preferences")``: one item per topic, key = the topic. Value
  ``{"value": "under 1,500 per item"}``. Semantic or procedural memory.
- Past orders are episodic memory too, but they already live in the ``orders``
  table, so they are read with the ``past_orders`` tool, not copied into the store.

Every namespace starts with the user ID, which comes from the sign-in token. One
search on the prefix ``(user_id,)`` therefore finds everything about one parent,
and nothing about anyone else.
"""

from langgraph.store.base import BaseStore

from assistant.config import MEMORY_LIMIT


def children_ns(user_id: str) -> tuple[str, str]:
    """The namespace for a parent's children: ``(user_id, "children")``."""
    return (user_id, "children")


def preferences_ns(user_id: str) -> tuple[str, str]:
    """The namespace for a parent's preferences: ``(user_id, "preferences")``."""
    return (user_id, "preferences")


def load_memories(store: BaseStore, user_id: str) -> list[dict]:
    """Read what the store holds about one parent, for one prompt.

    Memory 6 reads the two namespaces separately:

    - Children are always loaded. They are few, and the agent needs every size.
      (In Memory 5 one search with a limit could drop a child behind 20 newer
      preferences.)
    - Preferences are the newest ones, up to ``MEMORY_LIMIT``.

    Args:
        store: The long-term memory store.
        user_id: The signed-in user's ID, from the token.

    Returns:
        A list of ``{"kind", "key", "value"}`` dicts, children first.
    """
    children = store.search(children_ns(user_id), limit=MEMORY_LIMIT)
    preferences = store.search(preferences_ns(user_id), limit=MEMORY_LIMIT)
    children.sort(key=lambda item: item.key)
    return [{"kind": item.namespace[1], "key": item.key, "value": item.value} for item in children + preferences]


def forget_user(store: BaseStore, user_id: str) -> int:
    """Delete every long-term memory of one parent. Returns how many items were deleted."""
    deleted = 0
    for ns in (children_ns(user_id), preferences_ns(user_id)):
        # search() returns at most `limit` items, so repeat until the namespace is empty.
        while items := store.search(ns, limit=100):
            for item in items:
                store.delete(item.namespace, item.key)
                deleted += 1
    return deleted


def memory_text(memories: list[dict]) -> str:
    """Turn the parent's memories into short lines for the system prompt.

    Returns:
        One line per memory, such as ``- child Aarav: size 5-6Y``, or an empty
        string when there are none.
    """
    lines = []
    for m in memories:
        v = m["value"]
        if m["kind"] == "children":
            note = f" ({v['note']})" if v.get("note") else ""
            lines.append(f"- child {v['name']}: size {v['size']}{note}")
        else:
            lines.append(f"- {m['key']}: {v['value']}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Self-test: python -m assistant.memories
# Expected: two memory lines, the child first.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    from assistant.store import make_store

    import uuid

    store = make_store()
    user_id = f"user_test_{uuid.uuid4().hex[:6]}"  # A new parent on every run.
    store.put(children_ns(user_id), "aarav", {"name": "Aarav", "size": "5-6Y", "note": ""})
    store.put(preferences_ns(user_id), "budget", {"value": "under 1,500 per item"})
    print(memory_text(load_memories(store, user_id)))
