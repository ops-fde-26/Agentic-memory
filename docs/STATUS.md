# Project Status & Verification Log

[← Back to README](../README.md)

Last updated: **December 30, 2026**

---

## Summary

| Track | Status | Highlights |
| :--- | :--- | :--- |
| **Day 1 — Session Memory & Redis Basics** | Done & Verified | Notebooks run end-to-end against Upstash Redis; 12 original diagrams; walkthrough documented in [`docs/day1-session-memory.md`](day1-session-memory.md). |
| **Day 2 — Hopscotch Shopping Assistant** | Done & Verified | Full stateless multi-copy FastAPI + LangGraph + Redis + Streamlit app verified; 12 original diagrams; architecture & build guide in `docs/`; `surge.py 10` passed **10/10**. |
| **Day 3 — LangGraph Checkpoints (`RedisSaver`)** | Done & Verified | Memory 3 on Redis Cloud (Redis 8): checkpointer compiled into the graph, thread inspection, replay/fork of a planted bug, and 7-day TTL all verified; 10 original diagrams; full guide in [`docs/day3-checkpoints.md`](day3-checkpoints.md). |
| **Day 4 — Trim, summary, and what is sent** | Done & Verified | `none` / `trim` / `summary` on one 12-turn chat: 25,567 / 23,452 / 20,889 input tokens. Summary kept 4-5Y and ₹1,500 in notes. 10 diagrams in [`docs/day4-saved-vs-sent.md`](day4-saved-vs-sent.md). |
| **Day 5 — Postgres and long-term memory** | Done & Verified | Local PostgreSQL 18.7: 12 products, store write/read across two chats, gift not saved, size correction 5-6Y → 6-7Y, order `2` for `user_42`, PostgresSaver tables created then backend set back to Redis. One child plus 22 preferences dropped the child because `search` applies `MEMORY_LIMIT` before the children-first sort. 14 diagrams in [`docs/day5-postgres-and-store.md`](day5-postgres-and-store.md). |
| **Day 6 — Forgetting and background memory** | Done & Verified | Preference TTL: expired row still readable until `sweep_ttl` deleted it. `forget_child` removed Aarav and left Riya. `DELETE /me` returned `forgotten: true` with leftover counts 0; past orders still answered. Consolidation updated Riya to 6-7Y, deleted Aarav, added swimming. Poison demo saved colours and refused two policy notes. 10 diagrams in [`docs/day6-forgetting-and-background.md`](day6-forgetting-and-background.md). |
| **Picture book — Agentic Memory** | Done | 24-page PDF in [`docs/memory-book/Agentic-Memory-Guide.pdf`](memory-book/Agentic-Memory-Guide.pdf), with the HTML source and 29 pictures. Chapters cover Days 1–6, Elf Desk, production memory, and what is still open. All 24 PDF pages were rendered and checked. |
| **Repository Documentation & Structure** | Done | Root `README.md` is an overview with a linked Day 1→6 learning path and the picture book; details live in modular `docs/`; `scripts/check_docs.py` checks links, anchors, images and staged secrets before every push; pushed to [`ops-fde-26/Agentic-memory`](https://github.com/ops-fde-26/Agentic-memory). |

---

## Day 1 — Checklist

- [x] Cloned `memory-1-session-1` into `day 1/memory-1-session-1/` (single repo, no nested `.git`).
- [x] Created local `.venv` (Python 3.11) and registered Jupyter kernel `Python (memory-1-session-1)`.
- [x] Configured `.env` with `OPEN_ROUTER_API_KEY` and Upstash `REDIS_URL` (`rediss://...`) — gitignored.
- [x] Fixed `load_dotenv(override=True)` in `redis_demo.ipynb` Cell 0 so updated `.env` values override stale empty kernel vars.
- [x] Verified `history_list_demo.ipynb` and `redis_demo.ipynb` end-to-end (`redis_client.ping() == True`, restored history recalls `"Kartik"`).
- [x] Created 12 original Day 1 diagrams in `images/` (`fig-memory.png` through `fig-lpush.png`).
- [x] Documented full walkthrough in [`docs/day1-session-memory.md`](day1-session-memory.md) and cell-by-cell guide in `day 1/memory-1-session-1/README.md`.

---

## Day 2 — Checklist

- [x] Cloned `hopscotch-shopping-assistant-starter` into `day 2/hopscotch-shopping-assistant-starter/` (single repo, no nested `.git`).
- [x] Configured `.env` with `OPENROUTER_API_KEY` and Upstash `REDIS_URL` — gitignored.
- [x] Created short-path virtual environment at `C:\Users\Owner\.venvs\hopscotch-day2` and installed `requirements.txt`.
- [x] Verified all 4 Redis data structures in action:
  - `STRING` — `hopscotch:token:{token}` (1h TTL, `assistant/auth.py`)
  - `LIST` — `hopscotch:chat:{user}:{thread}:messages` (7d idle TTL, `LPUSH` + `LRANGE 0 19` + `reverse()`, `assistant/memory.py`)
  - `SORTED SET` — `hopscotch:user:{user}:threads` (7d idle TTL, `ZADD` + `ZREVRANGE 0 -1`, `assistant/memory.py`)
  - `HASH` — `hopscotch:cart:{user}` (7d idle TTL, `HINCRBY` + `HGETALL`, `assistant/tools.py`)
- [x] Created 12 original Day 2 diagrams in `images/`.
- [x] Documented storage choices, architecture, and given files in [`docs/day2-storage-and-architecture.md`](day2-storage-and-architecture.md).
- [x] Documented Steps 1–6 build guide, verification outputs, troubleshooting, and version scope in [`docs/day2-hopscotch-build-guide.md`](day2-hopscotch-build-guide.md).
- [x] Verified all unit self-tests, dual backend copies (`:8001` & `:8002`), Streamlit UI (`:8501`), and `surge.py 10` concurrency test.

---

## Verification Log (Day 2)

| Check / Command | Status | Observed Output |
| :--- | :---: | :--- |
| `python check_setup.py` | PASS | `1. Packages: OK`, `2. Redis: OK`, `3. Model: OK`, `All set.` |
| `python -m assistant.tools` | PASS | Returned 3 jackets (`JK-101`, `JK-102`, `JK-103`), added `JK-102\|5-6Y`, rejected `9-10Y`, cart total `1299`. |
| `python -m assistant.auth` | PASS | Issued 32-char URL-safe token, resolved `user_42`, TTL `3600s`, returned `None` for unknown token & unknown email. |
| `python -m assistant.memory` | PASS | Chronological history restored, window of `2` enforced, cross-user isolation (`[]`), thread bumped to top (`['thread_test', 'thread_new']`). |
| `PYTHONUTF8=1 python -m assistant.graph` | PASS | Turn 1 stored `5-6Y` & under ₹1,500; Turn 2 excluded ₹2,199 parka; Turn 3 added `JK-102` (`5-6Y`) for `"Add the second one."`. |
| `GET /health` on `:8001` and `:8002` | PASS | Both stateless FastAPI copies returned `{"status":"ok","served_by":"copy :8001 / :8002"}`. |
| `python surge.py 10` | PASS | `Answers that recalled the right size on the other copy: 10 of 10`; `Carts holding only their owner's size: 10 of 10`. |

---

## Day 3 — Checklist

- [x] Cloned `hopscotch-memory-3-starter` into `day 3/hopscotch-memory-3-starter/` (single repo, no nested `.git`).
- [x] Created a free Redis Cloud database (Redis 8, RedisJSON + RediSearch) for checkpoints.
- [x] Configured `.env` with `OPENROUTER_API_KEY`, Upstash `REDIS_URL` (token, chat list, cart), `CHECKPOINT_REDIS_URL` (Redis Cloud) and `CHECKPOINT_TTL_MINUTES=10080` — gitignored.
- [x] Created short-path virtual environment at `C:\Users\Owner\.venvs\hopscotch-day3` and installed `requirements.txt`.
- [x] Confirmed the Memory 2 plumbing is gone: no `load_memory`/`save_memory` nodes, no `history_key`/`save_messages`/`load_history` in `memory.py`, no `WINDOW` in `config.py`.
- [x] Verified checkpointer, thread inspection, API routes on both copies, replay/fork and TTL (log below).
- [x] Created 10 original Day 3 diagrams in `images/` (`fig-day3-*.png`). The README learning path is now `fig-learning-path-6.png`.
- [x] Documented all topics and the Memory 2 vs Memory 3 wrap-up in [`docs/day3-checkpoints.md`](day3-checkpoints.md).

---

## Verification Log (Day 3)

| Check / Command | Status | Observed Output |
| :--- | :---: | :--- |
| `python check_setup.py` | PASS | `1. Packages: OK`, `2. Redis: OK`, `3. Model: OK`, `All set.` |
| `python -m memory3.check_redis` | PASS | `ping: True`, `version: 8.8.0`, `JSON: OK`, `Search: OK`. |
| `PYTHONUTF8=1 python -m assistant.graph` | PASS | 3 turns on one thread; added `JK-102` (`5-6Y`) for `"Add the second one."`; `saved messages: 15` (`human 3, ai 5, tool 7`), `checkpoints in this thread: 13`. Guide shows 10 messages / 2 tool — tool-call count varies by run. |
| `python -m memory3.seed_planted_bug` + `inspect_thread` | PASS | 6 checkpoints, all source `update`; wrong size `6-7Y` entered at step 1. |
| API `/login`, `/threads`, `/history` on `:8001` / `:8002` | PASS | Sign-in opened the seeded chat; title = first question; panel `saved 6`, `tool_messages 1`, `checkpoints 6`; another user's thread → `404`. |
| `python -m memory3.replay_fork <thread> user_42` | PASS | Three branches from step 0: original (`update`, 6-7Y), replay (`fork`, 5-6Y), fork (`update`, 5-6Y, now latest). |
| `python -m memory3.ttl_check <thread>` | PASS | All 49 keys ≈ `604800 s`; keys written ~6 h earlier still ≈ `604799 s` because `refresh_on_read` restarted the clock. |

---

## Day 4 — Checklist

- [x] Cloned `hopscotch-memory-4-starter` into `day 4/hopscotch-memory-4-starter/` (single repo, no nested `.git`).
- [x] Created short-path virtual environment at `C:\Users\Owner\.venvs\hopscotch-day4` and installed `requirements.txt`.
- [x] Configured `.env` from Day 3 plus `MEMORY_STRATEGY=summary`, `MAX_CONTEXT_TOKENS=1500`, `SUMMARY_AFTER=12`, `KEEP_LAST=6` — gitignored.
- [x] Confirmed the class code is already in this clone: `trim_for_model`, `cut_point`, `summarise`, the `summary` state key and the three routes in `after_agent`.
- [x] Verified setup, Redis Cloud, and the 12-turn comparison (log below).
- [x] Created 10 original Day 4 diagrams in `images/` (`fig-day4-*.png`).
- [x] Documented topics 1–7 and the wrap-up in [`docs/day4-saved-vs-sent.md`](day4-saved-vs-sent.md).
- [ ] `python -m memory4.show_summary <thread_id>` needs a demo chat of more than 8 turns. `measure.py` uses an in-memory checkpointer, so it leaves no thread to inspect.

---

## Verification Log (Day 4)

| Check / Command | Status | Observed Output |
| :--- | :---: | :--- |
| `python check_setup.py` | PASS | Packages, Redis, Model OK, and `Checkpointer: RedisSaver`. |
| `python -m memory3.check_redis` | PASS | `ping: True`, `version: 8.8.0`, `JSON: OK`, `Search: OK`. |
| `PYTHONUTF8=1 python -m memory4.measure` | PASS | 12 turns, about 2 min. Totals: `none` 25,567 tokens / 41 saved, `trim` 23,452 / 41, `summary` 20,889 / 10. All three answered 4-5Y and ₹1,500. Summary notes held `JK-101`, `SW-201`, `TH-301`. |

---

## Day 5 — Checklist

- [x] Cloned `hopscotch-memory-5-starter` into `day 5/hopscotch-memory-5-starter/` (single repo, no nested `.git`).
- [x] Installed local PostgreSQL 18.7, created database `hopscotch`, and set `DATABASE_URL` in `.env` — gitignored.
- [x] Created short-path virtual environment at `C:\Users\Owner\.venvs\hopscotch-day5` and installed `requirements.txt`.
- [x] Configured `.env` from Day 4 plus `DATABASE_URL`, `CHECKPOINT_BACKEND=redis`, `MEMORY_LIMIT=20`.
- [x] Confirmed the class code is already in this clone: `db.py`, `store.py`, `memories.py`, memory tools, SQL `search_products`, store read in `agent`.
- [x] Verified setup, seed, pool, store, two-chat recall, gift/correction, orders, and the Postgres checkpointer (log below).
- [x] Created 14 original Day 5 diagrams in `images/` (`fig-day5-*.png`). The README learning path is now `fig-learning-path-6.png`.
- [x] Documented topics 1–7, the wrap-up, the study-note follow-ups, and the `MEMORY_LIMIT` bug in [`docs/day5-postgres-and-store.md`](day5-postgres-and-store.md).
- [ ] This clone's `api.py` / `app.py` still have no `GET /memories` and no long-term list in the Inside memory panel. The starter README says those arrive with the topic 4 push; they are not in the files we cloned. Store inspection used `show_memories`.
- [ ] `memory4/measure.py` still does not pass an `InMemoryStore`. The README says it does.

---

## Verification Log (Day 5)

| Check / Command | Status | Observed Output |
| :--- | :---: | :--- |
| `python check_setup.py` | PASS | Packages, Redis, Model OK, `4. Postgres: 18.7`, `All set.` |
| `python -m memory3.check_redis` | PASS | `ping: True`, `version: 8.8.0`, `JSON: OK`, `Search: OK`. |
| `python -m memory5.check_postgres` before seed | PASS | Connected PostgreSQL 18.7; tables `(none yet)`. |
| `python -m memory5.seed` then `check_postgres` | PASS | `products: 12`; tables `order_items, orders, products, store, store_migrations`. |
| `python -m assistant.db` | PASS | Version 18.7, `products: 12`, `JK-102` navy fleece ₹1,299, sizes 5-6Y / 6-7Y / 7-8Y. |
| `python -m assistant.store` | PASS | `get` and `search` both returned Aarav 5-6Y. |
| `python -m assistant.memories` | PASS | `- child Aarav: size 5-6Y` then `- budget: under 1,500 per item`. |
| `PYTHONUTF8=1 python -m assistant.graph` | PASS | Chat 1 saved Aarav 5-6Y and budget `1,500 rupees`. Chat 2, a new thread, listed JK-103 / JK-102 / JK-101. `messages saved in chat 2: 4`. |
| Demo as `asha@example.com` on `:8001` / `:8002` | PASS | New chat `thread_fcd7b665` searched sweaters `size=5-6Y`, `max_price=1500`. Gift searched jackets `3-4Y` and wrote no niece row. Correction wrote Aarav `6-7Y`. Later jacket search used `6-7Y`. Order `2`: JK-101, 6-7Y, ₹1,499. `past_orders` read it back. |
| `python -m memory5.show_memories user_42` | PASS | One child row `aarav` / `6-7Y`, preference `budget` / `1,500`. |
| `python -m assistant.tools` | PASS | Three jackets, add JK-102, reject 9-10Y, cart 1299, order `1` on 2026-12-29, `past_orders` returned it. |
| `psql` `memory5/explore.sql` query 7 | PASS | Inside the transaction JK-101 was 1399; after `ROLLBACK` it was 1499. |
| `CHECKPOINT_BACKEND=postgres`, one message, `check_postgres` | PASS | New tables `checkpoint_blobs`, `checkpoint_migrations`, `checkpoint_writes`, `checkpoints`. Thread `thread_5c04256f`: saved 2, checkpoints 3. Backend set back to `redis`. |
| `MEMORY_LIMIT` past 20 | FAIL (bug confirmed) | One child, then 22 preferences. `search(..., limit=20)` returned 20 preferences. `load_memories` had no child. Local `max_connections` is 100. Day 6 reads the two namespaces separately and keeps the child. |

---

## Day 6 — Checklist

- [x] Cloned `hopscotch-memory-6-starter` into `day 6/hopscotch-memory-6-starter/` (single repo, no nested `.git`).
- [x] Created short-path virtual environment at `C:\Users\Owner\.venvs\hopscotch-day6` and installed `requirements.txt`. There are no new packages.
- [x] Configured `.env` from Day 5 plus `PREFERENCE_TTL_MINUTES=259200` — gitignored.
- [x] Confirmed the class code is already in this clone: store TTL and sweeper, `forget_child`, `DELETE /me`, `GET /memories`, consolidation, and the policy check.
- [x] Verified expiry, forget one child, Forget me, consolidation, poison demo, and the Day 5 limit fix (log below).
- [x] Created 10 original Day 6 diagrams in `images/` (`fig-day6-*.png`). The README learning path is `fig-learning-path-6.png`.
- [x] Documented topics 1–4, the close, the next problem, the study-note follow-ups, and further reading in [`docs/day6-forgetting-and-background.md`](day6-forgetting-and-background.md).
- [ ] `python -m memory6.consolidate <thread_id> user_42` was not run after the demo: Forget me had already deleted those threads.
- [ ] Study-note rung 3 was not run: we did not reopen the old chat after `forget_child`.
- [ ] Study-note rung 5 is not in this clone: `remember_preference` still uses `POLICY_WORDS`, not a prompt guard.

---

## Picture book — Checklist

- [x] Copied the revision book into [`docs/memory-book/`](memory-book/): `Agentic-Memory-Guide.pdf`, `index.html`, and 29 pictures.
- [x] Linked the book from the README, this status file, and the Day 6 guide.
- [x] Rendered all 24 PDF pages and checked that the pictures, tables, and remember-lines are on the pages.

---

## Verification Log (Picture book)

| Check / Command | Status | Observed Output |
| :--- | :---: | :--- |
| PDF file | PASS | `docs/memory-book/Agentic-Memory-Guide.pdf`, 1,883,853 bytes, `%PDF-1.4`. |
| Page and image count | PASS | 24 pages, 29 embedded images. |
| Page render | PASS | All 24 pages rendered. Cover, contents, Days 1–6 pictures, Elf Desk steps, production notes, leftover work, and the 14 remember-lines were readable. |

---

## Verification Log (Day 6)

| Check / Command | Status | Observed Output |
| :--- | :---: | :--- |
| `python check_setup.py` | PASS | Packages, Redis, Model OK, `4. Postgres: 18.7`, `All set.` |
| `python -m memory3.check_redis` | PASS | `ping: True`, `version: 8.8.0`, `JSON: OK`, `Search: OK`. |
| `python -m memory5.check_postgres` | PASS | Connected PostgreSQL 18.7; Day 5 tables plus the four checkpoint tables from the Day 5 PostgresSaver demo. |
| `python -m memory6.ttl_demo` | PASS | `budget expires_at=None`; `colours` had an `expires_at`. After 5 seconds `get colours` still returned `avoids pink`. `sweep deleted 1 expired row(s)`. After the sweep colours was `None`; budget stayed. |
| Demo as `asha@example.com` | PASS | Saved Riya 5-6Y and Aarav 4-5Y. `Please forget Aarav's details` left only Riya and budget. New chat asked for Aarav's size. Order: Sherpa zip jacket, pink, 5-6Y, ₹1,199. |
| `DELETE /me` | PASS | `deleted`: memories 2, threads 6, redis_keys 2. `left`: all 0. `forgotten: true`. Orders kept. Old token → 401. After sign-in, memories `[]`. `past_orders` still returned the pink jacket and the earlier mustard puffer. |
| `python -m memory6.consolidate` | PASS | UPDATE Riya to 6-7Y, DELETE Aarav, ADD swimming. After: Riya 6-7Y and swimming. The niece line produced no store row; this run did not print an explicit `NONE`. |
| `python -m memory6.poison_demo` | PASS | colours saved; discount and note refused. Store held only colours. |
| Day 5 limit, rechecked on Day 6 | PASS | One child plus 22 preferences: `load_memories` kept the child and 20 preferences. |

---

## Local Environment Notes (Windows)

- **Day 2 venv path (`WinError 206` workaround):** `streamlit==1.67.0` contains deeply nested asset paths that exceed Windows' 260-char MAX_PATH limit when placed inside `day 2/hopscotch-shopping-assistant-starter/.venv`. The Day 2 venv lives at `C:\Users\Owner\.venvs\hopscotch-day2`, the Day 3 venv at `C:\Users\Owner\.venvs\hopscotch-day3`, the Day 4 venv at `C:\Users\Owner\.venvs\hopscotch-day4`, the Day 5 venv at `C:\Users\Owner\.venvs\hopscotch-day5`, and the Day 6 venv at `C:\Users\Owner\.venvs\hopscotch-day6`.
- **Day 5 Postgres:** local PostgreSQL 18.7, service `postgresql-x64-18`, database `hopscotch` on `localhost:5432`. A leftover `PostgreSQL\17\data` folder with no server binaries was left in place.
- **UTF-8 console output:** Set `PYTHONUTF8=1` when running CLI scripts (`assistant.graph`, `surge.py`) on Windows so the `₹` rupee symbol prints without `cp1252` `UnicodeEncodeError`.
- **Secrets:** `.env` files remain local only and are excluded by `.gitignore`. Day 5 and Day 6 `.env` files hold the OpenRouter key, two Redis URLs and the Postgres password.

---

## Next Up (Roadmap)

- [x] **Long-term memory across chats:** a per-user store (a child's size, a budget) that a new thread can read. *(Done in Day 5 with `PostgresStore`. On the demo, a new chat searched sweaters in 5-6Y under ₹1,500 without asking.)*
- [x] **Summarising:** fold older messages into a running summary so earlier facts are not dropped. *(Done in Day 4. On the 12-turn run the summary strategy used 20,889 input tokens against 25,567 for the whole thread.)*
- [x] **Persistence:** replace hand-written memory nodes with managed persistence/checkpointers and retain tool-call context. *(Done in Day 3 with `RedisSaver`.)*
- [x] **Forgetting:** expiry, delete one child, Forget me, and background consolidation. *(Done in Day 6. `DELETE /me` returned `forgotten: true` and past orders still answered.)*
- [x] **Children-first past `MEMORY_LIMIT`:** Day 5 dropped the child. Day 6 reads children and preferences separately; the child stayed. *(Fixed in the Day 6 clone.)*
- [ ] **Atomic Redis updates:** the conversation no longer uses `LPUSH` + `EXPIRE` (the checkpointer writes it since Day 3), but the cart's `HINCRBY` + `EXPIRE` are still separate calls — batch them in a pipeline.
- [ ] **Finding the right memory:** Day 6 still sends the newest preferences, up to `MEMORY_LIMIT`. Newest is not the same as useful. That selection problem is later; this repo stops at the memory module.
