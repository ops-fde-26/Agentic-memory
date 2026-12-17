# Day 2 — Hopscotch Build Guide (Steps 1–6)

[← Back to README](../README.md) · [← Storage & Architecture](day2-storage-and-architecture.md) · [Project Code →](../day%202/hopscotch-shopping-assistant-starter/README.md)

---

## Step 1 — Identity: the token (`assistant/auth.py` · `STRING`)

### Identifiers

| Identifier | Identifies | Lifetime | Appears in |
| :--- | :--- | :--- | :--- |
| **Token** | Who is asking, in this sign-in | New on every sign-in; expires in one hour | The token key |
| **User ID** | Which parent | Permanent | Every other key |
| **Thread ID** | Which chat | One per chat | The history key |

<img src="../images/fig-step1-token-flow.png" alt="Step 1: Sign-in token stored as an expiring Redis string" width="1046" style="max-width:100%;height:auto">

- **Top row (once per sign-in):** `2` `login()` creates a random token (`secrets.token_urlsafe(24)`, 32 chars); `1` Redis stores `hopscotch:token:{token} → user_42` (`SET ... EX 3600`) for one hour, and the token returns to the browser.
- **Bottom row (every request):** `user_from_header()` extracts the Bearer token and `3` `resolve_token()` reads it from Redis (`GET`).
- **Two outcomes:** a known token yields `user_42` and the graph runs; an unknown or expired token yields `None` and returns `401`.
- **Why this design:** storing the token in shared Redis lets both `:8001` and `:8002` validate it, delegates expiry automatically via `ex=3600` (no clean-up job), and guarantees `user_id` never travels in client requests.

```python
# 1. Token key — assistant/auth.py
import secrets
from assistant.config import TOKEN_TTL_SECONDS, redis_client
from assistant.data import USERS

def token_key(token: str) -> str:
    return f"hopscotch:token:{token}"

# 2. Sign-in — unknown email returns None; token maps to user_id and nothing else
def login(email: str) -> str | None:
    user = USERS.get(email.strip().lower())
    if user is None:
        return None
    token = secrets.token_urlsafe(24)  # 32 random URL-safe chars
    redis_client.set(token_key(token), user["user_id"], ex=TOKEN_TTL_SECONDS)
    return token

# 3. Token resolution — unknown or expired token returns None (api.py answers 401)
def resolve_token(token: str) -> str | None:
    return redis_client.get(token_key(token))
```

### Verification (`python -m assistant.auth`)

```text
token: 8dn_srKSUB_TDETgFVl-ZF_V4WhkJZb4   # differs on every run
user: user_42
expires in seconds: 3600
unknown token: None
unknown email: None
```

| Symptom | Cause |
| :--- | :--- |
| `expires in seconds: -1` | `ex=TOKEN_TTL_SECONDS` is missing; the key never expires. |
| `user: None` after sign-in | `login` and `resolve_token` build the key differently. |

---

## Step 2 — Chat history (`assistant/memory.py`, part 1 · `LIST`)

<img src="../images/fig-step2-history.png" alt="Step 2: Chat history stored in a Redis LIST with LPUSH, LRANGE 0 19, and reverse()" width="1046" style="max-width:100%;height:auto">

- **Design decisions:**
  - A Redis `LIST` preserves insertion order.
  - `LPUSH` places the newest message at index `0`, so the sliding window is always `LRANGE 0 19` (constant start/end indices).
  - Messages are serialised as JSON via `message_to_dict` / `messages_from_dict` so each message retains its type (`human` vs. `ai`).
  - The slice is reversed on read (`stored.reverse()`) because the model must read oldest first.
  - Every `save_messages` call runs `EXPIRE` to reset the 7-day inactivity clock.
- **How to read the diagram:**
  - **Left:** one turn is a question and an answer. `3` `LPUSH` pushes both to the head of the list in one round trip so the answer lands at index `0`.
  - **Middle:** `1` the list is keyed by `user_id` and `thread_id`; `2` each item is stored as JSON (`{"type": "human", ...}`).
  - **Right:** `4` `LRANGE 0 19` reads only the newest 20 messages (older messages stay in Redis, unsent), and `reverse()` restores chronological order before the messages reach the model.

```python
# 1. History key — user_id comes from the token, never from the request
def history_key(user_id: str, thread_id: str) -> str:
    return f"hopscotch:chat:{user_id}:{thread_id}:messages"

# 2. Serialisation — message_to_dict on write; messages_from_dict on read
import json
from langchain_core.messages import message_to_dict, messages_from_dict
from assistant.config import CHAT_TTL_SECONDS, WINDOW, redis_client

# 3. Save a turn — one LPUSH (answer lands at index 0) + reset 7-day EXPIRE
def save_messages(user_id: str, thread_id: str, messages: list) -> None:
    key = history_key(user_id, thread_id)
    as_json = [json.dumps(message_to_dict(m)) for m in messages]
    redis_client.lpush(key, *as_json)
    redis_client.expire(key, CHAT_TTL_SECONDS)

# 4. Load the window — newest `window` messages, reversed to oldest-first
def load_history(user_id: str, thread_id: str, window: int = WINDOW) -> list:
    key = history_key(user_id, thread_id)
    stored = redis_client.lrange(key, 0, window - 1)
    stored.reverse()
    return messages_from_dict([json.loads(s) for s in stored])
```

| Symptom | Cause |
| :--- | :--- |
| `"The second one"` selects the wrong item | `load_history` does not reverse the list. |
| The window holds the oldest messages | `RPUSH` was used; position `0` is then the oldest. |

---

## Step 3 — Chat list (`assistant/memory.py`, part 2 · `SORTED SET`)

<img src="../images/fig-step3-threads.png" alt="Step 3: Chat list stored in a Redis SORTED SET with ZADD and ZREVRANGE 0 -1" width="1046" style="max-width:100%;height:auto">

- **Design decisions:**
  - A Redis **Sorted Set (`ZSET`)** stores each `thread_id` once (deduplicated automatically), using the timestamp of the last message as its score so `ZREVRANGE` always returns the most recent chat first.
  - `api.py` calls `touch_thread` after every answer; `/login` opens `list_threads(user_id)[0]` so a parent returns straight to their latest conversation.
- **How to read the diagram:**
  - `1` Each member of `hopscotch:user:{user_id}:threads` is a thread ID; its score is the timestamp of that chat's last message.
  - `2` A new message in `thread_a1b2` calls `ZADD`, raising its score to `time.time()` and moving it above `thread_c3d4`.
  - `3` `ZREVRANGE 0 -1` returns every member highest score first, so `thread_a1b2` now leads (and `/login` opens chat `[0]`).

```python
# 1. Chat list key — assistant/memory.py
def threads_key(user_id: str) -> str:
    return f"hopscotch:user:{user_id}:threads"

# 2. Record activity — ZADD inserts a chat or updates its score; reset 7-day TTL
def touch_thread(user_id: str, thread_id: str) -> None:
    redis_client.zadd(threads_key(user_id), {thread_id: time.time()})
    redis_client.expire(threads_key(user_id), CHAT_TTL_SECONDS)

# 3. List chats — zrevrange (not zrange, which would list oldest first)
def list_threads(user_id: str) -> list[str]:
    return redis_client.zrevrange(threads_key(user_id), 0, -1)
```

---

## Step 4 — The graph (`assistant/graph.py` · `LangGraph`)

<img src="../images/fig-step4-graph-flow.png" alt="Step 4: LangGraph agent wrapped with load_memory and save_memory" width="1046" style="max-width:100%;height:auto">

- **Design decisions:**
  - The LangGraph `agent` ⇄ `tools` loop is unchanged — memory simply adds one node before it (`load_memory`) and one node after it (`save_memory`).
  - `user_id` and `thread_id` are read from `config["configurable"]` (supplied by `api.py` from the verified token); the model never sees them.
  - Only the question (`state["question"]`) and the final answer (`state["messages"][-1].content`) are persisted to Redis. Intermediate tool calls and results remain inside the turn.
  - `graph = build_graph()` is compiled once per backend copy and reused across every request.
  - `SYSTEM_PROMPT` is prepended on every `agent` invocation and never stored in Redis.
- **How to read the diagram:**
  - `1` `ChatState` carries `question` (held apart from `messages`) and `messages` (history + question + this turn's work) through the run.
  - `2` `api.py` passes `user_id` and `thread_id` in `config`. Both memory nodes read them via `ids(config)`; the model never sees them.
  - `3` `load_memory` reads history from Redis (`LRANGE`) and appends the new question.
  - `4` `agent` calls tools (`ToolNode`) in a loop until it answers without a tool call; `after_agent` routes on `tool_calls`.
  - `5` `save_memory` writes only the question and final answer to Redis (`LPUSH`).
  - `6` `build_graph()` wires the edges and compiles `graph` once at import time.

```python
# 1. State — question held apart from messages so save_memory knows what was asked
class ChatState(MessagesState):
    question: str

# 2. IDs from config — shared helper for both memory nodes
def ids(config: RunnableConfig) -> tuple[str, str]:
    return config["configurable"]["user_id"], config["configurable"]["thread_id"]

# 3. Load memory — history first, then this turn's question
def load_memory(state: ChatState, config: RunnableConfig):
    user_id, thread_id = ids(config)
    history = load_history(user_id, thread_id)
    return {"messages": history + [HumanMessage(state["question"])]}

# 4. Agent and route — tool_calls -> tools; final answer -> save_memory
llm_with_tools = llm.bind_tools(TOOLS)

def agent(state: ChatState):
    response = llm_with_tools.invoke([SystemMessage(SYSTEM_PROMPT)] + state["messages"])
    return {"messages": [response]}

def after_agent(state: ChatState) -> Literal["tools", "save_memory"]:
    return "tools" if state["messages"][-1].tool_calls else "save_memory"

# 5. Save memory — two messages saved per turn (tool calls stay in this turn)
def save_memory(state: ChatState, config: RunnableConfig):
    user_id, thread_id = ids(config)
    answer = state["messages"][-1].content
    save_messages(user_id, thread_id, [HumanMessage(state["question"]), AIMessage(answer)])
    return {}

# 6. Wiring — compiled once at import so api.py reuses a ready graph
def build_graph():
    graph = StateGraph(ChatState)
    graph.add_node("load_memory", load_memory)
    graph.add_node("agent", agent)
    graph.add_node("tools", ToolNode(TOOLS))
    graph.add_node("save_memory", save_memory)
    graph.add_edge(START, "load_memory")
    graph.add_edge("load_memory", "agent")
    graph.add_conditional_edges("agent", after_agent)
    graph.add_edge("tools", "agent")
    graph.add_edge("save_memory", END)
    return graph.compile()

graph = build_graph()
```

### Verification (`python -m assistant.graph`)

- **Answer 1:** confirms size `5-6Y` and the ₹1,500 budget.
- **Answer 2:** lists `JK-101`, `JK-102`, and `JK-103` numbered (excluding the ₹2,199 parka).
- **Answer 3:** adds `JK-102` in `5-6Y` to the cart (wording varies between runs; the items do not).

| Symptom | Cause |
| :--- | :--- |
| The size is forgotten within a chat | `load_memory` places the question before the history. |
| `KeyError: 'configurable'` | The graph was invoked without `config`. |

---

## Step 5 — Running the demo

Start each command in its own terminal (from `day 2/hopscotch-shopping-assistant-starter/`), then sign in with `asha@example.com` (prompts are also available under **Try asking**):

```bash
python api.py 8001
python api.py 8002
streamlit run app.py
```

| # | Action | Expected result | Demonstrates |
| :--- | :--- | :--- | :--- |
| 1 | `"My son wears 5-6Y. Under 1,500."` | The first turn is saved. | History |
| 2 | `"Show me jackets."` | Only `5-6Y` items under ₹1,500 appear. | Window |
| 3 | `"Add the second one."` | That jacket is added to the cart. | Message order |
| 4 | Sign out, then sign in. | A new token; the same chats and cart. | Token and user ID |
| 5 | `"Any sweaters?"` | The size and budget still apply. | History across copies |
| 6 | New chat, then `"Show me jackets."` | The new chat has no size. | Thread ID |
| 7 | Open the first chat. | Its history returns. | Chat list |
| 8 | Stop `:8001`, then ask for the cart. | `:8002` returns the full cart. | Stateless copies |

---

## Step 6 — Concurrency test (`surge.py`)

Each simulated parent states a size and adds an item on one backend copy, then asks for their size on the other copy:

```bash
python surge.py 10
```

```text
Answers that recalled the right size on the other copy: 10 of 10
Carts holding only their owner's size: 10 of 10
```

---

## Scope of this version

| Limitation | Effect | Addressed in |
| :--- | :--- | :--- |
| The history list is never trimmed. | It grows until the chat is idle for 7 days. | Short and long term |
| The window counts messages, not tokens. | Long messages can still fill the context. | Short and long term |
| Messages beyond the window are dropped. | Older facts never reach the model. | Summarising |
| The size is retained per chat only. | A new chat must be told again. | Short and long term |
| Memory nodes are written by hand. | Keys and nodes are managed manually. | Persistence |
| Tool calls are not saved. | `"The second one"` depends on the numbered list in the answer. | Persistence |
| `LPUSH` and `EXPIRE` are separate calls. | Concurrent requests in one chat can interleave. | Not covered: use a pipeline |

---

[← Back to README](../README.md) · [Next: Day 3 — Checkpoints →](day3-checkpoints.md)
