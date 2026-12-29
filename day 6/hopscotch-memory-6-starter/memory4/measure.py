"""Compare the three context strategies on the same 12-turn chat. Run: python -m memory4.measure

The same scripted chat runs three times, on three fresh threads, once per
strategy: none, trim and summary. For every turn it prints the input tokens the
model was billed for (all model calls in that turn, summary calls included) and
how many messages the thread holds after the turn. The last turn asks for the
size and budget from turn 1, to show what each strategy forgot.

It uses an InMemorySaver, so it does not write to your Redis Cloud database.
About 80 model calls in total (gpt-4o-mini).

Optional: python -m memory4.measure none trim   (run only some strategies)
"""

import sys
import uuid

from langchain_core.callbacks import UsageMetadataCallbackHandler
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from assistant.config import MAX_CONTEXT_TOKENS, SUMMARY_AFTER, redis_client
from assistant.graph import build_graph
from assistant.tools import cart_key

TURNS = [
    "My daughter is 4 and wears 4-5Y. Keep each item under 1,500 rupees.",
    "Show me jackets.",
    "Tell me more about the first one.",
    "Add it to the cart.",
    "Now show me sweaters.",
    "Which of these is warmest?",
    "Add that one too.",
    "Do you have any accessories?",
    "Add the cheapest accessory.",
    "What is in my cart now?",
    "Show me jackets again, in a different colour.",
    "What size and budget did I give you at the start?",
]


def run(strategy: str) -> list:
    """Run the whole chat with one strategy. Returns one row per turn: (input tokens, saved messages)."""
    # Memory 5: a fresh InMemoryStore too, so long-term memory from earlier runs cannot help the recall test.
    graph = build_graph(checkpointer=InMemorySaver(), store=InMemoryStore())
    user_id = f"user_measure_{strategy}"
    redis_client.delete(cart_key(user_id))
    config = {"configurable": {"user_id": user_id, "thread_id": f"measure_{uuid.uuid4().hex[:6]}",
                               "memory_strategy": strategy}}
    rows = []
    for text in TURNS:
        usage = UsageMetadataCallbackHandler()  # counts the tokens of every model call in this turn
        result = graph.invoke({"messages": [HumanMessage(text)]}, {**config, "callbacks": [usage]})
        tokens = sum(u.get("input_tokens", 0) for u in usage.usage_metadata.values())
        rows.append((tokens, len(result["messages"])))
    state = graph.get_state(config).values
    rows.append(result["messages"][-1].content)
    rows.append(state.get("summary", ""))
    redis_client.delete(cart_key(user_id))
    return rows


if __name__ == "__main__":
    strategies = sys.argv[1:] or ["none", "trim", "summary"]
    print(f"MAX_CONTEXT_TOKENS={MAX_CONTEXT_TOKENS}, SUMMARY_AFTER={SUMMARY_AFTER}\n")
    results = {s: run(s) for s in strategies}

    print("turn | " + " | ".join(f"{s:>16}" for s in strategies))
    print("     | " + " | ".join(f"{'tokens  saved':>16}" for _ in strategies))
    for i in range(len(TURNS)):
        print(f"{i + 1:>4} | " + " | ".join(f"{results[s][i][0]:>8} {results[s][i][1]:>7}" for s in strategies))
    print("total| " + " | ".join(f"{sum(r[0] for r in results[s][:len(TURNS)]):>8}        " for s in strategies))

    print(f"\nLast question: {TURNS[-1]}")
    for s in strategies:
        print(f"  {s:>8}: {results[s][len(TURNS)]}")
    if "summary" in results:
        print("\nThe running summary at the end:\n" + (results["summary"][len(TURNS) + 1] or "(none)"))
