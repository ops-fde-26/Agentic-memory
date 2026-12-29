# Hopscotch winter sale assistant: Memory 6, forgetting and background memory

## New in Memory 6

This repo is the finished Memory 5 code plus the given files for Memory 6. Add one line to your Memory 5 `.env`: `PREFERENCE_TTL_MINUTES=259200`. There are no new packages.

| Topic | Written in class | Run |
|---|---|---|
| 1 · Expiry | `ttl={...}` and the sweeper in `assistant/store.py`; `ttl=PREFERENCE_TTL_MINUTES` in `assistant/tools.py` | `python -m memory6.ttl_demo` |
| 2 · Deletion on request | `forget_child` in `assistant/tools.py` | In the demo: "Please forget Aarav's details.", then the **Forget me** button |
| 3 · Background memory | Given | `python -m memory6.consolidate` |
| 4 · Memory safety | Given | `python -m memory6.poison_demo` |

`ttl_demo` needs the topic 1 code. The rest of this page is the Memory 5 README.

## Memory 5: Postgres and long-term memory

A shopping assistant for Hopscotch's kids' winter sale. A parent gives the child's size and a budget once, asks for jackets or sweaters, says "add the second one", and comes back later to find the chat where it was. The app runs as several copies, so every message can land on a different copy.

Memory 3 saved every chat with a **checkpointer**, and Memory 4 kept every chat small. But the checkpointer finds saved state by `thread_id`, so it remembers **a chat, not a person**: in a new chat the assistant asks for the child's size again. Memory 5 adds a memory of the parent that every chat can read:

- **The store** (`PostgresStore`): a few chosen facts per parent, such as each child's size and the budget, filed under a namespace that starts with the user ID. The agent writes them with two tools during the chat and reads them on every model call.
- **Postgres** next to Redis: the catalogue, the orders and the store live in Postgres, the durable layer. Redis keeps what is recent and short-lived: the sign-in token, the chat list, the cart and the checkpoints.

Two new packages: `psycopg` (with its connection pool) and `langgraph-checkpoint-postgres`.

```mermaid
flowchart LR
  C["app.py<br/>Streamlit demo"] --> A["api.py<br/>copy on :8001"]
  C --> B["api.py<br/>copy on :8002"]
  A --> G["graph: agent, tools, summarise<br/>compiled with a checkpointer and a store"]
  B --> G
  G -->|"system prompt + memories<br/>+ summary + newest messages"| M["model"]
  A --> U[("Upstash (REDIS_URL)<br/>tokens, chat lists, carts")]
  B --> U
  G --> R[("Redis Cloud, Redis 8 (CHECKPOINT_REDIS_URL)<br/>checkpoints: one chat")]
  G --> P[("Postgres (DATABASE_URL)<br/>products, orders, store: the parent")]
```

## Setup

You need Python 3.11 or newer, an OpenRouter key, the Upstash Redis URL from Memory 1 to 4, the free Redis Cloud database from Memory 3, and a Postgres database: a free [Neon](https://neon.tech) project or a local PostgreSQL install. Windows commands are in [COMMANDS.md](COMMANDS.md).

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
```

Fill in `.env`. The first eight values are the same as in Memory 4; the last three are new:

```
OPENROUTER_API_KEY=your-key
REDIS_URL=rediss://default:<password>@<host>.upstash.io:6379
CHECKPOINT_REDIS_URL=redis://default:<password>@<host>:<port>
CHECKPOINT_TTL_MINUTES=10080

MEMORY_STRATEGY=summary
MAX_CONTEXT_TOKENS=1500
SUMMARY_AFTER=12
KEEP_LAST=6

DATABASE_URL=postgresql://<user>:<password>@<host>/<database>?sslmode=require
CHECKPOINT_BACKEND=redis
MEMORY_LIMIT=20
```

Neon: open your project, click **Connect** and copy the connection string. It ends with `?sslmode=require`. Local PostgreSQL: `postgresql://postgres:<password>@localhost:5432/hopscotch`. The app stops at start-up with a clear message if `DATABASE_URL` is missing.

Then check the packages and the three databases:

```bash
python check_setup.py              # four lines: Packages, Redis, Model OK and Checkpointer: RedisSaver
python -m memory3.check_redis      # ping, version 8.x, JSON OK, Search OK
python -m memory5.check_postgres   # the Postgres version and the tables that exist so far
```

## What is given and what is written in class

| File | Who writes it | What it does |
|---|---|---|
| `assistant/config.py` | Given | Adds `DATABASE_URL`, `CHECKPOINT_BACKEND` and `MEMORY_LIMIT` |
| `assistant/checkpointer.py` | Given | `CHECKPOINT_BACKEND=postgres` switches to `PostgresSaver` (topic 7). Redis stays the default |
| `memory5/` | Given | `check_postgres.py`, `schema.sql`, `seed.py`, `show_memories.py`, `explore.sql`, and `background_memories.py` (stretch) |
| `assistant/db.py` | Written in class, topic 2 | One connection pool per copy, and `get_product` |
| `check_setup.py` | Given, pushed in topic 2 | Its 4th line checks Postgres |
| `assistant/store.py` | Written in class, topic 3 | `make_store()`: a `PostgresStore` on the same pool |
| `assistant/memories.py` | Written in class, topic 3 | The two namespaces, `load_memories`, `memory_text` |
| `assistant/tools.py` | Extended in class, topics 4 and 6 | `remember_child` and `remember_preference` (topic 4); `search_products` in SQL (topic 6). `place_order`, `past_orders` and the `get_product` lookups are given and come with the topic 4 push |
| `assistant/graph.py` | Extended in class, topic 4 | The agent reads the store on every call; the graph is compiled with `store=` |
| `assistant/prompts.py` | Given, pushed in topic 4 | The memory rules and `MEMORY_HEADER` (explained in topic 5) |
| `api.py`, `app.py` | Given, pushed in topic 4 | `GET /memories`; the demo lists the long-term memory |
| `memory4/measure.py` | Given, pushed in topic 4 | Passes an `InMemoryStore`, so earlier memories cannot help its recall test |
| `data.py`, `auth.py`, `memory.py`, `context.py` | Given | Unchanged. `data.py` is now only what `seed` loads into the `products` table |

The class files are pushed to this repo after each topic. Run `git pull` to get them.

## Commands, in the order of the build guide

| Topic | After `git pull`, run |
|---|---|
| 1 · Postgres next to Redis | `python -m memory5.check_postgres` |
| 2 · One pool per copy | `python -m assistant.db` (it reads the `products` table: on a new database, run it again after `seed` in topic 3) |
| 3 · The store | `python -m memory5.seed`, `python -m memory5.check_postgres`, `python -m assistant.store`, `python -m assistant.memories` |
| 4 · Writing and reading memories | `python -m assistant.graph`; then `python api.py 8001`, `python api.py 8002` and `streamlit run app.py` in three terminals, sign in as `asha@example.com`, and run `python -m memory5.show_memories user_42` |
| 5 · Rules that keep memory safe | In the demo, the gift for a niece and the size correction; then `python -m memory5.show_memories user_42` |
| 6 · The catalogue and orders | `python -m assistant.tools`; `psql "<your DATABASE_URL>" -f memory5/explore.sql` (or paste the queries into the Neon SQL Editor) |
| 7 · Checkpoints in Postgres | Set `CHECKPOINT_BACKEND=postgres` in `.env`, restart both copies, send one message, run `python -m memory5.check_postgres`, then set it back to `redis` |

`seed` is safe to run again. `show_memories` prints one parent's memories twice: through `store.search`, then as rows of the `store` table. Never commit `.env`: it now holds three passwords.
