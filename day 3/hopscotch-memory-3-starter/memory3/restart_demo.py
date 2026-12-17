"""The chat survives a restart.

Run it twice, as two separate processes:

    python -m memory3.restart_demo write     # tells the assistant the size and budget
    python -m memory3.restart_demo read      # a NEW process asks for them back

With RedisSaver the second process answers with the size and budget: the
first process saved the thread in Redis, and the second loads it from there.
"""

import sys

from langchain_core.messages import HumanMessage

from assistant.graph import graph

# A fixed thread, so the second process finds the first one's chat.
CONFIG = {"configurable": {"user_id": "user_test", "thread_id": "thread_restart_demo"}}

if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else "write"

    if step == "write":
        question = "My son wears 5-6Y and my budget is 1,500 per item. Just note it for now."
    else:
        question = "Which size and budget did I give you?"

    result = graph.invoke({"messages": [HumanMessage(question)]}, CONFIG)
    print("Q:", question)
    print("A:", result["messages"][-1].content)
    print("\nmessages saved in this thread:", len(graph.get_state(CONFIG).values["messages"]))
