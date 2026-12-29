"""Look inside a saved thread. Run: python -m memory3.inspect_thread <thread_id> [user_id]

Prints the latest state (what the next call will load), then the thread's history,
newest first: one checkpoint per graph step, with its parent checkpoint, how it
was made (input, loop or update) and the last message at that point. Tool calls
and tool results are listed too, because the checkpointer saves the whole state.
After a replay or a fork, more than one checkpoint has the same parent: that is
where the branches split. The thread ID is shown in the demo's "Inside memory"
panel.
"""

import sys

from assistant.graph import graph


def describe(message) -> str:
    """One short line for a message: its type, then its tool calls or its first words."""
    if getattr(message, "tool_calls", None):
        calls = ", ".join(f"{c['name']}({c['args']})" for c in message.tool_calls)
        return f"ai asks for tools: {calls}"
    text = " ".join(str(message.content).split())
    return f"{message.type}: {text[:60]}"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python -m memory3.inspect_thread <thread_id> [user_id]")
    thread_id = sys.argv[1]
    user_id = sys.argv[2] if len(sys.argv) > 2 else "user_test"
    config = {"configurable": {"thread_id": thread_id, "user_id": user_id}}

    # get_state: the latest checkpoint, the one the next graph.invoke will start from.
    state = graph.get_state(config)
    messages = state.values.get("messages", [])
    print(f"LATEST STATE of {thread_id}: {len(messages)} messages, next node: {state.next or 'none (finished)'}")
    for i, m in enumerate(messages):
        print(f"  {i:2d}. {describe(m)}")

    # get_state_history: every checkpoint of the thread, newest first.
    print("\nHISTORY, newest first (checkpoint, parent, step, source, last message):")
    for snap in graph.get_state_history(config):
        # RedisSaver's history returns messages as raw dicts; get_state on the same checkpoint loads real messages.
        msgs = graph.get_state(snap.config).values.get("messages", [])
        parent = snap.parent_config["configurable"]["checkpoint_id"][-6:] if snap.parent_config else "-"
        last = describe(msgs[-1]) if msgs else "(empty)"
        meta = snap.metadata or {}
        print(f"  {snap.config['configurable']['checkpoint_id'][-6:]}  <- {parent:<6}  step {meta.get('step')!s:>2}  {meta.get('source', '?'):<6}  {last}")
