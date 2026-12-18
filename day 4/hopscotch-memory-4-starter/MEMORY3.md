# Memory 3: Persistence with checkpointers

Memory 2 saved the chat ourselves: the `load_memory` node read a Redis list before each turn, and the `save_memory` node pushed the question and the answer after it. Memory 3 hands that job to LangGraph. The graph is compiled with a **checkpointer**, and from then on every graph step is saved automatically under the chat's `thread_id`.

What stays the same: sign-in tokens, the chat list and the cart stay in Upstash (`REDIS_URL`). The tools, prompts, auth and the `POST /chat` body do not change.

What moves: the conversation now lives in a **second** Redis database on Redis Cloud (`CHECKPOINT_REDIS_URL`), written by `RedisSaver`.

## What changed in the repo

| File | Change |
|---|---|
| `requirements.txt` | Adds `langgraph-checkpoint-redis==0.5.2` |
| `.env.example` | Adds `CHECKPOINT_REDIS_URL` and `CHECKPOINT_TTL_MINUTES` |
| `assistant/config.py` | Reads the two new settings. TTL defaults to 7 days (10080 minutes). Memory 2's `WINDOW` is removed |
| `assistant/checkpointer.py` | **New.** `make_checkpointer()` returns a `RedisSaver` with a TTL and builds its indexes |
| `assistant/graph.py` | `load_memory` and `save_memory` are removed, the state is `MessagesState`, and the graph is compiled with the checkpointer. Each call sends only the new question |
| `assistant/memory.py` | Keeps only the chat list. `history_key`, `load_history` and `save_messages` are removed |
| `api.py` | `/chat` checks the chat list, then passes `thread_id` in the config. `/history` and `/threads` read from `graph.get_state` |
| `app.py` | The "Inside Redis" panel becomes "Inside memory": saved messages, checkpoints, chats, TTL |
| `check_setup.py` | Adds a fourth check: the checkpointer |
| `memory3/` | **New.** The scripts for the session (below) |

## Topics and commands

Topic numbers match the Memory 3 build guide.

| Topic | What it shows | Command |
|---|---|---|
| 1 | From hand-written memory to checkpoints | concept |
| 2 | Checkpoints | concept |
| 3 | Redis Cloud for Hopscotch | `python -m memory3.check_redis` |
| 4 | Compile with a checkpointer | `python -m assistant.graph` |
| 5 | Reading a thread: `get_state` and `get_state_history` | `python -m memory3.seed_planted_bug`, `python -m memory3.inspect_thread <thread_id> user_42`, `python api.py 8001`, `python api.py 8002`, `streamlit run app.py` |
| 6 | Replay and fork from an earlier checkpoint | `python -m memory3.replay_fork <thread_id> user_42` |
| 7 | Expiry | `python -m memory3.ttl_check <thread_id>` |
| 8 | Choosing a backend | discussion |

## What else changes

- **Tool messages are saved.** The checkpointer saves the whole state, including tool calls and tool results. The chat window still shows only questions and answers.
- **The whole thread is sent to the model.** Memory 2's window of 20 is gone.
- **Each chat is checked against the user's chat list.** The checkpointer finds a chat by its thread ID alone, so `/chat` and `/history` return 404 for a chat that is not in the signed-in user's chat list.
- **Memory 2's saved chats are not read.** They are in the old `hopscotch:chat:{user_id}:{thread_id}:messages` lists. Start new chats.
- **Two Redis databases.** Upstash for tokens, the chat list and the cart; Redis Cloud for conversations.
- **Reading history on RedisSaver.** `get_state_history` returns each checkpoint's messages as raw dicts with `langgraph-checkpoint-redis` 0.5.2, so `inspect_thread.py` and `replay_fork.py` load each checkpoint with `graph.get_state(snap.config)`.
