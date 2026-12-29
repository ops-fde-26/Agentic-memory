"""The backend: a FastAPI app that serves the assistant.

Run several copies on different ports to simulate a load-balanced deployment:

    python api.py 8001
    python api.py 8002

Every copy is stateless. Tokens, chat lists and carts live in Redis (Upstash),
and since Memory 3 each chat's state is saved by the graph's checkpointer
(``RedisSaver`` on a Redis 8 database). Any copy can answer any request. Each
response includes ``served_by`` so the demo can show which copy answered.

Endpoints:
    POST /login               Sign in and open the most recent chat.
    POST /threads             Start a new chat.
    GET  /threads             List the user's chats, most recent first.
    POST /chat                Send a message and get the assistant's answer.
    GET  /history/{thread_id} Everything the demo screen shows for one chat.
    GET  /health              Report that this copy is up.
    GET  /memories            What the store holds about this parent (Memory 6).
    DELETE /me                Forget this parent across every layer, then check (Memory 6).
"""

import os
import sys
import uuid

import uvicorn
from fastapi import FastAPI, Header, HTTPException
from langchain_core.messages import HumanMessage
from pydantic import BaseModel

from assistant.auth import login, resolve_token, token_key
from assistant.config import CHECKPOINT_BACKEND, CHECKPOINT_TTL_MINUTES, MEMORY_STRATEGY, redis_client
from assistant.graph import graph
from assistant.memories import forget_user, load_memories
from assistant.memory import list_threads, threads_key, touch_thread
from assistant.tools import cart_key, view_cart

app = FastAPI(title="Hopscotch Shopping Assistant")

# Identifies which copy answered. Replaced with the port and process ID when
# the copy is started from the command line (see the bottom of this file).
INSTANCE = os.getenv("INSTANCE", "copy")


# ---------------------------------------------------------------------------
# Request bodies
# ---------------------------------------------------------------------------
class LoginRequest(BaseModel):
    """Body of ``POST /login``."""

    email: str


class ChatRequest(BaseModel):
    """Body of ``POST /chat``."""

    thread_id: str
    message: str


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def user_from_header(authorization: str) -> str:
    """Turn the ``Authorization`` header into a user ID.

    Args:
        authorization: The header value, in the form ``"Bearer <token>"``.

    Returns:
        The user ID the token belongs to.

    Raises:
        HTTPException: 401 if the token is missing, unknown or expired.
    """
    token = authorization.removeprefix("Bearer ").strip()
    user_id = resolve_token(token)
    if user_id is None:
        raise HTTPException(status_code=401, detail="Please sign in again.")
    return user_id


def check_thread(user_id: str, thread_id: str) -> None:
    """Stop the request unless the chat is in this user's chat list.

    The checkpointer finds a chat by its thread ID alone; the user ID is not part
    of that lookup. So the API checks that the chat belongs to the user first.

    Raises:
        HTTPException: 404 if the chat is not in this user's chat list.
    """
    if redis_client.zscore(threads_key(user_id), thread_id) is None:
        raise HTTPException(status_code=404, detail="No such chat.")


def thread_config(user_id: str, thread_id: str) -> dict:
    """Build the run config the graph and its checkpointer use for one chat.

    ``thread_id`` tells the checkpointer which saved thread to load and update.
    ``user_id`` comes from the token and is read by the cart tools.
    """
    return {"configurable": {"thread_id": thread_id, "user_id": user_id}}


def saved_messages(user_id: str, thread_id: str) -> list:
    """All messages the checkpointer holds for this chat, oldest first (empty for a new chat)."""
    return graph.get_state(thread_config(user_id, thread_id)).values.get("messages", [])


def new_thread(user_id: str) -> str:
    """Create a new, empty chat for a user and add it to their chat list.

    Args:
        user_id: The signed-in user's ID.

    Returns:
        The new chat's ID, in the form ``thread_xxxxxxxx``.
    """
    thread_id = f"thread_{uuid.uuid4().hex[:8]}"
    touch_thread(user_id, thread_id)
    return thread_id


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.post("/login")
def login_route(body: LoginRequest):
    """Sign in and open the user's most recent chat, or a new one if they have none."""
    token = login(body.email)
    if token is None:
        raise HTTPException(status_code=404, detail="No Hopscotch account with that email.")
    user_id = resolve_token(token)
    # Every new sign-in opens this user's most recent chat, so nothing is lost between sign-ins.
    threads = list_threads(user_id)
    thread_id = threads[0] if threads else new_thread(user_id)
    return {"token": token, "thread_id": thread_id, "served_by": INSTANCE}


@app.post("/threads")
def new_thread_route(authorization: str = Header(default="")):
    """Start a new chat for the signed-in user."""
    user_id = user_from_header(authorization)
    return {"thread_id": new_thread(user_id), "served_by": INSTANCE}


@app.get("/threads")
def list_threads_route(authorization: str = Header(default="")):
    """This user's chats, most recent first, each titled by its first question."""
    user_id = user_from_header(authorization)
    chats = []
    for thread_id in list_threads(user_id):
        # The chat's title is its first question, read from the checkpointer's saved state.
        first = next((m for m in saved_messages(user_id, thread_id) if m.type == "human"), None)
        title = first.content[:40] if first else "New chat"
        chats.append({"thread_id": thread_id, "title": title})
    return {"threads": chats, "served_by": INSTANCE}


@app.post("/chat")
def chat_route(body: ChatRequest, authorization: str = Header(default="")):
    """Run one turn of the assistant and return its answer."""
    user_id = user_from_header(authorization)
    check_thread(user_id, body.thread_id)
    # The user ID comes from the token and is passed to the graph and the tools through the config.
    # Only the new question is sent: the checkpointer loads the rest of the thread.
    config = thread_config(user_id, body.thread_id)
    result = graph.invoke({"messages": [HumanMessage(body.message)]}, config)
    # Move this chat to the top of the user's chat list.
    touch_thread(user_id, body.thread_id)
    return {"answer": result["messages"][-1].content, "served_by": INSTANCE}


@app.get("/history/{thread_id}")
def history_route(thread_id: str, authorization: str = Header(default="")):
    """Everything the demo screen shows: the chat, the cart and what the checkpointer holds."""
    user_id = user_from_header(authorization)
    check_thread(user_id, thread_id)
    config = thread_config(user_id, thread_id)
    saved = saved_messages(user_id, thread_id)
    cart = view_cart.invoke({}, config={"configurable": {"user_id": user_id}})
    return {
        # The screen shows questions and answers only; tool calls stay in the saved state.
        "messages": [{"role": m.type, "content": m.content} for m in saved if m.type in ("human", "ai") and m.content],
        "cart": cart,
        # What the "Inside memory" panel shows.
        "memory": {
            "user_id": user_id,
            "thread_id": thread_id,
            "ttl_minutes": CHECKPOINT_TTL_MINUTES,
            # Memory 4: how the thread is kept small, and the running summary so far.
            "strategy": MEMORY_STRATEGY,
            "summary": graph.get_state(config).values.get("summary", ""),
            "saved": len(saved),
            "tool_messages": sum(m.type == "tool" for m in saved),
            "checkpoints": sum(1 for _ in graph.get_state_history(config)),
            "threads_key": threads_key(user_id),
            "threads": redis_client.zcard(threads_key(user_id)),
            "cart_key": cart_key(user_id),
            "checkpoint_backend": CHECKPOINT_BACKEND,
        },
        "served_by": INSTANCE,
    }


@app.get("/memories")
def memories_route(authorization: str = Header(default="")):
    """What the store holds about this parent: the long-term memory panel."""
    user_id = user_from_header(authorization)
    return {"user_id": user_id, "memories": load_memories(graph.store, user_id), "served_by": INSTANCE}


# ---------------------------------------------------------------------------
# Forget me (Memory 6). Erasure has to reach every layer that holds this parent:
#   1. the store (children and preferences)            -> forget_user
#   2. every chat's checkpoints                        -> checkpointer.delete_thread
#   3. Redis keys: chat list, cart, this sign-in token -> DELETE
# Orders stay in Postgres: invoices and tax records must be kept by law, and the
# parent is told so. Then a read-back checks each layer and reports what is left.
# ---------------------------------------------------------------------------
@app.delete("/me")
def forget_me_route(authorization: str = Header(default="")):
    """Delete this parent's memories, chats, chat list, cart and sign-in, then check that nothing is left."""
    user_id = user_from_header(authorization)
    threads = list_threads(user_id)
    deleted = {
        "memories": forget_user(graph.store, user_id),
        "threads": 0,
    }
    for thread_id in threads:
        graph.checkpointer.delete_thread(thread_id)
        deleted["threads"] += 1
    token = authorization.removeprefix("Bearer ").strip()
    deleted["redis_keys"] = redis_client.delete(threads_key(user_id), cart_key(user_id), token_key(token))

    # The read-back: look in every layer again. Each count must be 0.
    left = {
        "memories": len(load_memories(graph.store, user_id)),
        "checkpoints": sum(1 for t in threads for _ in graph.get_state_history(thread_config(user_id, t))),
        "redis_keys": redis_client.exists(threads_key(user_id), cart_key(user_id), token_key(token)),
    }
    return {
        "deleted": deleted,
        "left": left,
        "forgotten": not any(left.values()),
        "kept": "Your past orders are kept, because invoices must be kept by law.",
        "served_by": INSTANCE,
    }


@app.get("/health")
def health():
    """Report that this copy is running. Used by the demo's "Backend copies" panel."""
    return {"status": "ok", "served_by": INSTANCE}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # python api.py 8001 starts one copy; python api.py 8002 starts a second, separate copy.
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8001
    INSTANCE = f"copy :{port} (pid {os.getpid()})"
    uvicorn.run(app, host="127.0.0.1", port=port)
