"""Shared configuration for every running copy of the assistant.

This module loads the environment from ``.env``, creates the language model and
the single Redis connection pool, and defines the expiry times, the
checkpointer settings and (Memory 5) the Postgres URL. Every other module imports these
objects from here, so each copy of the app opens exactly one Redis pool, one
Postgres pool (``db.py``) and one model client when it starts.
"""

import os

import dotenv
from langchain_openai import ChatOpenAI
from redis import Redis

# Read OPENROUTER_API_KEY and REDIS_URL from the .env file in the project folder.
dotenv.load_dotenv()

# ---------------------------------------------------------------------------
# Credentials
# ---------------------------------------------------------------------------
# Memory 1 used OPEN_ROUTER_API_KEY and LangGraph 4 used OPENROUTER_API_KEY.
# Either name is accepted so learners can reuse an existing .env file.
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPEN_ROUTER_API_KEY")
REDIS_URL = os.getenv("REDIS_URL")

# Fail fast with a clear message instead of a stack trace deep inside a request.
if not OPENROUTER_API_KEY:
    raise SystemExit("OPENROUTER_API_KEY is missing: copy .env.example to .env and add your key.")
if not REDIS_URL:
    raise SystemExit("REDIS_URL is missing: add the Redis URL you used in Memory 1 to .env.")

# ---------------------------------------------------------------------------
# Language model
# ---------------------------------------------------------------------------
# The same model and OpenRouter setup as LangGraph 4. temperature=0 keeps the
# answers repeatable, which makes the demo and the surge test predictable.
llm = ChatOpenAI(
    openai_api_key=OPENROUTER_API_KEY,
    openai_api_base="https://openrouter.ai/api/v1",
    model_name="openai/gpt-4o-mini-2024-07-18",
    temperature=0,
)

# ---------------------------------------------------------------------------
# Redis
# ---------------------------------------------------------------------------
# One connection pool per running copy, created once when the copy starts.
# decode_responses=True returns str instead of bytes, so values need no decoding.
redis_client = Redis.from_url(REDIS_URL, decode_responses=True)

# ---------------------------------------------------------------------------
# Limits
# ---------------------------------------------------------------------------
TOKEN_TTL_SECONDS = 60 * 60          # A sign-in lasts one hour.
CHAT_TTL_SECONDS = 7 * 24 * 60 * 60  # A chat nobody touches for 7 days is deleted.
CART_TTL_SECONDS = 7 * 24 * 60 * 60  # A cart nobody touches for 7 days is deleted.

# ---------------------------------------------------------------------------
# Checkpointer (Memory 3)
# ---------------------------------------------------------------------------
# The Redis 8 database for checkpoints (Redis Cloud free plan). Upstash cannot
# be used here: the checkpointer needs RedisJSON and RediSearch.
CHECKPOINT_REDIS_URL = os.getenv("CHECKPOINT_REDIS_URL")
if not CHECKPOINT_REDIS_URL and os.getenv("CHECKPOINT_BACKEND", "redis").strip().lower() == "redis":
    raise SystemExit("CHECKPOINT_REDIS_URL is missing: add your Redis Cloud URL to .env (see MEMORY3.md).")

# How long an idle thread is kept, in MINUTES (the checkpointer's unit).
# 10080 minutes = 7 days, the same rule as Memory 2's chats. Use 1440 (1 day) in class.
CHECKPOINT_TTL_MINUTES = int(os.getenv("CHECKPOINT_TTL_MINUTES", str(7 * 24 * 60)))

# ---------------------------------------------------------------------------
# Context control (Memory 4)
# ---------------------------------------------------------------------------
# How the agent keeps what it sends to the model small:
#   none      send the whole saved thread every turn (Memory 3 behaviour)
#   trim      send only the newest messages that fit MAX_CONTEXT_TOKENS
#   summary   trim, and also fold old messages into a running summary
MEMORY_STRATEGY = os.getenv("MEMORY_STRATEGY", "summary").strip().lower()
if MEMORY_STRATEGY not in ("none", "trim", "summary"):
    raise SystemExit("MEMORY_STRATEGY must be none, trim or summary.")

# The token budget for the messages sent to the model (the system prompt and the
# summary come on top). Counted approximately, about 4 characters per token.
MAX_CONTEXT_TOKENS = int(os.getenv("MAX_CONTEXT_TOKENS", "1500"))

# Summarise when the saved thread holds more than SUMMARY_AFTER messages.
# After summarising, about KEEP_LAST of the newest messages stay word for word.
SUMMARY_AFTER = int(os.getenv("SUMMARY_AFTER", "12"))
KEEP_LAST = int(os.getenv("KEEP_LAST", "6"))


# ---------------------------------------------------------------------------
# Postgres (Memory 5)
# ---------------------------------------------------------------------------
# The durable database: the catalogue, orders and long-term memory (the store).
# Redis stays the fast layer for recent chats; Postgres keeps what must last.
# Local:  postgresql://postgres:<password>@localhost:5432/hopscotch
# Neon:   postgresql://<user>:<password>@<host>.neon.tech/neondb?sslmode=require
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise SystemExit("DATABASE_URL is missing: add your Postgres URL to .env (see MEMORY5.md).")

# Where checkpoints are saved: redis (Memory 3, the default) or postgres (PostgresSaver).
# Only checkpointer.py reads this. The rest of the app does not change.
CHECKPOINT_BACKEND = os.getenv("CHECKPOINT_BACKEND", "redis").strip().lower()
if CHECKPOINT_BACKEND not in ("redis", "postgres"):
    raise SystemExit("CHECKPOINT_BACKEND must be redis or postgres.")

# How many long-term memories the agent reads into each prompt, at most.
MEMORY_LIMIT = int(os.getenv("MEMORY_LIMIT", "20"))


# ---------------------------------------------------------------------------
# Memory 6: forgetting
# ---------------------------------------------------------------------------
# How long a preference is kept without being read, in MINUTES (the store's unit).
# Children's sizes have no expiry: the parent corrects or deletes them instead.
# 259200 minutes = 180 days. Use 2 in class to watch one expire.
PREFERENCE_TTL_MINUTES = float(os.getenv("PREFERENCE_TTL_MINUTES", str(180 * 24 * 60)))
