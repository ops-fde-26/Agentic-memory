# Hopscotch winter sale assistant: Memory 4, trimming and summarising

A shopping assistant for Hopscotch's kids' winter sale. A parent gives the child's size and a budget once, asks for jackets or sweaters, says "add the second one", and comes back later to find the chat where it was. The app runs as several copies, so every message can land on a different copy.

In Memory 3 the graph was compiled with a **checkpointer** (`RedisSaver`), which saves the whole thread and loads it back every turn. The agent then sent that whole thread to the model, so the input tokens grew on every turn. Memory 4 separates **what is saved** (the checkpoint) from **what is sent** (the request to the model):

- **trim**: send only the newest messages that fit a token budget. The saved thread does not change.
- **summary**: trim, and also fold older messages into a running `summary` key, then delete them with `RemoveMessage`, so new checkpoints are smaller.

`MEMORY_STRATEGY` in `.env` switches between `none` (Memory 3 behaviour), `trim` and `summary` without changing code. No new packages.

```mermaid
flowchart LR
  C["app.py<br/>Streamlit demo"] --> A["api.py<br/>copy on :8001"]
  C --> B["api.py<br/>copy on :8002"]
  A --> G["graph: agent, tools, summarise<br/>compiled with RedisSaver"]
  B --> G
  G -->|"system prompt + summary<br/>+ newest messages that fit"| M["model"]
  A --> U[("Upstash (REDIS_URL)<br/>tokens, chat lists, carts")]
  B --> U
  G --> R[("Redis Cloud, Redis 8 (CHECKPOINT_REDIS_URL)<br/>checkpoints: newest messages + summary")]
```

## Setup

You need Python 3.11 or newer, an OpenRouter key, the Upstash Redis URL from Memory 1 to 3, and the free Redis Cloud database from Memory 3. Windows commands are in [COMMANDS.md](COMMANDS.md).

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
```

Fill in `.env`. The first four values are the same as in Memory 3; the last four are new:

```
OPENROUTER_API_KEY=your-key
REDIS_URL=rediss://default:<password>@<host>.upstash.io:6379
CHECKPOINT_REDIS_URL=redis://default:<password>@<host>:<port>
CHECKPOINT_TTL_MINUTES=10080

MEMORY_STRATEGY=summary
MAX_CONTEXT_TOKENS=1500
SUMMARY_AFTER=12
KEEP_LAST=6
```

Then check the packages, both databases and the model:

```bash
python check_setup.py              # four lines: Packages, Redis, Model OK and Checkpointer: RedisSaver
python -m memory3.check_redis      # ping, version 8.x, JSON OK, Search OK
```

## What is given and what is written in class

| File | Who writes it | What it does |
|---|---|---|
| `assistant/config.py` | Given | Adds `MEMORY_STRATEGY`, `MAX_CONTEXT_TOKENS`, `SUMMARY_AFTER`, `KEEP_LAST` (explained in topics 2 and 3) |
| `assistant/checkpointer.py`, `data.py`, `tools.py`, `auth.py`, `memory.py` | Given | Unchanged from Memory 3 |
| `api.py`, `app.py` | Given | `/history` and the **Inside memory** panel show the strategy and the running summary |
| `memory4/measure.py` | Given | The same 12-turn chat under none, trim and summary: input tokens per turn, saved messages, and what each strategy still knows at the end |
| `memory4/show_summary.py` | Given | A thread's summary, the messages kept word for word, and the message count at each checkpoint |
| `assistant/graph.py` | Given at the start (Memory 3 + `build_graph(checkpointer=None)`), extended in class, topics 2 to 4 | The agent sends a trimmed thread plus the summary; a `summarise` node and a third route after the agent |
| `assistant/context.py` | Written in class, topics 2 and 3 | `trim_for_model`, `cut_point`, `as_text`, the `summarise` node, `summary_message` |
| `assistant/prompts.py` | Extended in class, topic 3 | Adds `SUMMARY_PROMPT` |

The class files are pushed to this repo after each topic. Run `git pull` to get them.

## Commands, in the order of the build guide

| Topic | `.env` | After `git pull`, run |
|---|---|---|
| 1 · Token cost: saved vs sent | `MEMORY_STRATEGY=none` | `python -m memory4.measure none` |
| 2 · Trimming with a token budget | `MEMORY_STRATEGY=trim` | `python -m memory4.measure none trim` |
| 3 · Summarising | | (nothing to run: the summarise node is wired in topic 4) |
| 4 · The route after the agent | | `python -m assistant.graph` (optional check) |
| 5 · Comparing the three strategies | `MEMORY_STRATEGY=summary` | `python -m memory4.measure` (about 80 model calls); then `python api.py 8001`, `python api.py 8002` and `streamlit run app.py` in three terminals, chat for more than 8 turns, and run `python -m memory4.show_summary <thread_id>` |

`measure.py` uses an `InMemorySaver`, so it does not write to your Redis Cloud database. `<thread_id>` is the thread ID shown in the demo's **Inside memory** panel. Sign in as `asha@example.com`. The message count in `show_summary` grows step by step and drops at each step where `summarise` ran.

Topics 6 and 7 (long-term memory and the design discussion) have no code. Memory 5 builds long-term memory.
