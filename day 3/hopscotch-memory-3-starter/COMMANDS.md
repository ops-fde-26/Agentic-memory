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

## 3. Add your key and your two Redis URLs

```powershell
copy .env.example .env              # macOS/Linux: cp .env.example .env
```

Open `.env` and set the values. You can copy `OPENROUTER_API_KEY` and `REDIS_URL` from your Memory 2 `.env`. `CHECKPOINT_REDIS_URL` is your Redis Cloud database (see README.md).

```
OPENROUTER_API_KEY=your-key
REDIS_URL=rediss://default:...@....upstash.io:6379
CHECKPOINT_REDIS_URL=redis://default:...@...:port
CHECKPOINT_TTL_MINUTES=10080
```

## 4. Check the setup

```powershell
python check_setup.py
python -m memory3.check_redis
```

`check_setup.py` shows three OK lines at the start of class, and four (the 4th is `RedisSaver`) once topic 5 is pushed. `check_redis` shows ping, version 8.x, JSON OK and Search OK.

## 5. Start two copies of the app

Open two terminals, activate the venv in each, and run one command in each:

```powershell
python api.py 8001
```

```powershell
python api.py 8002
```

Each terminal is a separate running copy, with its own process ID.

## 6. Open the demo

Open a third terminal, activate the venv, and run:

```powershell
streamlit run app.py
```

The demo opens at http://localhost:8501.

Press Ctrl+C in any terminal to stop that program.

## 7. Simulate a sale-day surge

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
