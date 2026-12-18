# Commands

Run everything from the project folder. Commands are for Windows PowerShell. The macOS and Linux versions follow each `#`.

## 1. Create and activate the venv

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # macOS/Linux: source .venv/bin/activate
```

If PowerShell blocks the activate script, run this once, then activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## 2. Install requirements

```powershell
pip install -r requirements.txt
```

You need Python 3.11 or newer. Check with `python --version`.

## 3. Add your key, your two Redis URLs and the Memory 4 settings

```powershell
copy .env.example .env              # macOS/Linux: cp .env.example .env
```

Open `.env` and set the values. You can copy the first four values from your Memory 3 `.env`. `CHECKPOINT_REDIS_URL` is your Redis Cloud database. The last four lines are new in Memory 4.

```
OPENROUTER_API_KEY=your-key
REDIS_URL=rediss://default:...@....upstash.io:6379
CHECKPOINT_REDIS_URL=redis://default:...@...:port
CHECKPOINT_TTL_MINUTES=10080

MEMORY_STRATEGY=summary
MAX_CONTEXT_TOKENS=1500
SUMMARY_AFTER=12
KEEP_LAST=6
```

## 4. Check the setup

```powershell
python check_setup.py
python -m memory3.check_redis
```

`check_setup.py` shows three OK lines and a fourth, `Checkpointer: RedisSaver`. `check_redis` shows ping, version 8.x, JSON OK and Search OK.

## 5. Memory 4 commands, in the order of the build guide

Set `MEMORY_STRATEGY` in `.env` before each run, as the build guide does. Run `git pull` after each topic first.

Topic 1, with `MEMORY_STRATEGY=none`:

```powershell
python -m memory4.measure none
```

Topic 2, with `MEMORY_STRATEGY=trim`:

```powershell
python -m memory4.measure none trim
```

Topic 4 (optional check that the graph still answers):

```powershell
python -m assistant.graph
```

Topic 5, with `MEMORY_STRATEGY=summary` (all three strategies, about 80 model calls):

```powershell
python -m memory4.measure
```

Then start the app (steps 6 and 7), chat for more than 8 turns, copy the thread ID from the **Inside memory** panel, and run:

```powershell
python -m memory4.show_summary <thread_id>
```

## 6. Start two copies of the app

Open two terminals, activate the venv in each, and run one command in each:

```powershell
python api.py 8001
```

```powershell
python api.py 8002
```

Each terminal is a separate running copy, with its own process ID.

## 7. Open the demo

Open a third terminal, activate the venv, and run:

```powershell
streamlit run app.py
```

The demo opens at http://localhost:8501.

Press Ctrl+C in any terminal to stop that program.

## 8. Simulate a sale-day surge

With both copies running:

```powershell
python surge.py 10
```

## Look inside Redis

On Upstash, open your database and then the Data Browser to see `hopscotch:cart:user_42`, `hopscotch:user:user_42:threads` and `hopscotch:token:...`. The conversation is in Redis Cloud: open the database in Redis Insight to see keys such as `checkpoint:thread_1a2b3c4d:__empty__:...` and `checkpoint_latest:thread_1a2b3c4d:__empty__`.

## Every new terminal

Activate the venv again before running anything:

```powershell
.\.venv\Scripts\Activate.ps1        # macOS/Linux: source .venv/bin/activate
```
