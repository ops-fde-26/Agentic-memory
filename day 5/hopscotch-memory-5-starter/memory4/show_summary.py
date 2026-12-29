"""Show what a thread keeps after summarising. Run: python -m memory4.show_summary <thread_id> [user_id]

Prints the running summary, the messages still kept word for word, and how the
message count changed across the thread's checkpoints. The count drops at the
step where the summarise node ran. The thread ID is shown in the demo's
"Inside memory" panel.
"""

import sys

from assistant.graph import graph

if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python -m memory4.show_summary <thread_id> [user_id]")
    thread_id = sys.argv[1]
    user_id = sys.argv[2] if len(sys.argv) > 2 else "user_42"
    config = {"configurable": {"thread_id": thread_id, "user_id": user_id}}

    values = graph.get_state(config).values
    print("SUMMARY:\n" + (values.get("summary") or "(none yet: the thread is still short)"))
    print(f"\nKEPT WORD FOR WORD: {len(values.get('messages', []))} messages")
    for m in values.get("messages", []):
        text = " ".join(str(m.content).split())[:70] or f"asks for {m.tool_calls[0]['name']}"
        print(f"  {m.type:>5}: {text}")

    # Oldest first: the message count grows each step, and drops where summarise ran.
    print("\nMESSAGES PER CHECKPOINT, oldest first (writer):")
    for snap in reversed(list(graph.get_state_history(config))):
        writes = list((snap.metadata or {}).get("writes") or {})
        print(f"  step {snap.metadata.get('step'):>3}  {len(snap.values.get('messages', [])):>3} messages  {', '.join(writes)}")
