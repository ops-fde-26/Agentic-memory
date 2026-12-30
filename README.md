# Agentic-memory

A hands-on learning guide and project repository exploring how to design, scale, and manage **memory for agentic AI workflows** — from a Python list in one process, to shared Redis across many copies, to checkpoints that save every step, to a request that sends only a summary and the newest messages that fit, to a Postgres store that remembers the parent in every new chat, to forgetting, deletion and background tidying.

---

## Learning path

<img src="images/fig-learning-path-6.png" alt="Learning path: Day 1 session memory, Day 2 Hopscotch on Redis, Day 3 checkpoints, Day 4 trim and summary, Day 5 Postgres store, Day 6 forgetting" width="1046" style="max-width:100%;height:auto">

Each topic links to its section in the guides. Read top to bottom: every day starts from the problem the day before left open.

**[Day 1 — Session memory](docs/day1-session-memory.md)** · *Why does the bot forget, and where should history live?*
1. [LLMs are stateless](docs/day1-session-memory.md#core-principles)
2. [In-process dict breaks at scale](docs/day1-session-memory.md#part-1-why-in-process-memory-breaks-on-sale-day)
3. [User ID · token · thread ID](docs/day1-session-memory.md#part-2-finding-ashas-history)
4. [Redis `LIST`: `LPUSH` + `LRANGE`](docs/day1-session-memory.md#part-3-redis-the-shared-store)

> ↓ *Next: one shared store works in a notebook — now build a real app with many stateless copies.*

**[Day 2 — Hopscotch on Redis](docs/day2-storage-and-architecture.md)** · *How do many stateless copies share memory safely?*
1. [Redis vs Postgres](docs/day2-storage-and-architecture.md#storage-choices-redis-or-postgresql), [tiered memory](docs/day2-storage-and-architecture.md#tiered-memory-architecture), [the Hopscotch project](docs/day2-storage-and-architecture.md#project-hopscotch-winter-sale-assistant)
2. [Token `STRING`](docs/day2-hopscotch-build-guide.md#step-1--identity-the-token-assistantauthpy--string) · [chat list `ZSET`](docs/day2-hopscotch-build-guide.md#step-3--chat-list-assistantmemorypy-part-2--sorted-set)
3. [Chat history `LIST`](docs/day2-hopscotch-build-guide.md#step-2--chat-history-assistantmemorypy-part-1--list) · cart `HASH` ([given `tools.py`](docs/day2-storage-and-architecture.md#given-components))
4. [Hand-written `load_memory` / `save_memory` nodes](docs/day2-hopscotch-build-guide.md#step-4--the-graph-assistantgraphpy--langgraph) → [demo](docs/day2-hopscotch-build-guide.md#step-5--running-the-demo) → [surge test](docs/day2-hopscotch-build-guide.md#step-6--concurrency-test-surgepy)

> ↓ *Next: memory code written by hand around the loop — let LangGraph save the whole state instead.*

**[Day 3 — Checkpoints](docs/day3-checkpoints.md)** · *Can the framework save every step, and let us go back?*
1. [Memory 2 vs Memory 3](docs/day3-checkpoints.md#what-changes-memory-2-vs-memory-3) · [checkpoints](docs/day3-checkpoints.md#checkpoints-what-they-are--how-they-work) · [`RedisSaver` on Redis Cloud 8](docs/day3-checkpoints.md#redis-cloud-for-hopscotch-memory3check_redispy--given) · [compile with a checkpointer](docs/day3-checkpoints.md#compile-with-a-checkpointer-checkpointerpy--graphpy--apipy)
2. [`get_state` · `get_state_history`](docs/day3-checkpoints.md#reading-a-thread-memory3inspect_threadpy--apipy--apppy)
3. [Replay & fork a wrong step](docs/day3-checkpoints.md#replay-and-fork-memory3replay_forkpy)
4. [TTL expiry](docs/day3-checkpoints.md#expiry-assistantcheckpointerpy) · [choosing a backend](docs/day3-checkpoints.md#choosing-a-backend) · [wrap-up](docs/day3-checkpoints.md#wrap-up-what-changed-and-what-stayed)

> ↓ *Next: the checkpointer sends the whole thread — decide what the model actually needs to see.*

**[Day 4 — What is sent](docs/day4-saved-vs-sent.md)** · *Of everything saved, what should the model see?*
1. [Token cost grows with the turns](docs/day4-saved-vs-sent.md#topic-1--token-cost-saved-vs-sent-memory4measurepy)
2. [Trim to a token budget](docs/day4-saved-vs-sent.md#topic-2--trimming-with-a-token-budget-contextpy--graphpy--configpy)
3. [Summarise the older messages](docs/day4-saved-vs-sent.md#topic-3--summarising-contextpy--graphpy--promptspy--configpy)
4. [Compare the three strategies](docs/day4-saved-vs-sent.md#topic-5--comparing-the-three-strategies-memory4measurepy--show_summarypy--apipy--apppy) · [long-term memory, per user](docs/day4-saved-vs-sent.md#topic-6--long-term-memory) · [wrap-up](docs/day4-saved-vs-sent.md#wrap-up-what-changed-and-what-stayed)

> ↓ *Next: the checkpointer remembers one chat — give the assistant a store that remembers the parent.*

**[Day 5 — Postgres and the store](docs/day5-postgres-and-store.md)** · *How can a brand-new chat already know the parent's child and budget?*
1. [Postgres next to Redis](docs/day5-postgres-and-store.md#topic-1--postgres-next-to-redis) · [one pool per copy](docs/day5-postgres-and-store.md#topic-2--one-pool-per-copy)
2. [The store: namespace, key, value](docs/day5-postgres-and-store.md#topic-3--the-store) · [writing and reading memories](docs/day5-postgres-and-store.md#topic-4--writing-and-reading-memories)
3. [Rules that keep memory safe](docs/day5-postgres-and-store.md#topic-5--rules-that-keep-memory-safe) · [catalogue and orders](docs/day5-postgres-and-store.md#topic-6--the-catalogue-and-orders)
4. [Checkpoints in Postgres](docs/day5-postgres-and-store.md#topic-7--checkpoints-in-postgres) · [five layers](docs/day5-postgres-and-store.md#close--the-memory-picture) · [the 20-memory limit](docs/day5-postgres-and-store.md#children-first-breaks-past-20-memories) · [interview questions](docs/day5-postgres-and-store.md#fde-interview-questions) · [wrap-up](docs/day5-postgres-and-store.md#wrap-up-what-changed-and-what-stayed)

> ↓ *Next: the store only grows — expire unused facts, delete on request, and tidy after the chat.*

**[Day 6 — Forgetting and background memory](docs/day6-forgetting-and-background.md)** · *When should a memory leave, and who decides?*
1. [Expiry and the sweeper](docs/day6-forgetting-and-background.md#topic-1--expiry-forgetting-by-time) · [forget one child, or Forget me](docs/day6-forgetting-and-background.md#topic-2--deletion-on-request)
2. [Background consolidation](docs/day6-forgetting-and-background.md#topic-3--background-memory-and-consolidation) · [six add-ons and memory safety](docs/day6-forgetting-and-background.md#topic-4--beyond-the-core-six-add-ons)
3. [Memories 1 to 6](docs/day6-forgetting-and-background.md#close--the-module-on-one-page) · [finding the right memory](docs/day6-forgetting-and-background.md#next-problem--finding-the-right-memory) · [try it yourself](docs/day6-forgetting-and-background.md#try-it-yourself) · [glossary](docs/day6-forgetting-and-background.md#glossary) · [further reading](docs/day6-forgetting-and-background.md#further-reading) · [wrap-up](docs/day6-forgetting-and-background.md#wrap-up-what-changed-and-what-stayed)

The memory module ends at Day 6.

**[Picture book — Agentic Memory](docs/memory-book.md)** · *Revise Days 1–6, Elf Desk, production memory, and what is still open.* Open the **[PDF](docs/memory-book/Agentic-Memory-Guide.pdf)** and read it in order. Each chapter has a picture, a short explanation, and one line to remember.

Progress and verification for every day: **[docs/STATUS.md](docs/STATUS.md)**.

---

## Concepts we learned

1. **LLMs are stateless.** The model only reads messages sent in the current call, so the app must store conversation history and resend it on every turn.
2. **In-process memory breaks when scaling out.** A Python dict (`chat_history[user_id]`) dies on restart and splits across backend instances; sticky sessions only hide the problem.
3. **Separate identity, authentication, and conversation.** `token` proves who is asking (rotates per sign-in, 1h TTL), `user_id` permanently scopes the customer's data, and `thread_id` isolates each chat.
4. **Redis holds fast, shared working memory.** Every backend copy talks to the same `REDIS_URL` using scoped keys:
   - `STRING` (`hopscotch:token:{token}`) — sign-in token → `user_id` (`EX 3600`)
   - `LIST` (`hopscotch:chat:{user}:{thread}:messages`) — JSON messages (`LPUSH`, `LRANGE 0 19`, `reverse()`, 7-day `EXPIRE`)
   - `SORTED SET` (`hopscotch:user:{user}:threads`) — chat list ordered by last activity (`ZADD`, `ZREVRANGE 0 -1`)
   - `HASH` (`hopscotch:cart:{user}`) — per-parent shopping cart (`HINCRBY`, `HGETALL`, 7-day `EXPIRE`)
5. **Memory wraps the agent loop.** In LangGraph, `load_memory` runs before the `agent ⇄ tools` loop and `save_memory` runs after it, reading `user_id` and `thread_id` strictly from `config` (never from the model).
6. **Use the right store for the job.** Start with **PostgreSQL** as the durable system of record (accounts, orders, full history) and add **Redis** for recent chat windows, expiring tokens, carts, caching, and rate limits.
7. **Let the framework checkpoint the state.** Compiling the graph with a checkpointer (`RedisSaver` on Redis 8) saves the whole state — tool calls included — after every step, keyed by `thread_id`. The hand-written memory nodes go away, and each request sends only the new question.
8. **Checkpoints are debuggable and expire.** `get_state` / `get_state_history` show exactly which step introduced a wrong value; replay (`invoke(None, past_config)`) and fork (`update_state`) branch from before it. `ttl` with `refresh_on_read` expires idle threads after 7 days. The backend (`InMemorySaver`, `SqliteSaver`, `RedisSaver`, `PostgresSaver`) is a per-client choice inside `make_checkpointer()`.
9. **Saving and sending are two decisions.** `trim` sends only the newest messages that fit `MAX_CONTEXT_TOKENS` (1,500) and leaves the checkpoint whole. `summary` also folds older messages into a `summary` key and deletes them with `RemoveMessage`, and only after a final answer, cutting back to a human message. `MEMORY_STRATEGY` switches `none`, `trim` and `summary` with no new packages.
10. **Short-term memory is one thread. Long-term memory is per user.** A new chat starts empty. Facts that should survive (a child's size, a budget) belong in a store any of that user's threads can read. The store is designed in Day 4 and built in Memory 5.
11. **Redis keeps what is recent. Postgres keeps what must last.** Upstash still holds the token, chat list and cart. Redis Cloud still holds checkpoints by default. Postgres holds the catalogue, the orders and the `PostgresStore`. The agent writes memories with `remember_child` and `remember_preference`, and reads them on every model call. The user ID comes from the token, never from the model.
12. **Long-term memory needs forgetting.** Preferences expire after 180 unused days; the sweeper deletes the row later. `forget_child` deletes one child at once. Forget me clears the store, checkpoints and Redis keys, keeps orders, and proves the result with a read-back. A background job consolidates with ADD, UPDATE, DELETE or NONE. A note that reads like a shop rule is refused before it is saved.

## What to use in production

Keep backend copies **stateless**. Authenticate every request via a Bearer token in Redis, derive `user_id` on the server, and scope every key by `user_id` (and `thread_id` for chats):

```text
# Upstash (REDIS_URL)
hopscotch:token:{token}                    → user_42                 (STRING, 1h TTL)
hopscotch:user:user_42:threads             → {thread_7: ts, ...}     (ZSET, 7d idle TTL)
hopscotch:cart:user_42                     → {JK-102|5-6Y: 1, ...}   (HASH, 7d idle TTL)

# Day 2 conversation (replaced in Day 3)
hopscotch:chat:user_42:thread_7:messages   → [ai, human, ai, human]  (LIST, 7d idle TTL)

# Day 3 conversation — Redis Cloud, Redis 8 (CHECKPOINT_REDIS_URL), written by RedisSaver
checkpoint:thread_7:__empty__:{checkpoint_id}   → messages, and from Day 4 a summary  (JSON, 7d idle TTL)
checkpoint_latest:thread_7:__empty__            → newest checkpoint key  (STRING, 7d idle TTL)

# Day 5 — Postgres (DATABASE_URL)
products                                         → sku, name, category, price, sizes
orders / order_items                             → one order and its lines, written in one transaction
store                                            → prefix user_42.children, key aarav, JSON value
```

Trimming does not add a key: it only changes the list passed to the model. Summarising writes the notes into the checkpoint's `summary` field and drops the older messages from the new checkpoint. Older checkpoints still hold the full thread until the 7-day TTL. From Day 5 the model also receives the parent's store lines, after the system prompt and before the summary. `CHECKPOINT_BACKEND=postgres` moves checkpoints into Postgres tables; Redis stays the default. From Day 6 a preference row can carry `expires_at`; children's sizes do not. Forget me deletes the store rows, the checkpoints and the Redis keys, and leaves the orders.

Before invoking the graph, the API checks that `thread_id` is in the user's chat list (`ZSCORE`), because checkpoints are looked up by `thread_id` alone.

---

## System architecture at a glance

<img src="images/fig-hopscotch-architecture.png" alt="Hopscotch assistant system architecture" width="1046" style="max-width:100%;height:auto">

---

## Detailed guides (docs/)

All full explanations, diagrams, code walkthroughs, verification outputs, and troubleshooting tables live in `docs/`:

| Guide | What it covers |
| :--- | :--- |
| **[Day 1 — Session Memory & Redis Basics](docs/day1-session-memory.md)** | Stateless LLMs, scaling out vs. sticky sessions, User ID / Token / Thread ID, JSON serialisation, `LPUSH` + `reverse()` vs. `RPUSH`, and `redis_demo.ipynb` walkthrough (12 diagrams). |
| **[Day 2 — Storage Choices & Hopscotch Architecture](docs/day2-storage-and-architecture.md)** | Redis vs. PostgreSQL comparison, tiered memory architecture, sale-day two-store design, rate limiting & caching, Hopscotch design principles, request lifecycle, and given components (`config.py`, `tools.py`, `api.py`, `app.py`, `surge.py`). |
| **[Day 2 — Hopscotch Build Guide (Steps 1–6)](docs/day2-hopscotch-build-guide.md)** | Step-by-step walkthrough of `auth.py`, `memory.py` (chat history & chat list), `graph.py` (LangGraph memory nodes), 3-terminal demo checklist, `surge.py` 10-parent concurrency test, troubleshooting, and version scope. |
| **[Day 3 — From Hand-Written Memory to Checkpoints](docs/day3-checkpoints.md)** | Memory 2 vs. Memory 3, how checkpoints work, Redis Cloud (Redis 8) setup, compiling with `RedisSaver`, reading a thread (`get_state`, `get_state_history`), replay and fork of a planted bug, TTL expiry, choosing a backend, and the wrap-up (10 diagrams). |
| **[Day 4 — From What Is Saved to What Is Sent](docs/day4-saved-vs-sent.md)** | Token cost, trimming to 1,500 tokens, a running summary, the route after the agent, a measured 12-turn comparison of `none` / `trim` / `summary`, long-term memory, and the design discussion (10 diagrams). |
| **[Day 5 — From One Chat to the Parent](docs/day5-postgres-and-store.md)** | Postgres next to Redis, one pool per copy, the store, memory tools, safety rules, catalogue and orders, checkpoints in Postgres, the five-layer picture, the 20-memory limit bug, and FDE interview questions (14 diagrams). |
| **[Day 6 — From Remembering to Managing Memory](docs/day6-forgetting-and-background.md)** | Expiry and the sweeper, forget one child, Forget me, background consolidation, memory safety, the six-session picture, the leftover problem of which saved facts belong in this prompt, try-it rungs, three tickets, a glossary, and further reading (10 diagrams). |
| **[Picture book — Agentic Memory](docs/memory-book.md)** | A 24-page PDF revision of Days 1–6 and Elf Desk: pictures, simple explanations, production notes, and the work still open. |
| **[Project Status & Verification Log](docs/STATUS.md)** | Status tracker for Days 1–6, the picture book, checklists and verification logs, local Windows setup notes, and roadmap. |

---

## Runnable projects

| Folder | Description |
| :--- | :--- |
| [`day 1/memory-1-session-1/`](day%201/memory-1-session-1/README.md) | Day 1 Jupyter notebooks (`history_list_demo.ipynb` and `redis_demo.ipynb`) demonstrating in-process list memory vs. shared Redis list memory. |
| [`day 2/hopscotch-shopping-assistant-starter/`](day%202/hopscotch-shopping-assistant-starter/README.md) | Day 2 Hopscotch winter sale assistant — stateless FastAPI copies (`:8001`, `:8002`), LangGraph agent with Redis memory, Streamlit client (`app.py`), and 10-user load test (`surge.py`). |
| [`day 3/hopscotch-memory-3-starter/`](day%203/hopscotch-memory-3-starter/README.md) | Day 3 Hopscotch Memory 3 — LangGraph `RedisSaver` checkpointer on Redis Cloud (Redis 8), thread inspection, replay/fork, and TTL expiry. |
| [`day 4/hopscotch-memory-4-starter/`](day%204/hopscotch-memory-4-starter/README.md) | Day 4 Hopscotch Memory 4 — `none`, `trim` and `summary` on the same checkpointer, `memory4/measure.py`, and a running summary in the demo. |
| [`day 5/hopscotch-memory-5-starter/`](day%205/hopscotch-memory-5-starter/README.md) | Day 5 Hopscotch Memory 5 — Postgres catalogue, orders and `PostgresStore`, memory tools, and an optional `PostgresSaver`. |
| [`day 6/hopscotch-memory-6-starter/`](day%206/hopscotch-memory-6-starter/README.md) | Day 6 Hopscotch Memory 6 — preference TTL and sweeper, `forget_child`, Forget me, consolidation, and the poison demo. |
