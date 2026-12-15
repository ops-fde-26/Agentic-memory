# Hopscotch winter sale assistant: build-along starter

A shopping assistant for Hopscotch's kids' winter sale. A parent gives the child's size and a budget once, asks for jackets or sweaters, says "add the second one", keeps more than one chat, and signs in again later to find everything where it was. On sale day the app runs as several copies behind a load balancer, so every message can land on a different copy. The memory therefore lives in Redis, outside every copy.

| What the parent expects | What is remembered | Redis key | Redis type |
|---|---|---|---|
| The parent says the size and budget once, and every search uses them. | The conversation is remembered. | `hopscotch:chat:{user_id}:{thread_id}:messages` | It is a list. |
| "Add the second one" adds the right jacket. | The last answer's numbered list is remembered. | It is in the same history. | It is a list. |
| The parent keeps several chats and can reopen any of them. | The user's chats are remembered, most recent first. | `hopscotch:user:{user_id}:threads` | It is a sorted set. |
| The cart is there whichever copy answers. | The cart is remembered. | `hopscotch:cart:{user_id}` | It is a hash. |
| Only this parent can see these chats, even after a new sign-in. | A token that proves who is asking is remembered. | `hopscotch:token:{token}` | It is a string. |

This builds on Memory 1. The `save_message` and `load_history` from the Redis notebook become two nodes of the LangGraph agent and tools loop from LangGraph 3 and 4, and the thread ID now separates a user's chats.

```mermaid
flowchart LR
  C["app.py<br/>sends each request to the next copy"] --> A["api.py<br/>copy on :8001"]
  C --> B["api.py<br/>copy on :8002"]
  A --> G["graph: load_memory, agent, tools, save_memory"]
  B --> G
  G --> R[("Redis<br/>tokens, chats, chat lists, carts")]
```

## What is given and what you write

| File | Who writes it | What it does |
|---|---|---|
| `assistant/config.py` | It is given. | It loads `.env`, creates the model and one Redis connection, and holds the limits. |
| `assistant/data.py` | It is given. | It holds the sample parents and the winter sale catalogue. |
| `assistant/prompts.py` | It is given. | It holds the assistant's instructions. |
| `assistant/tools.py` | It is given. | It has `search_products`, `add_to_cart` and `view_cart`, with the cart already in Redis. Read it first: it is your first example of a Redis key per user. |
| `assistant/auth.py` | You write it in step 1. | Sign-in stores a token in Redis, and `resolve_token` turns it back into a user ID. |
| `assistant/memory.py` | You write it in step 2. | It saves each turn, loads the latest 20 messages, and keeps each user's list of chats. |
| `assistant/graph.py` | You write it in step 3. | It is the agent with memory: `load_memory`, `agent`, `tools`, `save_memory`. |
| `api.py`, `app.py`, `surge.py`, `check_setup.py` | They are given. | They are the backend, the Streamlit demo, the surge test and the setup check. |

`api.py` and the demo import your three files, so an `ImportError` before step 3 is done is expected.

## Setup

You need Python 3.11 or newer, an OpenRouter key, and the Redis URL from Memory 1 (Upstash or local). Windows commands are in [COMMANDS.md](COMMANDS.md).

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
python check_setup.py
```

Then check the given tools against your Redis:

```bash
python -m assistant.tools
```

You should see three jackets, one added, one size error, and a cart total of 1299.

## Build it

Each file ends with an `if __name__ == "__main__":` block, so you can run it on its own before moving on.

### Step 1: `assistant/auth.py`

Write `token_key(token)`, `login(email)` and `resolve_token(token)`. `login` looks the email up in `USERS`, makes a token with `secrets.token_urlsafe(24)`, and stores the user ID under the token key with `ex=TOKEN_TTL_SECONDS`.

```bash
python -m assistant.auth
```

You should see a token, `user_42`, about 3600 seconds left, and `None` for an unknown token and an unknown email.

### Step 2: `assistant/memory.py`

Write the history part: `history_key`, `save_messages` (one `LPUSH` of the turn, then `EXPIRE`) and `load_history` (`LRANGE 0 window-1`, then reverse). Then write the chat list: `threads_key`, `touch_thread` (`ZADD` with the current time as the score, then `EXPIRE`) and `list_threads` (`ZREVRANGE 0 -1`, most recent first).

```bash
python -m assistant.memory
```

You should see four messages in order, a window of two, an empty list for another user with the same thread ID, and two chats that swap places after a new message.

### Step 3: `assistant/graph.py`

Write the state, the four nodes, the conditional edge after `agent`, and `build_graph()`, and end the module with `graph = build_graph()`. The user ID and thread ID come from `config["configurable"]`, never from the model.

```bash
python -m assistant.graph
```

You should see three answers. The jacket search uses the size and budget from the first message, and "the second one" is added to the cart.

## Run two copies and the demo

Use three terminals, each with the venv active.

```bash
python api.py 8001
```

```bash
python api.py 8002
```

```bash
streamlit run app.py
```

Sign in as `asha@example.com`. Every question below is also a button under **Try asking**, so nobody has to type.

1. Send "My son is 5 and wears 5-6Y. Keep each item under 1,500."
2. Send "Show me jackets." The list only has jackets in 5-6Y under INR 1,500. The label under each answer says which copy wrote it.
3. Send "Add the second one." The cart shows the jacket.
4. Click **Sign out**, then **Sign in** again. The new sign-in gets a new token, and the same chats and cart come back, because they are stored by user ID.
5. Send "Any sweaters?" The search still uses 5-6Y and 1,500, although nobody repeated them.
6. Click **New chat** and send "Show me jackets." This chat has its own history, so it does not know the size. **Chats** now shows 2.
7. Click the first chat under **Your chats**. Its history comes back from Redis.
8. Stop the copy on 8001 with Ctrl+C. It shows as down, and "What's in my cart?" is answered by the other copy.

## Sale-day surge

With both copies running:

```bash
python surge.py 10
```

Ten parents shop at the same moment. Each gives a size and adds a thermal set on one copy, then asks "Which size did I tell you?" on the other. The script reports how many answers recalled the right size, and how many carts hold only their owner's size. Both should be 10 of 10. Each parent costs about three calls to a small, cheap model.
