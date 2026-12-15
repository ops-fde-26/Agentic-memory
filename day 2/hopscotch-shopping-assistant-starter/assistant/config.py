"""Shared configuration for every running copy of the assistant.

This module loads the environment from ``.env``, creates the language model and
the single Redis connection pool, and defines the expiry times and the history
window. Every other module imports these objects from here, so each copy of the
app opens exactly one Redis pool and one model client when it starts.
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
WINDOW = 20                          # Messages sent to the model each turn (keep it even).
