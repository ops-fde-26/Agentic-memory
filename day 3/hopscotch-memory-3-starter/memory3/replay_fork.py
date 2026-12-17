"""Replay and fork from an earlier checkpoint.

Run: python -m memory3.replay_fork <thread_id> [user_id]
(use the thread from python -m memory3.seed_planted_bug)

1. Find the checkpoint just BEFORE the wrong note "size 6-7Y": the one that holds
   only the parent's first message.
2. Replay: invoke the graph with no new input and that checkpoint's config. The
   steps after it run again, so the model writes the note afresh.
3. Fork: update_state on that checkpoint with the correct note. This writes a new
   checkpoint on a new branch; the old branch stays in the history.
4. Continue the conversation from the fork. The search now uses 5-6Y.

The newest checkpoint is now the fork's, so the thread continues from it.
"""

import sys

from langchain_core.messages import AIMessage, HumanMessage

from assistant.graph import graph

if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python -m memory3.replay_fork <thread_id> [user_id]")
    thread_id = sys.argv[1]
    user_id = sys.argv[2] if len(sys.argv) > 2 else "user_42"
    config = {"configurable": {"thread_id": thread_id, "user_id": user_id}}

    # 1. The checkpoint holding only the first question. History is newest first, so the last match is the oldest.
    target = None
    for snap in graph.get_state_history(config):
        # RedisSaver's history returns messages as raw dicts; get_state on the same checkpoint loads real messages.
        full = graph.get_state(snap.config)
        msgs = full.values.get("messages", [])
        if len(msgs) == 1 and msgs[-1].type == "human":
            target = full
    print("Checkpoint before the wrong note:", target.config["configurable"]["checkpoint_id"][-6:])
    print("  its last message:", target.values["messages"][-1].content)
    print("  next node:", target.next)

    # 2. Replay: no new input, and the earlier checkpoint's config. The agent step runs again.
    replayed = graph.invoke(None, target.config)
    print("\nREPLAY")
    print("A:", replayed["messages"][-1].content)

    # 3. Fork: write the correct note on top of the earlier checkpoint, as if the agent had written it.
    fork_config = graph.update_state(target.config, {"messages": [AIMessage("Noted: size 5-6Y, under 1,500 per item.")]}, as_node="agent")
    print("\nFORK: new checkpoint", fork_config["configurable"]["checkpoint_id"][-6:])

    # 4. Continue from the fork: the model now sees 5-6Y.
    result = graph.invoke({"messages": [HumanMessage("Show me jackets.")]}, fork_config)
    print("Q: Show me jackets.")
    print("A:", result["messages"][-1].content)
    print(f"\nRe-run python -m memory3.inspect_thread {thread_id} {user_id} to see the branches in the history.")
