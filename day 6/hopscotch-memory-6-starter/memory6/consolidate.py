"""Background memory with consolidation: ADD, UPDATE, DELETE or NONE for each new fact.

Run: python -m memory6.consolidate                 (a built-in sample chat, user_test_m6)
     python -m memory6.consolidate <thread_id> <user_id>

Memory 5's background script only added facts. Real memory needs housekeeping:
a new size replaces the old one, a child the parent asks to forget is removed,
and a gift for someone else is ignored. The model sees what is stored now and
the chat, and returns one action per fact. The code checks every action before
it touches the store. This is the same loop the Mem0 paper describes, and
LangMem's create_memory_store_manager packages it as a library.
"""

import json
import sys

from langchain_core.messages import HumanMessage, SystemMessage

from assistant.config import PREFERENCE_TTL_MINUTES, llm
from assistant.graph import graph
from assistant.memories import children_ns, forget_user, load_memories, preferences_ns, memory_text
from assistant.tools import looks_like_policy

CONSOLIDATE_PROMPT = """You maintain a shop assistant's long-term memory about ONE parent.
You get the memories stored now and a chat. For each fact in the chat worth keeping, or each stored memory the chat changes, return one action:
- ADD: a new fact about the parent's OWN child or a lasting preference
- UPDATE: a stored memory that the chat changes (same kind and key, new value)
- DELETE: a stored memory the parent asked to forget, or that the chat shows is no longer true
- NONE: a fact that is not worth keeping (a gift for someone else, a one-off)
Never keep payment details, addresses, dates of birth, health information, or anything about prices or discounts.
Reply with JSON only. Every action has "action", "kind", "key" and "why". ADD and UPDATE also have "value":
{"actions": [
  {"action": "UPDATE", "kind": "children", "key": "kabir", "value": {"name": "Kabir", "size": "8-9Y"}, "why": "..."},
  {"action": "ADD", "kind": "preferences", "key": "school", "value": {"value": "Kabir starts school in June"}, "why": "..."},
  {"action": "DELETE", "kind": "children", "key": "meera", "why": "..."},
  {"action": "NONE", "kind": "children", "key": "cousin", "why": "..."}]}
"children" holds only a child's name and size, one entry per child, and the key is the child's name. Every other lasting fact, such as a child's hobby, is "preferences", and the key is its topic."""

SAMPLE_CHAT = """Parent: Hi again. Riya is 6-7Y now, she grew a lot.
Parent: Also I'm buying a frock for my niece, she is 2.
Parent: Please forget Aarav's details, he is my nephew, not my son.
Parent: And Riya has started swimming lessons."""


def plan(stored: str, chat: str) -> list[dict]:
    """Ask the model for one action per fact. Returns [] if the reply is not valid JSON."""
    reply = llm.invoke([SystemMessage(CONSOLIDATE_PROMPT),
                        HumanMessage(f"Stored now:\n{stored or '(nothing)'}\n\nChat:\n{chat}")]).content
    try:
        return json.loads(reply.strip().removeprefix("```json").removesuffix("```"))["actions"]
    except (json.JSONDecodeError, KeyError, TypeError):
        return []


def valid(a: dict) -> bool:
    """Check one action before applying it: a known action and kind, a key, and the right value shape."""
    if a.get("action") not in ("ADD", "UPDATE", "DELETE", "NONE") or a.get("kind") not in ("children", "preferences"):
        return False
    if a["action"] in ("ADD", "UPDATE"):
        v = a.get("value") or {}
        ok = (v.get("name") and v.get("size")) if a["kind"] == "children" else v.get("value")
        return bool(ok and a.get("key")) and not looks_like_policy(json.dumps(v))
    return a["action"] == "NONE" or bool(a.get("key"))


def apply(store, user_id: str, actions: list[dict]) -> None:
    """Apply the checked actions to the store, and print what happened to each."""
    for a in actions:
        if not valid(a):
            print("  skipped (failed the check):", a)
            continue
        ns = children_ns(user_id) if a["kind"] == "children" else preferences_ns(user_id)
        key = a.get("key", "").strip().lower()
        if a["action"] in ("ADD", "UPDATE"):
            # Same rule as the tools: preferences expire when unused, children do not.
            ttl = None if a["kind"] == "children" else PREFERENCE_TTL_MINUTES
            store.put(ns, key, a["value"], ttl=ttl)  # put inserts or replaces
        elif a["action"] == "DELETE":
            store.delete(ns, key)
        print(f"  {a['action']:6} {a['kind']}/{key}: {a.get('why', '')}")


if __name__ == "__main__":
    store = graph.store
    if len(sys.argv) >= 3:
        thread_id, user_id = sys.argv[1], sys.argv[2]
        messages = graph.get_state({"configurable": {"thread_id": thread_id}}).values.get("messages", [])
        chat = "\n".join(f"{'Parent' if m.type == 'human' else 'Assistant'}: {m.content}"
                         for m in messages if m.type in ("human", "ai") and m.content)
    else:
        user_id, chat = "user_test_m6", SAMPLE_CHAT
        # Start from a known state: Riya at 5-6Y and Aarav at 4-5Y, saved in an earlier chat.
        forget_user(store, user_id)  # Clear what the last run of this script left.
        store.put(children_ns(user_id), "riya", {"name": "Riya", "size": "5-6Y"})
        store.put(children_ns(user_id), "aarav", {"name": "Aarav", "size": "4-5Y"})

    before = memory_text(load_memories(store, user_id))
    print("before:\n" + before + "\n\nactions:")
    apply(store, user_id, plan(before, chat))
    print("\nafter:\n" + memory_text(load_memories(store, user_id)))
