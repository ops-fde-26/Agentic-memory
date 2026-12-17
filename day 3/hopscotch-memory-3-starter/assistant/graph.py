"""The LangGraph agent, persisted by a checkpointer (Memory 3).

Each request runs this graph once:

    START -> agent -> (tools -> agent)* -> END

What changed from Memory 2:

- ``load_memory`` and ``save_memory`` are gone. The checkpointer saves the whole
  state after every step and loads it back at the start of the next call, keyed
  by ``config["configurable"]["thread_id"]``.
- The state is plain ``MessagesState``. Each call adds only the new question;
  the earlier messages come back from the checkpoint.
- Tool calls and tool results are now saved too, because they are part of state.
- The whole saved thread is sent to the model on every call.

The user ID still comes from the token, through config, and never from the model.
"""

from typing import Literal

from langchain_core.messages import SystemMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from assistant.checkpointer import make_checkpointer
from assistant.config import llm
from assistant.prompts import SYSTEM_PROMPT
from assistant.tools import TOOLS

# The model with the tool schemas attached, built once and reused for every request.
llm_with_tools = llm.bind_tools(TOOLS)


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------
def agent(state: MessagesState):
    """Node: call the model with the system prompt and the whole thread so far.

    Returns:
        A state update that appends the model's reply: a final answer or a tool request.
    """
    # The system prompt is added on every call and is never saved in the checkpoint.
    response = llm_with_tools.invoke([SystemMessage(SYSTEM_PROMPT)] + state["messages"])
    return {"messages": [response]}


def after_agent(state: MessagesState) -> Literal["tools", "__end__"]:
    """Edge: run the tools if the model asked for any, otherwise finish."""
    if state["messages"][-1].tool_calls:
        return "tools"
    return END


# ---------------------------------------------------------------------------
# Graph
# ---------------------------------------------------------------------------
def build_graph():
    """Assemble and compile the agent graph, with the checkpointer from ``checkpointer.py``.

    Returns:
        The compiled graph. Call it with
        ``graph.invoke({"messages": [HumanMessage(text)]}, config)``, where
        ``config["configurable"]`` holds ``thread_id`` and ``user_id``.
    """
    graph = StateGraph(MessagesState)
    graph.add_node("agent", agent)
    graph.add_node("tools", ToolNode(TOOLS))

    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", after_agent)
    graph.add_edge("tools", "agent")

    # The one line that adds persistence.
    return graph.compile(checkpointer=make_checkpointer())


# Built once when the copy starts, then reused for every request.
graph = build_graph()


# ---------------------------------------------------------------------------
# Self-test: python -m assistant.graph
# Expected: three answers. The jacket search uses the size and budget from the
# first message, "the second one" is added to the cart, and the saved thread
# holds the tool calls as well as the questions and answers.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uuid

    from langchain_core.messages import HumanMessage

    from assistant.config import redis_client
    from assistant.tools import cart_key

    redis_client.delete(cart_key("user_test"))  # Start from an empty cart on every run.
    # A fresh thread ID on every run, so the test never reads an old thread.
    config = {"configurable": {"user_id": "user_test", "thread_id": f"thread_try_{uuid.uuid4().hex[:6]}"}}
    questions = [
        "My son is 5 and wears 5-6Y. Keep each item under 1,500 rupees.",
        "Show me jackets.",
        "Add the second one.",
    ]
    for question in questions:
        # Only the new question goes in. The checkpointer brings back the rest.
        result = graph.invoke({"messages": [HumanMessage(question)]}, config)
        print("Q:", question)
        print("A:", result["messages"][-1].content, "\n")

    saved = graph.get_state(config).values["messages"]
    print("saved messages:", len(saved), "| by type:", {t: sum(m.type == t for m in saved) for t in ("human", "ai", "tool")})
    print("checkpoints in this thread:", len(list(graph.get_state_history(config))))
