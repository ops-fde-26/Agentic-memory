# Hopscotch winter sale assistant: Memory 3, persistence with checkpointers

A shopping assistant for Hopscotch's kids' winter sale. A parent gives the child's size and a budget once, asks for jackets or sweaters, says "add the second one", and comes back later to find the chat where it was. The app runs as several copies, so every message can land on a different copy.

In Memory 2 we saved the conversation ourselves, with `load_memory` and `save_memory` nodes and a Redis list. In Memory 3 LangGraph takes over: the graph is compiled with a **checkpointer** (`RedisSaver`), which saves the whole graph state after every step and loads it back on the next call.

```mermaid
flowchart LR
  C["app.py<br/>Streamlit demo"] --> A["api.py<br/>copy on :8001"]
  C --> B["api.py<br/>copy on :8002"]
  A --> G["graph: agent, tools<br/>compiled with RedisSaver"]
  B --> G
  A --> U[("Upstash (REDIS_URL)<br/>tokens, chat lists, carts")]
  B --> U
  G --> R[("Redis Cloud, Redis 8 (CHECKPOINT_REDIS_URL)<br/>checkpoints")]
```

## Setup

You need Python 3.11 or newer, an OpenRouter key, the Upstash Redis URL from Memory 1 and 2, and a free Redis Cloud database (below). Windows commands are in [COMMANDS.md](COMMANDS.md).

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
```

Fill in `.env`:

```
OPENROUTER_API_KEY=your-key
REDIS_URL=rediss://default:<password>@<host>.upstash.io:6379
CHECKPOINT_REDIS_URL=redis://default:<password>@<host>:<port>
CHECKPOINT_TTL_MINUTES=10080
```

Then check both databases and the model:

```bash
python check_setup.py              # three OK lines (a fourth, the checkpointer, comes later in class)
python -m memory3.check_redis      # ping, version 8.x, JSON OK, Search OK
```

### The free Redis Cloud database (about 5 minutes)

Upstash cannot hold the checkpoints: `RedisSaver` needs the JSON and Search modules that come with Redis 8.

1. Go to redis.io/try-free and sign up. No card is needed.
2. Create a database on the **Free** plan (30 MB), in the region closest to you, with the newest Redis version (8.x).
3. Open it, click **Connect**, choose **Redis CLI**, and copy everything after `-u` into `CHECKPOINT_REDIS_URL` in `.env`.

The password is inside the URL, so keep it in `.env` only. `.env` is in `.gitignore`.

## What is given and what is written in class

| File | Who writes it | What it does |
|---|---|---|
| `assistant/config.py`, `data.py`, `prompts.py`, `tools.py`, `auth.py` | Given | Settings, catalogue, prompt, tools and sign-in, as in Memory 2 |
| `api.py`, `app.py`, `surge.py` | Given | The backend (chat list check, `thread_id` in the config, `/history` and `/threads` read from the checkpointer) and the demo |
| `memory3/check_redis.py`, `seed_planted_bug.py`, `ttl_check.py`, `restart_demo.py` | Given | Session scripts |
| `assistant/checkpointer.py` | Written in class, topic 4 (expiry added in topic 7) | `make_checkpointer()` returns a `RedisSaver` |
| `assistant/graph.py` | Written in class, topic 4 | The agent and tools loop, compiled with the checkpointer |
| `assistant/memory.py` | Trimmed in class, topic 4 | Keeps only the chat list |
| `memory3/inspect_thread.py` | Written in class, topic 5 | Prints a thread's latest state and every checkpoint |
| `memory3/replay_fork.py` | Written in class, topic 6 | Replays and forks from the checkpoint before a wrong answer |

The class files are pushed to this repo after each topic. Run `git pull` to get them. `api.py` and the demo need `graph.py`, so they run from topic 4's push onwards.

## Commands, in the order of the build guide

| Topic | After `git pull`, run |
|---|---|
| 3 · Redis Cloud | `python -m memory3.check_redis` |
| 4 · Compile with a checkpointer | `python -m assistant.graph` |
| 5 · Reading a thread | `python -m memory3.seed_planted_bug`, then `python -m memory3.inspect_thread <thread_id> user_42`; then `python api.py 8001`, `python api.py 8002` and `streamlit run app.py` in three terminals |
| 6 · Replay and fork | `python -m memory3.replay_fork <thread_id> user_42`, then `inspect_thread` again |
| 7 · Expiry | `python -m memory3.ttl_check <thread_id>` |

`<thread_id>` is the ID that `seed_planted_bug` prints. In the demo, sign in as `asha@example.com`: the seeded chat opens, and the **Inside memory** panel shows the saved messages, the checkpoints and the thread ID.

Optional extras: `python -m memory3.restart_demo write`, then `python -m memory3.restart_demo read` in a new process (the chat survives a restart), and `python surge.py 10` with both copies running (10 of 10 on both lines).
