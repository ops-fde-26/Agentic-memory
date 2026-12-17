# Project Status & Verification Log

[← Back to README](../README.md)

Last updated: **December 17, 2026**

---

## Summary

| Track | Status | Highlights |
| :--- | :--- | :--- |
| **Day 1 — Session Memory & Redis Basics** | Done & Verified | Notebooks run end-to-end against Upstash Redis; 12 original diagrams; walkthrough documented in [`docs/day1-session-memory.md`](day1-session-memory.md). |
| **Day 2 — Hopscotch Shopping Assistant** | Done & Verified | Full stateless multi-copy FastAPI + LangGraph + Redis + Streamlit app verified; 12 original diagrams; architecture & build guide in `docs/`; `surge.py 10` passed **10/10**. |
| **Day 3 — LangGraph Checkpoints (`RedisSaver`)** | Done | Starter in `day 3/hopscotch-memory-3-starter/` (venv `C:\Users\Owner\.venvs\hopscotch-day3`). Verified: `check_setup.py`, `memory3.check_redis` (Redis Cloud `8.8.0`, JSON + Search OK), `assistant.graph` (13 checkpoints), `seed_planted_bug` + `inspect_thread`, API `/login` `/threads` `/history` on `:8001`/`:8002` (foreign thread → 404), `replay_fork` (3 branches from step 0), `ttl_check` (~604,800 s, clock refreshed on read). All topics + wrap-up in [`docs/day3-checkpoints.md`](day3-checkpoints.md). |
| **Repository Documentation & Structure** | Done | Root `README.md` streamlined to an executive overview linking out to modular `docs/`; pushed to [`ops-fde-26/Agentic-memory`](https://github.com/ops-fde-26/Agentic-memory). |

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

## Local Environment Notes (Windows)

- **Day 2 venv path (`WinError 206` workaround):** `streamlit==1.67.0` contains deeply nested asset paths that exceed Windows' 260-char MAX_PATH limit when placed inside `day 2/hopscotch-shopping-assistant-starter/.venv`. The Day 2 venv lives at `C:\Users\Owner\.venvs\hopscotch-day2`.
- **UTF-8 console output:** Set `PYTHONUTF8=1` when running CLI scripts (`assistant.graph`, `surge.py`) on Windows so the `₹` rupee symbol prints without `cp1252` `UnicodeEncodeError`.
- **Secrets:** `.env` files remain local only and are excluded by `.gitignore`.

---

## Next Up (Roadmap)

- [ ] **Short- and long-term memory:** trim history lists, enforce token-based windows instead of message counts, and persist user facts (e.g., child's size) across chats.
- [ ] **Summarising:** condense older messages beyond the sliding window so earlier facts are not dropped.
- [ ] **Persistence:** replace hand-written memory nodes with managed persistence/checkpointers and retain tool-call context.
- [ ] **Atomic Redis updates:** batch `LPUSH` + `EXPIRE` inside a Redis pipeline/transaction for concurrent requests on the same thread.
