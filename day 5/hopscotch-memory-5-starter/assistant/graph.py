"""The LangGraph agent, persisted by a checkpointer (Memory 3), with context control (Memory 4).

Each request runs this graph once:

    START -> agent -> (tools -> agent)* -> [summarise] -> END

What changed from Memory 2:

- ``load_memory`` and ``save_memory`` are gone. The checkpointer saves the whole
  state after every step and loads it back at the start of the next call, keyed
  by ``config["configurable"]["thread_id"]``.
- The state is plain ``MessagesState``. Each call adds only the new question;
  the earlier messages come back from the checkpoint.
- Tool calls and tool results are now saved too, because they are part of state.
- Memory 3 sent the whole saved thread to the model on every call.

What changed in Memory 4:

- The state adds a ``summary`` key next to ``messages``.
- ``agent`` sends the system prompt, the summary and a trimmed thread
  (``context.trim_for_model``) instead of the whole thread.
- After a final answer, ``summarise`` folds old messages into the summary and
  deletes them from the state, so the saved thread stops growing.
- MEMORY_STRATEGY in .env chooses none, trim or summary. A run can override it
  with ``config["configurable"]["memory_strategy"]`` (memory4/measure.py does).

What changed in Memory 5:

- The graph is compiled with a store (``PostgresStore``) as well as a checkpointer.
  The checkpointer remembers one chat; the store remembers the parent across chats.
- ``agent`` reads the parent's memories from the store on every call and adds
  them to the prompt, after the system prompt and before the summary.
- New tools write memories (``remember_child``, ``remember_preference``) and
  read and write orders in Postgres (``place_order``, ``past_orders``).

The user ID still comes from the token, through config, and never from the model.
"""

from typing import Literal

from langchain_core.messages import SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.store.base import BaseStore

from assistant.checkpointer import make_checkpointer
from assistant.config import MEMORY_STRATEGY, SUMMARY_AFTER, llm
from assistant.context import summarise, summary_message, trim_for_model
from assistant.memories import load_memories, memory_text
from assistant.prompts import MEMORY_HEADER, SYSTEM_PROMPT
from assistant.store import make_store
from assistant.tools import TOOLS

# The model with the tool schemas attached, built once and reused for every request.
llm_with_tools = llm.bind_tools(TOOLS)


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
class State(MessagesState):
    """The messages, plus a running summary of the messages that were deleted."""

    summary: str


def strategy(config: RunnableConfig) -> str:
    """The context strategy for this run: from the config if given, else from .env."""
    return config["configurable"].get("memory_strategy", MEMORY_STRATEGY)


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------
def long_term_message(store: BaseStore, user_id: str) -> list:
    """The parent's long-term memories as one system message, or [] if there are none."""
    text = memory_text(load_memories(store, user_id))
    return [SystemMessage(f"{MEMORY_HEADER}\n{text}")] if text else []


def agent(state: State, config: RunnableConfig, *, store: BaseStore):
    """Node: call the model with the system prompt, long-term memories, the summary and the thread.

    LangGraph passes ``store`` because the graph was compiled with ``store=``.

    Returns:
        A state update that appends the model's reply: a final answer or a tool request.
    """
    messages = state["messages"]
    if strategy(config) != "none":
        # The saved thread does not change. Only what the model sees is cut.
        messages = trim_for_model(messages)
    # Memory 5: read what the store knows about this parent, on every call, so a memory
    # saved earlier in this chat (or in another chat) is used straight away.
    memories = long_term_message(store, config["configurable"]["user_id"])
    # Order: the fixed system prompt first (prompt caching), then memories, summary, messages.
    prompt = [SystemMessage(SYSTEM_PROMPT)] + memories + summary_message(state.get("summary", ""))
    response = llm_with_tools.invoke(prompt + messages)
    return {"messages": [response]}


def after_agent(state: State, config: RunnableConfig) -> Literal["tools", "summarise", "__end__"]:
    """Edge: run the tools if the model asked for any; otherwise summarise if the thread is long, then finish."""
    if state["messages"][-1].tool_calls:
        return "tools"
    # Summarise only after a final answer, so no tool request is left without its result.
    if strategy(config) == "summary" and len(state["messages"]) > SUMMARY_AFTER:
        return "summarise"
    return END


# ---------------------------------------------------------------------------
# Graph
# ---------------------------------------------------------------------------
def build_graph(checkpointer=None, store=None):
    """Assemble and compile the agent graph, with a checkpointer and a store.

    Args:
        checkpointer: Optional. memory4/measure.py passes an InMemorySaver so the
            comparison does not fill the Redis Cloud database.
        store: Optional. Defaults to the PostgresStore from ``store.py``. Tests can
            pass an InMemoryStore.

    Returns:
        The compiled graph. Call it with
        ``graph.invoke({"messages": [HumanMessage(text)]}, config)``, where
        ``config["configurable"]`` holds ``thread_id`` and ``user_id``.
    """
    graph = StateGraph(State)
    graph.add_node("agent", agent)
    graph.add_node("tools", ToolNode(TOOLS))
    graph.add_node("summarise", summarise)

    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", after_agent)
    graph.add_edge("tools", "agent")
    graph.add_edge("summarise", END)

    # Memory 3 added the checkpointer (one chat). Memory 5 adds the store (one parent, every chat).
    return graph.compile(checkpointer=checkpointer or make_checkpointer(), store=store or make_store())


# Built once when the copy starts, then reused for every request.
graph = build_graph()


# ---------------------------------------------------------------------------
# Self-test: python -m assistant.graph
# Expected: in chat 1 the parent gives the size and the assistant saves it with
# remember_child. Chat 2 is a NEW thread, so the checkpointer has nothing, yet the
# jacket search uses 5-6Y: the size came from the store.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uuid

    from langchain_core.messages import HumanMessage

    from assistant.config import redis_client
    from assistant.tools import cart_key

    store = graph.store
    user_id = f"user_test_{uuid.uuid4().hex[:6]}"  # A new parent on every run: no memories yet.
    redis_client.delete(cart_key(user_id))

    def run(thread_id: str, question: str) -> None:
        config = {"configurable": {"user_id": user_id, "thread_id": thread_id}}
        result = graph.invoke({"messages": [HumanMessage(question)]}, config)
        print(f"[{thread_id}] Q:", question)
        print(f"[{thread_id}] A:", result["messages"][-1].content, "\n")

    chat1, chat2 = (f"thread_try_{uuid.uuid4().hex[:6]}" for _ in range(2))
    run(chat1, "My son Aarav is 5 and wears 5-6Y. Keep each item under 1,500 rupees.")
    print("store after chat 1:", load_memories(store, user_id), "\n")
    run(chat2, "Show me jackets for Aarav.")  # A new chat: no messages in its thread yet.
    print("messages saved in chat 2:", len(graph.get_state({"configurable": {"thread_id": chat2}}).values["messages"]))
