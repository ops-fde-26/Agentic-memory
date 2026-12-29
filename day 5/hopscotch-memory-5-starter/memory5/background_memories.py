"""Stretch: write long-term memories in the BACKGROUND, after a chat, instead of on the hot path.

Run: python -m memory5.background_memories <thread_id> [user_id]

The tools in ``tools.py`` save memories during the chat (the hot path): the
memory is there at once, but each save is an extra tool call the parent waits
for. This script shows the other choice from Memory 4's design exercise: a
separate job reads a finished chat, asks the model which facts are worth
keeping, and writes them to the store. Nobody waits for it. In actual systems it
runs on a schedule or from a queue, for example ten minutes after a chat goes quiet.

The extraction prompt follows the same rules as the system prompt: own children
only, no gifts, nothing sensitive. The output is checked before it is written.
"""

import json
import sys

from langchain_core.messages import HumanMessage, SystemMessage

from assistant.config import llm
from assistant.context import as_text
from assistant.graph import graph
from assistant.memories import children_ns, load_memories, preferences_ns

EXTRACT_PROMPT = """Read the shopping chat and list the facts worth remembering about this parent for future chats.
Only the parent's OWN children (not gifts for others) and lasting preferences (budget, colours, brands).
Never include payment details, addresses, dates of birth or health information.
Reply with JSON only, in this shape:
{"children": [{"name": "Aarav", "size": "5-6Y"}], "preferences": [{"topic": "budget", "value": "under 1,500"}]}
Use empty lists if there is nothing to keep."""


def extract(transcript: str) -> dict:
    """Ask the model for the facts to keep. Returns empty lists if the reply is not valid JSON."""
    reply = llm.invoke([SystemMessage(EXTRACT_PROMPT), HumanMessage(transcript)]).content
    try:
        data = json.loads(reply.strip().removeprefix("```json").removesuffix("```"))
    except json.JSONDecodeError:
        return {"children": [], "preferences": []}
    return {"children": data.get("children", []), "preferences": data.get("preferences", [])}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python -m memory5.background_memories <thread_id> [user_id]")
    thread_id = sys.argv[1]
    user_id = sys.argv[2] if len(sys.argv) > 2 else "user_42"

    state = graph.get_state({"configurable": {"thread_id": thread_id}}).values
    transcript = (f"Notes: {state['summary']}\n" if state.get("summary") else "") + as_text(state.get("messages", []))
    facts = extract(transcript)

    store = graph.store
    for child in facts["children"]:
        # Check the model's output before writing it: a name and a size, nothing else.
        if child.get("name") and child.get("size"):
            value = {"name": child["name"].title(), "size": child["size"], "note": "saved in the background"}
            store.put(children_ns(user_id), child["name"].lower(), value)
    for pref in facts["preferences"]:
        if pref.get("topic") and pref.get("value"):
            store.put(preferences_ns(user_id), pref["topic"].lower(), {"value": pref["value"]})

    print("extracted:", facts)
    print("store now:", load_memories(store, user_id))
