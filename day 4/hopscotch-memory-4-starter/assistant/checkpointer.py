"""The checkpointer: where LangGraph saves each thread's state (Memory 3).

In Memory 2 we saved the conversation ourselves, with ``save_memory`` and
``load_memory`` around the agent loop. A checkpointer does that job for us: after
every step of the graph it saves the whole state under the chat's ``thread_id``,
and at the start of the next call it loads it back.

Hopscotch uses ``RedisSaver`` on a Redis Cloud database (Redis 8), so the state
survives a restart and every copy of the app sees the same threads. Other
backends, such as ``InMemorySaver``, ``SqliteSaver`` and ``PostgresSaver``, plug
in the same way: only this function changes.
"""

from langgraph.checkpoint.redis import RedisSaver

from assistant.config import CHECKPOINT_REDIS_URL, CHECKPOINT_TTL_MINUTES


def make_checkpointer():
    """Create the RedisSaver for the Redis Cloud database in ``.env``.

    Returns:
        A ready-to-use checkpointer, to pass to ``graph.compile(checkpointer=...)``.
    """
    saver = RedisSaver(
        redis_url=CHECKPOINT_REDIS_URL,
        # Expire idle threads by themselves, like Memory 2's 7-day rule.
        # The unit is MINUTES. refresh_on_read restarts the clock whenever a thread is used.
        ttl={"default_ttl": CHECKPOINT_TTL_MINUTES, "refresh_on_read": True},
    )
    # Creates the search indexes the saver needs. Safe to call on every start.
    saver.setup()
    return saver
