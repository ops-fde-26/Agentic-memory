"""Sign-in tokens stored in Redis (session step 1).

A sign-in creates a random token and stores the user ID under it in Redis with
a one-hour expiry. Because the token lives in Redis and not in the memory of
one process, any running copy of the app can check it.

Redis key: ``hopscotch:token:{token}`` (string) -> user ID.
"""

import secrets

from assistant.config import TOKEN_TTL_SECONDS, redis_client
from assistant.data import USERS


def token_key(token: str) -> str:
    """Build the Redis key that stores a sign-in token.

    Args:
        token: The token returned by ``login``.

    Returns:
        The key ``hopscotch:token:{token}``.
    """
    return f"hopscotch:token:{token}"


def login(email: str) -> str | None:
    """Sign a customer in and create a new token.

    Demo only: a real sign-in would also check a password or a one-time code.

    Args:
        email: The customer's email address. Case and surrounding spaces are ignored.

    Returns:
        A new token valid for ``TOKEN_TTL_SECONDS``, or ``None`` if no account
        has this email.
    """
    # Look the customer up; an unknown email gets no token.
    user = USERS.get(email.strip().lower())
    if user is None:
        return None

    # 24 random bytes, URL-safe: long and random, so nobody can guess it.
    token = secrets.token_urlsafe(24)

    # Stored in Redis, not in this process, so every copy can check it.
    # ex= makes Redis delete the key by itself when the sign-in expires.
    redis_client.set(token_key(token), user["user_id"], ex=TOKEN_TTL_SECONDS)
    return token


def resolve_token(token: str) -> str | None:
    """Return the user ID that a token belongs to.

    Args:
        token: The token sent by the client in the ``Authorization`` header.

    Returns:
        The user ID, or ``None`` if the token is unknown or has expired.
    """
    # An expired token has already been deleted by Redis, so GET returns None.
    return redis_client.get(token_key(token))


# ---------------------------------------------------------------------------
# Self-test: python -m assistant.auth
# Expected: a token, user_42, about 3600 seconds left, then None twice.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    token = login("asha@example.com")
    print("token:", token)
    print("user:", resolve_token(token))
    print("expires in seconds:", redis_client.ttl(token_key(token)))
    print("unknown token:", resolve_token("made-up-token"))
    print("unknown email:", login("nobody@example.com"))
