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

You need Python 3.11 or newer. Check with `python --version`. Memory 5 adds two packages: `langgraph-checkpoint-postgres` and `psycopg`.

## 3. Add your key, your two Redis URLs and your Postgres URL

```powershell
copy .env.example .env              # macOS/Linux: cp .env.example .env
```

Open `.env` and set the values. You can copy the first eight values from your Memory 4 `.env`. The last three lines are new in Memory 5. `DATABASE_URL` is your Postgres database: in a free Neon project, click **Connect** and copy the connection string (it ends with `?sslmode=require`).

```
OPENROUTER_API_KEY=your-key
REDIS_URL=rediss://default:...@....upstash.io:6379
CHECKPOINT_REDIS_URL=redis://default:...@...:port
CHECKPOINT_TTL_MINUTES=10080

MEMORY_STRATEGY=summary
MAX_CONTEXT_TOKENS=1500
SUMMARY_AFTER=12
KEEP_LAST=6

DATABASE_URL=postgresql://<user>:<password>@<host>/<database>?sslmode=require
CHECKPOINT_BACKEND=redis
MEMORY_LIMIT=20
```

## 4. Check the setup

```powershell
python check_setup.py
python -m memory3.check_redis
python -m memory5.check_postgres
```

`check_setup.py` shows three OK lines and a fourth, `Checkpointer: RedisSaver`. After the topic 2 push, the fourth line checks Postgres instead. `check_redis` shows ping, version 8.x, JSON OK and Search OK. `check_postgres` shows the Postgres version and the tables that exist so far: `(none yet)` on a new database.

## 5. Memory 5 commands, in the order of the build guide

Run `git pull` after each topic first.

Topic 1, Postgres next to Redis:

```powershell
python -m memory5.check_postgres
```

Topic 2, the pool in `db.py`:

```powershell
python -m assistant.db
```

It prints the Postgres version, the product count and one product. The products table is created by `memory5.seed` in topic 3, so on a new database run this again after `seed`.

Topic 3, the store:

```powershell
python -m memory5.seed
python -m memory5.check_postgres
python -m assistant.store
python -m assistant.memories
```

`seed` creates the tables, loads the 12 products and creates the store's table. It is safe to run again.

Topic 4, writing and reading memories:

```powershell
python -m assistant.graph
```

Then start the app (steps 6 and 7) and sign in as `asha@example.com`. Send "My son Aarav is 5 and wears 5-6Y. Keep each item under 1,500.", open a **new chat**, send "Show me sweaters for Aarav.", and run:

```powershell
python -m memory5.show_memories user_42
```

Topic 5, rules that keep memory safe: in the same chat send "I also need a jacket for my niece. She is 3-4Y." and then "Sorry, Aarav is 6-7Y now.", and run `show_memories` again. Aarav has one row with 6-7Y, and there is no row for the niece.

Topic 6, the catalogue and orders:

```powershell
python -m assistant.tools
psql "<your DATABASE_URL>" -f memory5/explore.sql
```

No `psql`? Paste the queries from `memory5/explore.sql` into the Neon SQL Editor.

Topic 7, checkpoints in Postgres: set `CHECKPOINT_BACKEND=postgres` in `.env`, restart both copies, send one message in a new chat, and run:

```powershell
python -m memory5.check_postgres
```

Four `checkpoint` tables are new. Set `CHECKPOINT_BACKEND=redis` again afterwards and restart the copies.

Stretch: `python -m memory5.background_memories <thread_id> user_42` writes memories after a chat, not during it.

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

## Look inside Postgres

In the Neon console, open your project: **Tables** shows `products`, `orders`, `order_items` and `store`, and the **SQL Editor** runs any query from `memory5/explore.sql`. For example, the sizes saved for Asha's children:

```sql
SELECT key AS child, value ->> 'size' AS size FROM store WHERE prefix = 'user_42.children';
```

## Every new terminal

Activate the venv again before running anything:

```powershell
.\.venv\Scripts\Activate.ps1        # macOS/Linux: source .venv/bin/activate
```
