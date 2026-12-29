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
    """Read everything the store holds about one parent.

    Args:
        store: The long-term memory store.
        user_id: The signed-in user's ID, from the token.

    Returns:
        A list of ``{"kind", "key", "value"}`` dicts, children first, at most
        ``MEMORY_LIMIT`` items.
    """
    items = store.search((user_id,), limit=MEMORY_LIMIT)
    # namespace[1] is "children" or "preferences"; sort so children come first.
    items.sort(key=lambda item: (item.namespace[1] != "children", item.key))
    return [{"kind": item.namespace[1], "key": item.key, "value": item.value} for item in items]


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
