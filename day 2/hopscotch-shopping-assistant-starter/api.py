"""The backend: a FastAPI app that serves the assistant.

Run several copies on different ports to simulate a load-balanced deployment:

    python api.py 8001
    python api.py 8002

Every copy is stateless. Tokens, chats, chat lists and carts all live in
Redis, so any copy can answer any request. Each response includes
``served_by`` so the demo can show which copy answered.

Endpoints:
    POST /login               Sign in and open the most recent chat.
    POST /threads             Start a new chat.
    GET  /threads             List the user's chats, most recent first.
    POST /chat                Send a message and get the assistant's answer.
    GET  /history/{thread_id} Everything the demo screen shows for one chat.
    GET  /health              Report that this copy is up.
"""

import json
import os
import sys
import uuid

import uvicorn
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from assistant.auth import login, resolve_token
from assistant.config import WINDOW, redis_client
from assistant.graph import graph
from assistant.memory import (
    history_key,
    list_threads,
    load_history,
    threads_key,
    touch_thread,
)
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
        # The history list is newest first, so index -1 is the chat's first question.
        first = redis_client.lindex(history_key(user_id, thread_id), -1)
        title = json.loads(first)["data"]["content"][:40] if first else "New chat"
        chats.append({"thread_id": thread_id, "title": title})
    return {"threads": chats, "served_by": INSTANCE}


@app.post("/chat")
def chat_route(body: ChatRequest, authorization: str = Header(default="")):
    """Run one turn of the assistant and return its answer."""
    user_id = user_from_header(authorization)
    # The user ID comes from the token and is passed to the graph and the tools through the config.
    config = {"configurable": {"user_id": user_id, "thread_id": body.thread_id}}
    result = graph.invoke({"question": body.message}, config=config)
    # Move this chat to the top of the user's chat list.
    touch_thread(user_id, body.thread_id)
    return {"answer": result["messages"][-1].content, "served_by": INSTANCE}


@app.get("/history/{thread_id}")
def history_route(thread_id: str, authorization: str = Header(default="")):
    """Everything the demo screen shows: the chat, the cart and what Redis holds."""
    user_id = user_from_header(authorization)
    # A large window so the screen shows the whole chat, not just what the model sees.
    messages = load_history(user_id, thread_id, window=200)
    key = history_key(user_id, thread_id)
    cart = view_cart.invoke({}, config={"configurable": {"user_id": user_id}})
    return {
        "messages": [{"role": m.type, "content": m.content} for m in messages],
        "cart": cart,
        # The keys and counts shown in the demo's "Inside Redis" panel.
        "redis": {
            "user_id": user_id,
            "history_key": key,
            "stored": redis_client.llen(key),
            "window": WINDOW,
            "threads_key": threads_key(user_id),
            "threads": redis_client.zcard(threads_key(user_id)),
            "cart_key": cart_key(user_id),
        },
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
