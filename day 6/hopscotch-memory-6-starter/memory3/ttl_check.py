"""Check that a thread's checkpoints expire. Run: python -m memory3.ttl_check <thread_id>

Lists the Redis keys the checkpointer wrote for this thread and how many seconds
each has left. With CHECKPOINT_TTL_MINUTES=10080 (7 days), each shows about
604800 seconds. -1 would mean the key never expires.
"""

import os
import sys

import redis
from dotenv import load_dotenv

load_dotenv()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python -m memory3.ttl_check <thread_id>")
    thread_id = sys.argv[1]
    r = redis.Redis.from_url(os.environ["CHECKPOINT_REDIS_URL"], decode_responses=True)
    keys = sorted(r.scan_iter(match=f"*{thread_id}*", count=500))
    if not keys:
        raise SystemExit("No keys found for this thread. Is CHECKPOINT_REDIS_URL set, and was the thread used?")
    for key in keys[:15]:
        print(f"{r.ttl(key):>8} s  {key}")
    if len(keys) > 15:
        print(f"... and {len(keys) - 15} more keys")
