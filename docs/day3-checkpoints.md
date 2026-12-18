# Day 3 — From Hand-Written Memory to Checkpoints

[← Back to README](../README.md) · [← Day 2 Build Guide](day2-hopscotch-build-guide.md) · [Project Code →](../day%203/hopscotch-memory-3-starter/README.md) · [Project Status](STATUS.md)

---

## Concept: The story so far

A parent tells the assistant her son's size once and expects it to be remembered for the rest of the chat.

<img src="../images/fig-day3-evolution.png" alt="Evolution from Memory 1 to Memory 2 to Memory 3" width="1046" style="max-width:100%;height:auto">

- **Memory 1:** Kept inside one running app, memory was lost on every restart and invisible to a second copy — so we moved it into a shared Redis store using a **token**, **user ID**, **thread ID**, and a **Redis list**.
- **Memory 2:** We built the Hopscotch winter sale assistant on that shared store with a LangGraph agent (`load_memory` and `save_memory` nodes) and four keys in Upstash. Any copy can answer any parent, and the chat carries on.
  - **The catch:** We wrote and maintained that memory plumbing ourselves, and it kept only the questions and the final answers.
- **Memory 3 (today):** **LangGraph takes over the remembering.** A checkpointer (`RedisSaver`) automatically saves the whole graph state after every step.

---

## Memory 2: the flow (baseline)

<img src="../images/fig-day3-memory2-flow.png" alt="Memory 2 request flow with hand-written load_memory and save_memory nodes" width="1046" style="max-width:100%;height:auto">

**How to read this diagram**

1. The Streamlit app sends the `token`, `thread_id`, and `question` to any running copy (`:8001` or `:8002`).
2. The copy resolves the `token` to a `user_id` via Upstash (`REDIS_URL`).
3. `load_memory` reads the last 20 messages of this chat from its Redis list (`LRANGE`).
4. The `agent` calls `tools` (`search`, `cart`) until it can produce a final answer.
5. `save_memory` pushes only the question and the final answer back onto the list (`LPUSH`), and the answer goes back to the app.

---

## Memory 3: the flow (LangGraph checkpointer)

<img src="../images/fig-day3-memory3-flow.png" alt="Memory 3 request flow with LangGraph RedisSaver checkpointer in Redis Cloud" width="1046" style="max-width:100%;height:auto">

**How to read this diagram**

1. The Streamlit app sends the **exact same request**: `token`, `thread_id`, and `question`.
2. The copy turns the `token` into the `user_id` via Upstash (`REDIS_URL`).
3. The API performs a **chat list check** against the user's Upstash sorted set to confirm this `thread_id` belongs to this user (refusing foreign thread IDs early).
4. The graph runs with a **checkpointer (`RedisSaver`)** — custom `load_memory` and `save_memory` nodes are gone. LangGraph automatically loads the thread's latest checkpoint, runs the `agent ⇄ tools` loop (`MessagesState`), and saves a new checkpoint after every step.
5. Checkpoints (JSON documents + search index, filed by `thread_id`) are stored in **Redis Cloud (Redis 8)** via `CHECKPOINT_REDIS_URL`. The `token`, `chat list`, and `cart` remain in **Upstash** (`REDIS_URL`).

---

## What changes: Memory 2 vs. Memory 3

| Dimension | Memory 2 | Memory 3 | Advantage |
| :--- | :--- | :--- | :--- |
| **Saving and loading** | Hand-written `load_memory` and `save_memory` nodes | Automatic: loaded from the latest checkpoint, saved after every step | No memory code to write or maintain |
| **What is saved** | Question and final answer only | The whole graph state, tool calls included | Follow-ups can use earlier tool results |
| **What the model sees** | The last 20 messages | The whole thread | Early details stay available |
| **Inspecting a chat** | Questions and answers only | Every step, via `get_state_history` | A wrong answer traces back to its exact step |
| **Going back** | Not possible | Replay or fork from any checkpoint | A chat can be re-run or corrected |
| **Who owns the chat** | The Redis key held the `user_id` | Checked against the user's chat list before invoking the graph | A foreign `thread_id` is refused early |
| **Expiry** | `EXPIRE`, 7 days per key | TTL in minutes, configured in the checkpointer | Every key of a thread expires together |

---

## Checkpoints: what they are & how they work

A **checkpoint** is a snapshot of the graph's whole state, saved after every step of the graph.

- All checkpoints of one chat are filed under its `thread_id` (LangGraph's `thread_id` is the same thread ID from Memory 1 — one ID per chat).
- At the start of the next call on that thread, the graph automatically loads the latest checkpoint and continues from it.
- The object that saves and loads checkpoints is the **checkpointer** (`RedisSaver`). It is passed to the graph **once**, when the graph is compiled.

<img src="../images/fig-day3-checkpoints-concept.png" alt="Checkpoints: how one tool-using turn writes four checkpoints filed under thread_id" width="1046" style="max-width:100%;height:auto">

**How to read this diagram**

1. After every step (`input`, `agent`, `tools`, `agent`), the graph's whole state is saved as a checkpoint.
2. All checkpoints of one chat are filed together under its `thread_id` (e.g., `thread_8f3a2c1d`).
3. The next call on that `thread_id` starts automatically from the **latest** checkpoint.
4. Each checkpoint holds **every message so far** — tool calls and tool results included.

> **Why two Redis stores (Upstash + Redis Cloud)?**
> `RedisSaver` relies on **RedisJSON + RediSearch** (`JSON documents + search index`), which come built-in with **Redis 8** on Redis Cloud. Upstash does not provide those modules, so `token`, `chat list`, and `cart` remain in Upstash (`REDIS_URL`), while LangGraph checkpoints live in Redis Cloud (`CHECKPOINT_REDIS_URL`).

---

## Redis Cloud for Hopscotch (`memory3/check_redis.py` — given)

Hopscotch's checkpoints are saved by **`RedisSaver`**, LangGraph's checkpointer for Redis. It stores each checkpoint as a **JSON document** (`RedisJSON`: `JSON.*`) and finds a thread's checkpoints through a **search index** (`RediSearch`: `FT.*`).

- Both modules come built-in with **Redis 8**.
- `setup()` creates the search index and is idempotent (safe to call on every app start).

### Why a second database?

| Question | Answer |
| :--- | :--- |
| **Why can the checkpointer not use Upstash?** | `RedisSaver` finds checkpoints with search commands (`FT.*`). Upstash does not support them, so `setup()` fails there. |
| **Why Redis Cloud?** | Its free plan runs **Redis 8**, which includes JSON and Search — hosted like Upstash (no install, no card, 30 MB). |
| **Why not move everything to Redis Cloud?** | The token, the chat list, and the cart already work on Upstash as Memory 2 left them. Only the conversation checkpoints move. |

<img src="../images/fig-day3-two-redis.png" alt="Two databases: Upstash for token, chat list, cart; Redis Cloud (Redis 8) for RedisSaver checkpoints" width="1046" style="max-width:100%;height:auto">

**How to read this diagram**

1. `make_checkpointer()` creates `RedisSaver` with the Redis Cloud URL.
2. `setup()` creates the search index once (safe to call on startup).
3. Two URLs live side by side: `REDIS_URL` (**Upstash**) for `token`, `chat list`, and `cart`; `CHECKPOINT_REDIS_URL` (**Redis Cloud**) for checkpoints (`JSON.*` + `FT.*`).

**Verification (`python -m memory3.check_redis`):**

```text
ping: True
version: 8.8.0
JSON: OK
Search: OK

Ready for the checkpointer.
```

---

## Compile with a checkpointer (`checkpointer.py` · `graph.py` · `api.py`)

- **`assistant/checkpointer.py`:** `make_checkpointer()` creates a `RedisSaver` pointed at `CHECKPOINT_REDIS_URL` with TTL in minutes (`refresh_on_read=True`), calls `saver.setup()` to initialize the RediSearch indexes, and returns it.
- **`assistant/graph.py`:** keeps only **two nodes** (`agent` and `tools`). Custom `load_memory` and `save_memory` nodes are deleted, and the state simplifies to plain `MessagesState`.
- **One line adds persistence:** `graph.compile(checkpointer=make_checkpointer())` — the nodes and edges stay unchanged.
- **Minimal request payload:** each `graph.invoke(...)` passes only `[HumanMessage(question)]`; `config["configurable"]["thread_id"]` tells `RedisSaver` which thread to load and update.
- **Ownership check before invoking:** because the checkpointer looks up chats by `thread_id` alone, `api.py` checks the user's Upstash chat list first and returns `404` if the `thread_id` does not belong to that user.

<img src="../images/fig-day3-compile-checkpointer.png" alt="Compile with a checkpointer: one POST /chat request through API and LangGraph RedisSaver" width="1046" style="max-width:100%;height:auto">

**How to read this diagram**

1. `agent` works on `MessagesState` — the whole thread, loaded automatically by the checkpointer.
2. The graph is compiled once with `checkpointer=make_checkpointer()`.
3. The checkpointer (`RedisSaver`) loads the thread's latest checkpoint before the first step and saves a new checkpoint after every step.
4. `api.py` checks the user's chat list in Upstash first; a foreign `thread_id` returns `404` early.
5. The run `config` carries both `thread_id` and `user_id` (where `user_id` still comes strictly from the token).

### Code walkthrough

**1. The checkpointer** (`assistant/checkpointer.py`, new file) — one function that creates the `RedisSaver` and its search index.

```python
from langgraph.checkpoint.redis import RedisSaver
from assistant.config import CHECKPOINT_REDIS_URL

def make_checkpointer():
    saver = RedisSaver(redis_url=CHECKPOINT_REDIS_URL)
    # Creates the search indexes the saver needs. Safe to call on every start.
    saver.setup()
    return saver
```

The starter's version also passes `ttl={"default_ttl": CHECKPOINT_TTL_MINUTES, "refresh_on_read": True}`; that is the expiry topic (Topic 7).

**2. The graph without memory nodes** (`assistant/graph.py`) — no memory functions are imported, the state is plain `MessagesState`, and the system prompt is never saved in a checkpoint. Also removed: `history_key`, `save_messages`, `load_history` (from `memory.py`) and `WINDOW` (from `config.py`).

```python
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from assistant.checkpointer import make_checkpointer

llm_with_tools = llm.bind_tools(TOOLS)

def agent(state: MessagesState):
    # The system prompt is added on every call and is never saved in the checkpoint.
    response = llm_with_tools.invoke([SystemMessage(SYSTEM_PROMPT)] + state["messages"])
    return {"messages": [response]}

def after_agent(state: MessagesState) -> Literal["tools", "__end__"]:
    if state["messages"][-1].tool_calls:
        return "tools"
    return END
```

**3. Compile with the checkpointer** — the graph is built once, when the copy starts.

```python
def build_graph():
    graph = StateGraph(MessagesState)
    graph.add_node("agent", agent)
    graph.add_node("tools", ToolNode(TOOLS))
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", after_agent)
    graph.add_edge("tools", "agent")
    # The one line that adds persistence.
    return graph.compile(checkpointer=make_checkpointer())

graph = build_graph()
```

**4. The three turns** (self-test at the end of `graph.py`) — a fresh thread, three questions, and only the new question each time.

```python
config = {"configurable": {"user_id": "user_test", "thread_id": f"thread_try_{uuid.uuid4().hex[:6]}"}}
for question in questions:
    # Only the new question goes in. The checkpointer brings back the rest.
    result = graph.invoke({"messages": [HumanMessage(question)]}, config)

saved = graph.get_state(config).values["messages"]
print("checkpoints in this thread:", len(list(graph.get_state_history(config))))
```

**5. Check that the chat belongs to the user** (`api.py`, given) — `zscore` returns `None` when the thread is not in the user's chat list.

```python
def check_thread(user_id: str, thread_id: str) -> None:
    if redis_client.zscore(threads_key(user_id), thread_id) is None:
        raise HTTPException(status_code=404, detail="No such chat.")
```

**6. `thread_id` in the config, and only the new question** (`api.py`, given) — `/chat` checks the chat, builds the config, and sends one `HumanMessage`.

```python
def thread_config(user_id: str, thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id, "user_id": user_id}}

@app.post("/chat")
def chat_route(body: ChatRequest, authorization: str = Header(default="")):
    user_id = user_from_header(authorization)
    check_thread(user_id, body.thread_id)
    config = thread_config(user_id, body.thread_id)
    result = graph.invoke({"messages": [HumanMessage(body.message)]}, config)
    touch_thread(user_id, body.thread_id)  # move this chat to the top of the chat list
    return {"answer": result["messages"][-1].content, "served_by": INSTANCE}
```

### Run it: `python -m assistant.graph`

Expected output from the build guide:

```text
Q: My son is 5 and wears 5-6Y. Keep each item under 1,500 rupees.
A: Noted: size 5-6Y, under 1,500 per item.

Q: Show me jackets.
A: Here are jackets in 5-6Y under 1,500:
1. Quilted puffer jacket, mustard (JK-101) INR 1499
2. Fleece-lined hooded jacket, navy (JK-102) INR 1299
3. Sherpa zip jacket, pink (JK-103) INR 1199

Q: Add the second one.
A: Added the Fleece-lined hooded jacket, navy in 5-6Y to your cart.

saved messages: 10 | by type: {'human': 3, 'ai': 5, 'tool': 2}
checkpoints in this thread: 13
```

One thread, three turns. The third question resolves "the second one" from the saved state.

Our local run (`PYTHONUTF8=1 python -m assistant.graph` against Redis Cloud 8.8.0):

```text
saved messages: 15 | by type: {'human': 3, 'ai': 5, 'tool': 7}
checkpoints in this thread: 13
```

The answers matched (it added `JK-102` in `5-6Y`), but the model searched the catalogue on the first turn too, so it made more tool calls than the guide's run (7 tool messages instead of 2). The checkpoint count is the same.

---

## Reading a thread (`memory3/inspect_thread.py` · `api.py` · `app.py`)

- **`get_state(config)`** returns the latest checkpoint: the state the next `graph.invoke` starts from.
- **`get_state_history(config)`** returns every checkpoint of the thread, newest first.
- Each checkpoint records its **step number**, **how it was written** (its `source`) and its **parent** checkpoint.
- Tool calls and tool results are part of the saved state, so you can find the exact step where a wrong value entered.

<img src="../images/fig-day3-reading-thread.png" alt="Reading a thread: six checkpoints from seed_planted_bug, get_state reads the newest, get_state_history walks back" width="1046" style="max-width:100%;height:auto">

**How to read this diagram**

1. `get_state` reads the latest checkpoint.
2. `get_state_history` walks every checkpoint, newest first.
3. Each checkpoint records its parent, the one before it.
4. The wrong note: the parent said 5-6Y, and the assistant noted 6-7Y at step 1.

### Code walkthrough

**1. Look inside a thread** (`memory3/inspect_thread.py`, new file) — prints the latest state, then the history: checkpoint, parent, step, source and last message.

```python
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
    for snap in graph.get_state_history(config):
        msgs = graph.get_state(snap.config).values.get("messages", [])
        parent = snap.parent_config["configurable"]["checkpoint_id"][-6:] if snap.parent_config else "-"
        meta = snap.metadata or {}
        print(f"  {snap.config['configurable']['checkpoint_id'][-6:]}  <- {parent:<6}  step {meta.get('step')!s:>2}  {meta.get('source', '?'):<6}  {describe(msgs[-1]) if msgs else '(empty)'}")
```

> **Starter vs guide:** the guide reads `snap.values` directly. The starter calls `graph.get_state(snap.config)` for each checkpoint instead, because `RedisSaver`'s history returns messages as raw dicts, and `describe()` needs real message objects.

**2. Read the saved messages** (`api.py`, given) — `saved_messages` reads the thread through `get_state`. The memory imports hold only the chat list.

```python
from assistant.graph import graph
from assistant.memory import list_threads, threads_key, touch_thread

def saved_messages(user_id: str, thread_id: str) -> list:
    """All messages the checkpointer holds for this chat, oldest first (empty for a new chat)."""
    return graph.get_state(thread_config(user_id, thread_id)).values.get("messages", [])
```

**3. Chat titles from the saved state** (`api.py`, given) — each chat's title is its first question, read from the checkpointer.

```python
@app.get("/threads")
def list_threads_route(authorization: str = Header(default="")):
    user_id = user_from_header(authorization)
    chats = []
    for thread_id in list_threads(user_id):
        first = next((m for m in saved_messages(user_id, thread_id) if m.type == "human"), None)
        title = first.content[:40] if first else "New chat"
        chats.append({"thread_id": thread_id, "title": title})
    return {"threads": chats, "served_by": INSTANCE}
```

**4. The demo screen** (`api.py`, given) — the screen shows questions and answers only. The "Inside memory" panel in `app.py` counts saved messages, tool messages and checkpoints.

```python
@app.get("/history/{thread_id}")
def history_route(thread_id: str, authorization: str = Header(default="")):
    user_id = user_from_header(authorization)
    check_thread(user_id, thread_id)
    config = thread_config(user_id, thread_id)
    saved = saved_messages(user_id, thread_id)
    cart = view_cart.invoke({}, config={"configurable": {"user_id": user_id}})
    return {
        # Tool calls stay in the saved state; the screen shows questions and answers.
        "messages": [{"role": m.type, "content": m.content} for m in saved if m.type in ("human", "ai") and m.content],
        "cart": cart,
        "memory": {
            "user_id": user_id, "thread_id": thread_id, "ttl_minutes": CHECKPOINT_TTL_MINUTES,
            "saved": len(saved),
            "tool_messages": sum(m.type == "tool" for m in saved),
            "checkpoints": sum(1 for _ in graph.get_state_history(config)),
            "threads_key": threads_key(user_id), "threads": redis_client.zcard(threads_key(user_id)),
            "cart_key": cart_key(user_id),
        },
        "served_by": INSTANCE,
    }
```

### Run it

```text
$ python -m memory3.seed_planted_bug
Saved thread: thread_bug_1bdd26
Inspect it with: python -m memory3.inspect_thread thread_bug_1bdd26 user_42

$ python -m memory3.inspect_thread thread_bug_1bdd26 user_42
LATEST STATE of thread_bug_1bdd26: 6 messages, next node: none (finished)
   0. human: My son wears 5-6Y. Keep each item under 1,500.
   1. ai: Noted: size 6-7Y, under 1,500 per item.
   2. human: Show me jackets.
   3. ai asks for tools: search_products({'category': 'jacket', 'size': '6-7Y', 'max_price': 1500})
   4. tool: [{"sku": "JK-101", "name": "Quilted puffer jacket, mustard",
   5. ai: Here are jackets in 6-7Y: 1. Quilted puffer jacket, mustard

HISTORY, newest first (checkpoint, parent, step, source, last message):
  ff1e18  <- ed69a8  step  5  update  ai: Here are jackets in 6-7Y: 1. Quilted puffer jacket, mustard
  ed69a8  <- ac371c  step  4  update  tool: [{"sku": "JK-101", "name": "Quilted puffer jacket, mustard",
  ac371c  <- ee637f  step  3  update  ai asks for tools: search_products({'category': 'jacket', 'size': '6-7Y', 'max_price': 1500})
  ee637f  <- 6a5532  step  2  update  human: Show me jackets.
  6a5532  <- 6ec0c6  step  1  update  ai: Noted: size 6-7Y, under 1,500 per item.
  6ec0c6  <- -       step  0  update  human: My son wears 5-6Y. Keep each item under 1,500.
```

All six checkpoints have the source `update`, because the script wrote them with `update_state`. Step 1 is where 6-7Y entered, and every later search used it.

**A real run looks different.** Inspecting the `python -m assistant.graph` thread (`thread_try_ce4c6d`) shows 13 checkpoints with two sources:

| Source | Count | Written when |
| :--- | :---: | :--- |
| `input` | 3 | a new question arrives (one per turn; the very first is step `-1`, empty) |
| `loop` | 10 | after each node runs (`agent` or `tools`) |

Its first `ai` message asked for 6 `search_products` calls at once, so one `tools` step saved 6 tool messages. That is why message count and checkpoint count don't move together.

**Through the API** (`python api.py 8001`, `python api.py 8002`, then sign in as `asha@example.com`):

```text
login (:8001)    -> thread_id: thread_bug_1bdd26        # the seeded chat opens
/threads (:8002) -> "My son wears 5-6Y. Keep each item under "   # title = first question
/history (:8001) -> 4 messages on screen (human/ai with content only)
memory           -> saved 6 | tool_messages 1 | checkpoints 6 | threads 2 | ttl_minutes 10080
/history of another user's thread -> 404
```

The screen shows 4 messages while the checkpointer holds 6: the AI tool-call message (empty content) and the tool result are hidden. Both copies read the same checkpoints, so requests can alternate between `:8001` and `:8002`.

| Inside memory panel | What it shows |
| :--- | :--- |
| Saved | Messages the checkpointer holds for this chat, tool messages included. |
| Checkpoints | Snapshots saved for this chat, one per graph step. |
| Chats | How many chats this user has. |
| Thread line | The thread ID, the tool messages saved and the expiry in minutes. |

---

## Replay and fork (`memory3/replay_fork.py`)

- **Replay:** invoking the graph with **no input** and a past checkpoint's config runs the steps after that checkpoint again.
- **Fork:** `update_state` on a past checkpoint writes a new checkpoint whose parent is that past one. The old branch stays in the history.
- The newest checkpoint is the thread's latest, so the next call continues from the fork.
- In the history, a replay starts with a checkpoint whose source is **`fork`**; a fork made with `update_state` starts with source **`update`**.

<img src="../images/fig-day3-replay-fork.png" alt="Replay and fork: three branches (original, replay, fork) from the checkpoint before the wrong note" width="1046" style="max-width:100%;height:auto">

**How to read this diagram**

1. The checkpoint before the wrong note holds only the first question.
2. Replay: `graph.invoke(None, its config)`. The agent step runs again.
3. Fork: `update_state` on it, with the correct note.
4. The conversation continues from the fork, which is now the latest.

### Code walkthrough

**1. Find the checkpoint before the wrong note** — the oldest checkpoint that holds only the first question. History is newest first, so the last match wins.

```python
target = None
for snap in graph.get_state_history(config):
    # RedisSaver's history returns raw dicts; get_state on the same checkpoint loads real messages.
    full = graph.get_state(snap.config)
    msgs = full.values.get("messages", [])
    if len(msgs) == 1 and msgs[-1].type == "human":
        target = full
print("Checkpoint before the wrong note:", target.config["configurable"]["checkpoint_id"][-6:])
print("  next node:", target.next)
```

As in `inspect_thread.py`, the starter uses `graph.get_state(snap.config)` where the guide reads `snap.values`.

**2. Replay** — no new input, and the earlier checkpoint's config.

```python
replayed = graph.invoke(None, target.config)
```

**3. Fork** — write the correct note on top of the earlier checkpoint, as if the agent had written it.

```python
fork_config = graph.update_state(
    target.config,
    {"messages": [AIMessage("Noted: size 5-6Y, under 1,500 per item.")]},
    as_node="agent",
)
```

**4. Continue from the fork** — the model now sees 5-6Y.

```python
result = graph.invoke({"messages": [HumanMessage("Show me jackets.")]}, fork_config)
```

### Run it: `python -m memory3.replay_fork thread_bug_1bdd26 user_42`

```text
Checkpoint before the wrong note: 6ec0c6
  its last message: My son wears 5-6Y. Keep each item under 1,500.
  next node: ('agent',)

REPLAY
A: Here are some winter sale products for your son (size 5-6Y) under ₹1,500:
1. Quilted puffer jacket, mustard - JK-101 - ₹1,499
... (6 items across jackets, sweaters, thermals)

FORK: new checkpoint 7b07df
Q: Show me jackets.
A: Here are some jackets available in size 5-6Y under 1,500:
1. Quilted puffer jacket, mustard (JK-101) 1,499 INR
2. Fleece-lined hooded jacket, navy (JK-102) 1,299 INR
3. Sherpa zip jacket, pink (JK-103) 1,199 INR
```

The guide's replay produced just the note ("Noted: size 5-6Y"). Ours called `search_products` and listed products straight away. Either way the model ran again from the first question and got 5-6Y right; the replay is a fresh model call, not a copy of the old answer.

Then `python -m memory3.inspect_thread thread_bug_1bdd26 user_42`:

```text
LATEST STATE of thread_bug_1bdd26: 6 messages, next node: none (finished)
   0. human: My son wears 5-6Y. Keep each item under 1,500.
   1. ai: Noted: size 5-6Y, under 1,500 per item.
   2. human: Show me jackets.
   3. ai asks for tools: search_products({'category': 'jacket', 'size': '5-6Y', 'max_price': 1500})
   4. tool: [{"sku": "JK-101", "name": "Quilted puffer jacket, mustard",
   5. ai: Here are some jackets available in size 5-6Y under 1,500: 1.

HISTORY, newest first (checkpoint, parent, step, source, last message):
  1ea2b3  <- 1e0438  step  6  loop    ai: Here are some jackets available in size 5-6Y under 1,500: 1.
  1e0438  <- 8f2b3c  step  5  loop    tool: [{"sku": "JK-101", ...
  8f2b3c  <- d70ae2  step  4  loop    ai asks for tools: search_products({... 'size': '5-6Y' ...})
  d70ae2  <- c18a50  step  3  loop    human: Show me jackets.
  c18a50  <- 7b07df  step  2  input   ai: Noted: size 5-6Y, under 1,500 per item.
  7b07df  <- 6ec0c6  step  1  update  ai: Noted: size 5-6Y, under 1,500 per item.      # FORK
  7e2161  <- aa574f  step  4  loop    ai: Here are some winter sale products for your son (size 5-6Y)
  aa574f  <- 2a93cf  step  3  loop    tool: [{"sku": "JK-101", ...
  2a93cf  <- cec117  step  2  loop    ai asks for tools: search_products({'size': '5-6Y', 'max_price': 1500})
  cec117  <- 6ec0c6  step  1  fork    human: My son wears 5-6Y. Keep each item under 1,500.  # REPLAY
  ff1e18  <- ed69a8  step  5  update  ai: Here are jackets in 6-7Y: ...
  ed69a8  <- ac371c  step  4  update  tool: [{"sku": "JK-101", ...
  ac371c  <- ee637f  step  3  update  ai asks for tools: search_products({... 'size': '6-7Y' ...})
  ee637f  <- 6a5532  step  2  update  human: Show me jackets.
  6a5532  <- 6ec0c6  step  1  update  ai: Noted: size 6-7Y, under 1,500 per item.      # ORIGINAL
  6ec0c6  <- -       step  0  update  human: My son wears 5-6Y. Keep each item under 1,500.
```

Three checkpoints share the parent `6ec0c6` (step 0): the original (`6a5532`, step 1, 6-7Y, source `update`), the replay (`cec117`, source `fork`) and the fork (`7b07df`, source `update`). The latest state comes from the fork. Nothing was deleted; the wrong branch is still there for anyone auditing it.

---

## Expiry (`assistant/checkpointer.py`)

- `RedisSaver` sets an expiry on every key it writes: `ttl={"default_ttl": minutes, "refresh_on_read": True}`.
- The unit is **minutes**. 10,080 minutes is 7 days, the same rule as Memory 2's chats. 1,440 minutes (1 day) keeps a class database small.
- `refresh_on_read` restarts the clock whenever the thread is read, so only idle threads expire.

<img src="../images/fig-day3-ttl-clock.png" alt="Expiry: one thread's clock in Redis Cloud, restarted on read, deleted after 7 idle days" width="1046" style="max-width:100%;height:auto">

**How to read this diagram**

1. `default_ttl` starts a clock on every key of the thread.
2. Reading the thread restarts the clock.
3. After 7 idle days, every key of the thread expires.

### Code: the `ttl` argument

The setting is imported from `config.py` and passed to `RedisSaver`. Restart the copies after changing it.

```python
from assistant.config import CHECKPOINT_REDIS_URL, CHECKPOINT_TTL_MINUTES

def make_checkpointer():
    saver = RedisSaver(
        redis_url=CHECKPOINT_REDIS_URL,
        # Expire idle threads by themselves, like Memory 2's 7-day rule.
        # The unit is MINUTES. refresh_on_read restarts the clock whenever a thread is used.
        ttl={"default_ttl": CHECKPOINT_TTL_MINUTES, "refresh_on_read": True},
    )
    saver.setup()
    return saver
```

### Run it: `python -m memory3.ttl_check thread_bug_1bdd26`

With `CHECKPOINT_TTL_MINUTES=10080` in `.env`:

```text
  604799 s  checkpoint:thread_bug_1bdd26:__empty__:1f1f9e1e-be11-6513-8000-5f99d06ec0c6
  604798 s  checkpoint:thread_bug_1bdd26:__empty__:1f1f9e1e-c107-691e-8001-8643a86a5532
  ...
  604795 s  checkpoint:thread_bug_1bdd26:__empty__:1f1fa132-243d-65ff-8005-85ec8e1e0438
... and 34 more keys
```

Every key shows about 604,800 seconds (10,080 minutes). **`refresh_on_read` in action:** the first six keys (`1f1f9e1e-…`) were written by `seed_planted_bug` about six hours before this check, yet they still show ~604,799 s, because `replay_fork` and `inspect_thread` had just read the thread and restarted every clock. Without `refresh_on_read` they would show about 583,000 s.

---

## Choosing a backend

- The checkpointer is an **interface**. The database behind it is a per-client decision, and the graph code stays the same.
- Switching backend is a change inside `make_checkpointer()`.

<img src="../images/fig-day3-backends.png" alt="One checkpointer interface (save, load, list) with four backends: InMemorySaver, SqliteSaver, RedisSaver, PostgresSaver" width="1046" style="max-width:100%;height:auto">

| Backend | Use when | Avoid when |
| :--- | :--- | :--- |
| `InMemorySaver` | Notebooks and tests: a dictionary in the process's RAM, like Memory 1's | More than one process, or anything users depend on |
| `SqliteSaver` | Development on one machine; checkpoints in a local file | Many app copies |
| `RedisSaver` | Many app copies, fast reads every turn, chats that expire by themselves; needs Redis 8 | Conversations kept for months, audited or queried |
| `PostgresSaver` | Conversations kept long-term, audited or queried | Chats that should expire by themselves |

**Questions to ask a client**

- How long must a conversation be kept?
- Will anyone need to audit or replay it later?
- How much traffic, and how many app copies?
- What does the team already run?

> **In this app:** Hopscotch's chats are read on every turn, served by several copies and kept for 7 days without use. `RedisSaver` fits that job.

**Exercise: pick a backend and defend it in one sentence**

| Scenario | Backend | Why |
| :--- | :--- | :--- |
| A sale-day shopping bot whose chats expire after a week | `RedisSaver` | Many copies, fast per-turn reads, and TTL does the cleanup. |
| An insurance claims agent whose conversations are evidence for years | `PostgresSaver` | Durable, queryable rows that never vanish on a timer. |
| A prototype shown to a client on a laptop | `InMemorySaver` or `SqliteSaver` | One process, no infrastructure to set up. |

---

## Wrap-up: what changed and what stayed

Only the conversation history moved.

| Part | Memory 2 | Memory 3 |
| :--- | :--- | :--- |
| Sign-in tokens | Redis string, 1-hour expiry (Upstash) | Unchanged |
| Chat list | Redis sorted set (Upstash) | Unchanged |
| Cart | Redis hash, 7-day expiry (Upstash) | Unchanged |
| Tools | User ID read from config, never from the model | Unchanged |
| Conversation | Redis list, `LPUSH` and `LRANGE` | `RedisSaver` on Redis Cloud (`CHECKPOINT_REDIS_URL`) |
| `graph.py` | `load_memory` and `save_memory` around the loop | Both nodes removed; compiled with a checkpointer |
| `/chat` | The key held the user ID | Chat list check, then `thread_id` in the config |
| `/history` | Read the Redis list | `graph.get_state(config)` |
| `/threads` titles | First question read with `LINDEX key -1` | First human message in the saved state |

**Commands in order**

| Topic | Command |
| :--- | :--- |
| Redis Cloud | `python -m memory3.check_redis` |
| Compile with a checkpointer | `python -m assistant.graph` |
| Reading a thread | `python -m memory3.seed_planted_bug`, `python -m memory3.inspect_thread <thread_id> user_42`, `python api.py 8001`, `python api.py 8002`, `streamlit run app.py` |
| Replay and fork | `python -m memory3.replay_fork <thread_id> user_42` |
| Expiry | `python -m memory3.ttl_check <thread_id>` |

---

[← Back to README](../README.md) · [← Day 2 Build Guide](day2-hopscotch-build-guide.md) · [Next: Day 4 — From What Is Saved to What Is Sent →](day4-saved-vs-sent.md)
