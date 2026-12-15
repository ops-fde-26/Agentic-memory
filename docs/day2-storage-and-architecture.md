# Day 2 — Storage Choices & Hopscotch Architecture

[← Back to README](../README.md) · [← Day 1](day1-session-memory.md) · [Next: Build Guide (Steps 1–6) →](day2-hopscotch-build-guide.md)

---

## Storage choices: Redis or PostgreSQL

Both can hold chat memory, but they solve different problems — most production systems use **both**.

| Dimension | PostgreSQL | Redis |
| --- | --- | --- |
| **Type** | Relational database | Key-value store |
| **Where data lives** | On disk | In memory (RAM) |
| **Data model** | Tables of rows and columns | Key → string, list, hash, or sorted set |
| **How it is queried** | SQL | Key-based commands (`LPUSH`, `LRANGE`, `GET`, etc.) |
| **Durability** | Every committed write survives a crash or restart | Built for speed; primarily temporary/ephemeral working data |
| **Speed** | Disk-backed (slower than RAM, optimised for durable queries) | Sub-millisecond reads and writes |
| **Role in production** | **System of record** — the place that must never lose data | **Fast shared working memory** — data that is read constantly or is temporary |

### Side by side

| Capability | PostgreSQL | Redis |
| --- | --- | --- |
| **Survives a restart** | Yes, by design | Only with persistence turned on |
| **Speed** | Fast with an index | Very fast |
| **Expire temporary state** | Clean-up jobs you write | Built-in key expiry (`redis.expire(key, seconds)` / TTL) |
| **Keep full chat history safely** | Good default | Needs persistence settings |
| **Rate limits across copies** | Possible, but heavier | A shared counter that expires |
| **Typical use** | Accounts, orders, payments, full history | Sessions, caches, counters, recent items |

**The rule:** Start with **Postgres** for a first application. Add **Redis** for cached recent messages, expiring keys, and counters.

---

## Tiered memory architecture

<img src="../images/fig-memory-tiers.png" alt="Tiered chat memory across four stores" width="1046" style="max-width:100%;height:auto">

Newer, frequently read data stays on the left; older and long-term data moves to the right.

- **Latest 10–20 messages → Redis:** Read on every single turn, so they stay in fast in-memory Redis.
- **Older messages → PostgreSQL:** Kept safely on disk as the system of record and loaded only when needed.
- **Very old chats → Retrieval search:** Found by searching relevant snippets rather than loading entire transcripts.
- **Facts about the user → Knowledge graph:** Durable facts (such as a child's size) stored independently of any single chat thread.

*(This is a common production memory pattern, not the published design of any specific product.)*

---

## Real-world example: Hopscotch on sale day

<img src="../images/fig-sale-day-two-stores.png" alt="One application, two stores on sale day" width="1046" style="max-width:100%;height:auto">

At 10:00 the winter sale opens and thousands of parents arrive at once. Any number of stateless app server copies talk to **two stores**, each holding what it is best at:

- **Redis (fast, temporary — read on every request, can be rebuilt if lost):**
  - Sign-in tokens (`1 hour` expiry)
  - Recent chat window (`7 days` expiry)
  - Cart (`7 days` expiry)
  - Rate-limit counters (`1 minute` expiry)
- **PostgreSQL (durable record — must never be lost, queried and joined with SQL):**
  - Accounts
  - Orders and payments
  - Full chat history
  - Product catalogue

**Failure test:** If Redis were wiped, parents would sign in again and recent data would be rebuilt from Postgres. If Postgres were lost, orders and payments would be gone.

---

## Where Redis earns its place

<img src="../images/fig-redis-use-cases.png" alt="Where Redis earns its place: rate limiting and caching" width="1046" style="max-width:100%;height:auto">

- **Rate limiting:** Limit each parent to 20 messages per minute across all app copies:
  ```text
  INCR   rate:user_42:10_56  → 1, 2, 3 ... 20
  EXPIRE rate:user_42:10_56 60
  ```
  Request 21 in that minute is rejected. Calling `redis.expire(key, 60)` makes the key vanish with the minute so no clean-up job is needed, and every app copy reads the same shared counter.
- **Caching:** `"Best-selling jackets in 5-6Y"` is the same answer for every parent:
  ```text
  miss → query Postgres → store in Redis (5 min)
  hit  → read from Redis
  ```
  Only the first request queries PostgreSQL; thousands of later requests read the cached result from Redis until it expires.

---

## Project: Hopscotch winter sale assistant

A shopping assistant whose memory is held in Redis so any running copy of the application can serve any parent (`day 2/hopscotch-shopping-assistant-starter/`).

### Design principles

| # | Principle | Rule |
| --- | --- | --- |
| 1 | **Stateless copies** | No copy retains data between requests. All state is held in Redis. |
| 2 | **Identity from the token** | The `user_id` is derived from the token alone — never from the request body or the model. |
| 3 | **Scoped keys** | Every key begins with `hopscotch:`. Every key except the token also contains the `user_id`. |
| 4 | **Memory outside the loop** | One node loads memory before the agent loop; one node saves it afterwards. |

### System architecture

<img src="../images/fig-hopscotch-architecture.png" alt="Hopscotch assistant system architecture" width="1046" style="max-width:100%;height:auto">

**How to read this diagram**

- `app.py` is the demo client. It sends each request to the next backend copy.
- The two `api.py` copies (`:8001` and `:8002`) run identical code as separate processes. Each checks the token, then runs the graph. Neither copy keeps state between requests — stopping one loses nothing.
- **Redis** holds all state. Each row is one key pattern (prefixed with `hopscotch:`), with its Redis type on the right:
  - `hopscotch:token:{token}` (**string**) — maps a sign-in token to `user_id` (`assistant/auth.py`).
  - `hopscotch:chat:{user}:{thread}:messages` (**list**) — conversation messages per user and thread (`assistant/memory.py`).
  - `hopscotch:user:{user}:threads` (**sorted set**) — user's chat list, newest first (`assistant/memory.py`).
  - `hopscotch:cart:{user}` (**hash**) — user's shopping cart (`assistant/tools.py`, given).
- Inside each copy, the graph runs `load_memory`, then the `agent` and `tools` loop (`search_products`, `add_to_cart`, `view_cart`), then `save_memory`.
- **Numbers 1 to 4** mark the build step that creates each part (`1` token, `2` chat messages, `3` thread list, `4` `load_memory`/`save_memory` graph nodes). **Unnumbered parts are given.**

### Request lifecycle

<img src="../images/fig-request-lifecycle.png" alt="Request lifecycle from sign-in to saved turn" width="1046" style="max-width:100%;height:auto">

1. **Sign-in:** `/login` stores a token in Redis and returns it with the most recent chat.
2. **Routing:** The client sends each request, carrying its token, to the next available copy.
3. **Authentication:** The copy resolves the token to a `user_id`. An unknown token returns `401`.
4. **Load:** `load_memory` reads the latest 20 messages of the chat.
5. **Answer:** The agent loop produces an answer, calling tools where required.
6. **Save:** `save_memory` stores the question and the answer, and moves the chat to the top of the chat list.

---

## Given components

### `config.py` · `data.py` · `prompts.py`

These files are provided complete and are not modified:

- `assistant/config.py` — sets up the LLM client, one shared Redis connection pool per copy, and all TTL/window limits.
- `assistant/data.py` — holds the sample parents and winter-sale product catalogue, standing in for real databases.
- `assistant/prompts.py` — instructs the model to remember the child's size and budget, always search before answering, and number results so `"add the second one"` works unambiguously.

| Limit (`config.py`) | Value | Behaviour |
| --- | --- | --- |
| **Token** | `1 hour` (`TOKEN_TTL_SECONDS`) | A sign-in stays valid for one hour. |
| **Chat history** | `7 days idle` (`CHAT_TTL_SECONDS`) | Deleted after 7 days without activity; every new write restarts the clock. |
| **Chat list** | `7 days idle` (`CHAT_TTL_SECONDS`) | Deleted after 7 days without activity; every new write restarts the clock. |
| **Cart** | `7 days idle` (`CART_TTL_SECONDS`) | Deleted after 7 days without activity; every new write restarts the clock. |
| **Window** | `20 messages` (`WINDOW`) | Number of recent messages sent to the model on each turn. |

### Product search and cart (`assistant/tools.py`)

<img src="../images/fig-tools-cart-flow.png" alt="Three tools: catalogue search and Redis hash cart" width="1046" style="max-width:100%;height:auto">

- `search_products` filters the catalogue in `data.py` by category, size, and price. It never touches Redis or user identity.
- The cart is one **Redis hash** per parent: `hopscotch:cart:{user_id}`. Each field is `sku|size` and its value is the quantity (e.g., `JK-102|5-6Y → 1`, `SW-201|5-6Y → 2`), with a 7-day `EXPIRE` reset on every add.
- `add_to_cart` increments a field with `HINCRBY`; `view_cart` reads every field with `HGETALL` and returns items and total.
- **Identity safety:** the `agent` chooses the tool, `sku`, and `size`, while `api.py` passes `user_id` through `config` (derived from the token) — never from the model — so the model cannot reach another parent's cart.
- **Verification:** `python -m assistant.tools` prints three jackets, one addition, one size error, and a cart total of `1299`.

### Backend (`api.py`)

<img src="../images/fig-api-routes.png" alt="Backend api.py: token check in front of every route" width="1046" style="max-width:100%;height:auto">

- FastAPI server exposing `/login`, `/threads`, `/chat`, `/history`, and `/health`.
- Every request (except `/login` and `/health`) carries `Authorization: Bearer <token>`.
- `user_from_header()` resolves the token through Redis into a `user_id`. An unknown or expired token ends the request immediately with `401: sign in again`.
- A valid token yields the `user_id`, which each route uses to build its Redis keys (`token`, `history`, `chat list`, `cart`).
- `/chat` runs the LangGraph agent and then calls `touch_thread` to bump the chat to the top of the user's chat list.
- Each backend copy is started on its own port (e.g., `python api.py 8001`), and every reply names the copy that served it.

### Demo client and load test (`app.py` · `surge.py`)

<img src="../images/fig-client-failover.png" alt="Demo client app.py alternating between backend copies with failover over Redis" width="1046" style="max-width:100%;height:auto">

- **`app.py`** is the Streamlit client. Its `call()` helper alternates requests between `:8001` and `:8002` using `requests_sent % 2`.
- **Automatic failover:** if a copy is stopped, catching `ConnectionError` routes the request straight to the other copy. Because both copies read and write the same Redis, stopping `:8001` loses nothing — `:8002` has the full token, history, chat list, and cart state.
- **Minimal browser state:** the browser keeps only the `token` and the open `thread_id`.
- **`surge.py`** simulates 10 parents shopping concurrently across both backend copies, verifying that each parent gets their own child's size back and that each cart holds only its owner's items (zero cross-user leakage).

---

[Next: Day 2 — Hopscotch Build Guide (Steps 1–6) →](day2-hopscotch-build-guide.md)
