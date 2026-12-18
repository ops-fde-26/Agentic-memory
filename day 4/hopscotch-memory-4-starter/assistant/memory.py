"""The list of a user's chats, stored in Redis (Memory 2, kept in Memory 3).

Memory 2 kept two kinds of memory here: each chat's messages (a Redis list) and
each user's list of chats (a Redis sorted set). From Memory 3 the checkpointer
saves the messages, so only the chat list remains in this file:

- Chat list: each user's chats, kept as a Redis sorted set scored by the time
  of the last message, so the most recent chat comes first.
  Key: ``hopscotch:user:{user_id}:threads`` (sorted set).

The key expires after ``CHAT_TTL_SECONDS`` without activity.
"""

import time

from assistant.config import CHAT_TTL_SECONDS, redis_client


# ---------------------------------------------------------------------------
# Chat list (Redis sorted set)
# ---------------------------------------------------------------------------
def threads_key(user_id: str) -> str:
    """Build the Redis key that holds a user's list of chats.

    Args:
        user_id: The signed-in user's ID.

    Returns:
        The key ``hopscotch:user:{user_id}:threads``.
    """
    return f"hopscotch:user:{user_id}:threads"


def touch_thread(user_id: str, thread_id: str) -> None:
    """Record activity on a chat so that it sorts as the most recent.

    Adds the chat if it is new, or updates its score if it already exists.

    Args:
        user_id: The signed-in user's ID.
        thread_id: The chat's ID.
    """
    # The score is the current time, so a higher score means a more recent chat.
    redis_client.zadd(threads_key(user_id), {thread_id: time.time()})
    redis_client.expire(threads_key(user_id), CHAT_TTL_SECONDS)


def list_threads(user_id: str) -> list[str]:
    """List a user's chats, most recent first.

    A new sign-in opens the first chat in this list.

    Args:
        user_id: The signed-in user's ID.

    Returns:
        The user's chat IDs ordered from the most to the least recent.
    """
    # ZREVRANGE 0 -1 returns every member, highest score (most recent) first.
    return redis_client.zrevrange(threads_key(user_id), 0, -1)


# ---------------------------------------------------------------------------
# Self-test: python -m assistant.memory
# Expected: two chats that swap places when the older one gets a new message.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    touch_thread("user_test", "thread_old")
    touch_thread("user_test", "thread_new")
    print("chats, most recent first:", list_threads("user_test"))
    touch_thread("user_test", "thread_old")  # A new message in the older chat moves it to the top.
    print("after a message in thread_old:", list_threads("user_test"))
    redis_client.delete(threads_key("user_test"))  # Remove the test data so the next run starts clean.
