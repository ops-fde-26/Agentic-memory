# Agentic-memory

A hands-on learning guide and project repository exploring how to design, scale, and manage **memory for agentic AI workflows** — moving from single-process Python lists to multi-instance stateless agents backed by shared Redis.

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

## What to use in production

Keep backend copies **stateless**. Authenticate every request via a Bearer token in Redis, derive `user_id` on the server, and scope every key by `user_id` (and `thread_id` for chats):

```text
hopscotch:token:{token}                    → user_42                 (STRING, 1h TTL)
hopscotch:chat:user_42:thread_7:messages   → [ai, human, ai, human]  (LIST, 7d idle TTL)
hopscotch:user:user_42:threads             → {thread_7: ts, ...}     (ZSET, 7d idle TTL)
hopscotch:cart:user_42                     → {JK-102|5-6Y: 1, ...}   (HASH, 7d idle TTL)
```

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
| **[Project Status & Verification Log](docs/STATUS.md)** | Live status tracker across Day 1, Day 2, verification results (`check_setup.py`, module tests, `surge.py 10`), local Windows setup notes, and next roadmap items. |

---

## Runnable projects

| Folder | Description |
| :--- | :--- |
| [`day 1/memory-1-session-1/`](day%201/memory-1-session-1/README.md) | Day 1 Jupyter notebooks (`history_list_demo.ipynb` and `redis_demo.ipynb`) demonstrating in-process list memory vs. shared Redis list memory. |
| [`day 2/hopscotch-shopping-assistant-starter/`](day%202/hopscotch-shopping-assistant-starter/README.md) | Day 2 Hopscotch winter sale assistant — stateless FastAPI copies (`:8001`, `:8002`), LangGraph agent with Redis memory, Streamlit client (`app.py`), and 10-user load test (`surge.py`). |
