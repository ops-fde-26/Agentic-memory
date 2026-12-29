"""Check the Redis Cloud database for the checkpointer. Run: python -m memory3.check_redis

It prints four lines when the database is ready: ping, the Redis version, JSON OK
and Search OK. The checkpointer needs Redis 8, which includes JSON and Search.
"""

import os

import redis
from dotenv import load_dotenv

load_dotenv()
url = os.getenv("CHECKPOINT_REDIS_URL")
if not url:
    raise SystemExit("CHECKPOINT_REDIS_URL is missing in .env. Copy it from Redis Cloud: Connect > redis-cli, everything after -u.")

r = redis.Redis.from_url(url)
try:
    print("ping:", r.ping())
except Exception as e:
    raise SystemExit(f"Could not connect ({type(e).__name__}). Check the URL. Use rediss:// only if the database has SSL turned on.")

version = r.info("server")["redis_version"]
print("version:", version)

try:
    r.execute_command("JSON.SET", "memory3:check", "$", '{"ok": 1}')
    print("JSON: OK")
    r.execute_command("FT._LIST")
    print("Search: OK")
except redis.ResponseError:
    raise SystemExit(f"JSON or Search is missing (Redis {version}). Recreate the database with the newest version (Redis 8).")
finally:
    r.delete("memory3:check")

print("\nReady for the checkpointer.")
