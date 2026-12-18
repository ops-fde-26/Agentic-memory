"""Prepare a saved chat with a wrong size. Run: python -m memory3.seed_planted_bug

Writes a short chat for the sample login (asha@example.com, user_42) straight into
the checkpointer, without calling the model. The parent says 5-6Y, but the
assistant notes 6-7Y, so every search after that uses the wrong size. The
thread's history shows the step where it went wrong, and the replay and fork
start from just before it.

The chat is added to the user's chat list, so signing in opens it in the demo.
"""

import json
import uuid

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from assistant.data import PRODUCTS
from assistant.graph import graph
from assistant.memory import touch_thread

USER_ID = "user_42"  # asha@example.com

if __name__ == "__main__":
    thread_id = f"thread_bug_{uuid.uuid4().hex[:6]}"
    config = {"configurable": {"thread_id": thread_id, "user_id": USER_ID}}
    wrong = [p for p in PRODUCTS if p["category"] == "jacket" and "6-7Y" in p["sizes"]]

    # Each update_state call writes one checkpoint, as if that node had produced the message.
    # A parent's message is the graph's input, so it is recorded as coming from __start__.
    graph.update_state(config, {"messages": [HumanMessage("My son wears 5-6Y. Keep each item under 1,500.")]}, as_node="__start__")
    graph.update_state(config, {"messages": [AIMessage("Noted: size 6-7Y, under 1,500 per item.")]}, as_node="agent")  # the wrong size
    graph.update_state(config, {"messages": [HumanMessage("Show me jackets.")]}, as_node="__start__")
    graph.update_state(config, {"messages": [AIMessage("", tool_calls=[{"name": "search_products", "id": "call_seed_1",
                        "args": {"category": "jacket", "size": "6-7Y", "max_price": 1500}}])]}, as_node="agent")
    graph.update_state(config, {"messages": [ToolMessage(json.dumps(wrong), tool_call_id="call_seed_1", name="search_products")]}, as_node="tools")
    listing = "\n".join(f"{i}. {p['name']} ({p['sku']}) INR {p['price']}" for i, p in enumerate(wrong, 1))
    graph.update_state(config, {"messages": [AIMessage(f"Here are jackets in 6-7Y:\n{listing}")]}, as_node="agent")

    touch_thread(USER_ID, thread_id)  # Add it to the user's chat list, so signing in opens it.
    print("Saved thread:", thread_id)
    print(f"Inspect it with: python -m memory3.inspect_thread {thread_id} {USER_ID}")
