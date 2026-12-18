"""Setup check. Run this first: python check_setup.py

It checks the four things the session needs, in order: the Python packages,
the Redis connection (Upstash), the language model and the checkpointer. It stops at the first failure
with a hint about what to fix.
"""

# Importing the config proves the packages are installed and .env has both values.
from assistant.config import llm, redis_client

print("1. Packages: OK")

# Redis: a PING round trip proves the URL, the password and the network all work.
try:
    redis_client.ping()
    print("2. Redis: OK")
except Exception as e:
    raise SystemExit(f"2. Redis: FAILED ({type(e).__name__}). Check REDIS_URL in .env. Upstash URLs start with rediss://")

# Model: one tiny call proves the OpenRouter key works.
try:
    reply = llm.invoke("Reply with the single word OK.")
    print("3. Model:", reply.content)
except Exception as e:
    raise SystemExit(f"3. Model: FAILED ({type(e).__name__}). Check OPENROUTER_API_KEY in .env.")

# Checkpointer (Memory 3): creating it connects to Redis Cloud and builds its indexes.
try:
    from assistant.checkpointer import make_checkpointer

    print("4. Checkpointer:", type(make_checkpointer()).__name__)
except SystemExit:
    raise
except Exception as e:
    raise SystemExit(f"4. Checkpointer: FAILED ({type(e).__name__}: {e}). Run python -m memory3.check_redis for details.")

print("\nAll set.")
