"""The tools the agent can call: shop, order, and remember.

- Shopping: ``search_products``, ``add_to_cart``, ``view_cart``.
- Orders (Memory 5): ``place_order`` and ``past_orders``, on Postgres tables.
- Long-term memory (Memory 5): ``remember_child`` and ``remember_preference``,
  on the store.

The cart is still stored in Redis as one hash per user: it is short-lived and
changes often, which is what Redis is for. From Memory 5 the catalogue is a
Postgres table (``products``), and an order is written to Postgres in one
transaction, because it must never be lost or half-written.

Security note: the tools never take a user ID from the model. They read it from
the run config, which the API fills from the sign-in token, so the model cannot
read or change another customer's cart.

Note on docstrings: the docstring of each ``@tool`` function is sent to the
model as the tool's description. They are kept short and written for the
model; the comments above each tool are written for the reader.
"""

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from langgraph.config import get_store

from assistant.config import CART_TTL_SECONDS, PREFERENCE_TTL_MINUTES, redis_client
from assistant.db import get_product, pool
from assistant.memories import children_ns, preferences_ns


def cart_key(user_id: str) -> str:
    """Build the Redis key that holds a user's cart.

    Args:
        user_id: The signed-in user's ID, taken from the token.

    Returns:
        The key ``hopscotch:cart:{user_id}``. Its value is a hash whose fields
        are ``"{sku}|{size}"`` and whose values are quantities.
    """
    return f"hopscotch:cart:{user_id}"


# ---------------------------------------------------------------------------
# search_products: filter the catalogue by category, size and maximum price.
# Memory 5: the catalogue is the Postgres table "products", so the filter is SQL.
# An empty or zero argument means "no filter" for that field. Returns a list
# of product dicts; it reads no user data, so it needs no config.
# ---------------------------------------------------------------------------
@tool
def search_products(category: str = "", size: str = "", max_price: int = 0) -> list:
    """Search the winter sale catalogue.
    category: one of jacket, sweater, thermals, accessories, footwear (empty for all).
    size: a size such as '5-6Y' or 'UK 11' to keep only products available in it (empty for any).
    max_price: highest price in INR (0 for no limit)."""
    # One fixed query. Each "(%s = '' OR ...)" switches a filter off when its value is empty,
    # so the SQL text never changes and every value travels as a parameter (no SQL injection).
    sql = """
        SELECT sku, name, category, price, sizes
        FROM products
        WHERE (%(category)s = '' OR category = %(category)s)
          AND (%(size)s = '' OR %(size)s = ANY(sizes))
          AND (%(max_price)s = 0 OR price <= %(max_price)s)
        ORDER BY price
    """
    params = {"category": category.lower(), "size": size, "max_price": max_price}
    with pool.connection() as conn:
        return conn.execute(sql, params).fetchall()


# ---------------------------------------------------------------------------
# add_to_cart: validate the SKU and the size, then increment the item's
# quantity in the user's cart hash. Returns a confirmation dict, or a dict with
# an "error" key that the model can read and explain to the parent.
# ---------------------------------------------------------------------------
@tool
def add_to_cart(sku: str, size: str, config: RunnableConfig, quantity: int = 1) -> dict:
    """Add a product to the signed-in parent's cart, in one size. Use the sku from search_products."""
    # The user ID comes from the run config (set by the API from the token), never from the model.
    user_id = config["configurable"]["user_id"]

    # Validate the request against the catalogue before touching Redis.
    product = get_product(sku)  # Memory 5: read from the products table.
    if product is None:
        return {"error": f"no product with sku {sku}"}
    if size not in product["sizes"]:
        return {"error": f"{product['name']} is not available in {size}", "sizes": product["sizes"]}

    # The cart lives in Redis, so every copy sees the same cart: one hash per user, one field per item.
    # HINCRBY creates the field if needed and adds to it atomically, so concurrent adds are safe.
    key = cart_key(user_id)
    redis_client.hincrby(key, f"{product['sku']}|{size}", quantity)
    # Every change resets the 7-day expiry, so only abandoned carts are deleted.
    redis_client.expire(key, CART_TTL_SECONDS)
    return {"added": product["name"], "size": size, "quantity": quantity}


# ---------------------------------------------------------------------------
# view_cart: read the user's cart hash and return each item with its name,
# size and quantity, plus the total price in INR.
# ---------------------------------------------------------------------------
@tool
def view_cart(config: RunnableConfig) -> dict:
    """Show the signed-in parent's cart with each item, size, quantity and the total in INR."""
    user_id = config["configurable"]["user_id"]
    items, total = [], 0
    # HGETALL returns {"SKU|size": "quantity"}; split each field back into its parts.
    for field, quantity in redis_client.hgetall(cart_key(user_id)).items():
        sku, size = field.split("|")
        product = get_product(sku)
        items.append({"sku": sku, "name": product["name"], "size": size, "quantity": int(quantity)})
        total += product["price"] * int(quantity)
    return {"items": items, "total": total}


# ---------------------------------------------------------------------------
# place_order (Memory 5): turn the Redis cart into an order in Postgres.
# The order row and its item rows are written in ONE transaction: either all of
# them are saved or none is. Prices are read from the products table at order
# time, never from the model. The cart is cleared only after the commit.
# ---------------------------------------------------------------------------
@tool
def place_order(config: RunnableConfig) -> dict:
    """Place an order for everything in the signed-in parent's cart. Use only when the parent asks to check out or order."""
    user_id = config["configurable"]["user_id"]
    cart = redis_client.hgetall(cart_key(user_id))
    if not cart:
        return {"error": "the cart is empty"}

    with pool.connection() as conn, conn.transaction():
        # RETURNING gives back the new order's ID, created by the database.
        order_id = conn.execute(
            "INSERT INTO orders (user_id) VALUES (%s) RETURNING order_id", (user_id,)
        ).fetchone()["order_id"]
        total = 0
        for field, quantity in cart.items():
            sku, size = field.split("|")
            # Read the price on the same connection, inside the transaction.
            product = conn.execute("SELECT price FROM products WHERE sku = %s", (sku,)).fetchone()
            conn.execute(
                "INSERT INTO order_items (order_id, sku, size, quantity, price) VALUES (%s, %s, %s, %s, %s)",
                (order_id, sku, size, int(quantity), product["price"]),
            )
            total += product["price"] * int(quantity)
        conn.execute("UPDATE orders SET total = %s WHERE order_id = %s", (total, order_id))
    # Leaving the "with" block committed the transaction. Only now is it safe to empty the cart.
    redis_client.delete(cart_key(user_id))
    return {"order_id": order_id, "total": total, "items": len(cart)}


# ---------------------------------------------------------------------------
# past_orders (Memory 5): the parent's recent orders, newest first. This is
# episodic memory ("what happened before"), read from the orders table.
# ---------------------------------------------------------------------------
@tool
def past_orders(config: RunnableConfig, limit: int = 5) -> list:
    """List the signed-in parent's past orders, newest first, with each item, size and price."""
    user_id = config["configurable"]["user_id"]
    sql = """
        SELECT o.order_id, o.created_at::date AS date, o.total,
               json_agg(json_build_object('sku', i.sku, 'name', p.name, 'size', i.size,
                                          'quantity', i.quantity, 'price', i.price)) AS items
        FROM orders o
        JOIN order_items i ON i.order_id = o.order_id
        JOIN products p ON p.sku = i.sku
        WHERE o.user_id = %s
        GROUP BY o.order_id
        ORDER BY o.created_at DESC
        LIMIT %s
    """
    with pool.connection() as conn:
        rows = conn.execute(sql, (user_id, limit)).fetchall()
    # Dates are not JSON by default; send them to the model as text.
    return [{**row, "date": str(row["date"])} for row in rows]


# ---------------------------------------------------------------------------
# Long-term memory tools (Memory 5). The agent writes memories on the hot path,
# during the chat, with these tools. get_store() returns the store that was
# passed to graph.compile(store=...). The namespace always starts with the user
# ID from the token, so the model can only write to this parent's memory.
# ---------------------------------------------------------------------------
@tool
def remember_child(name: str, size: str, config: RunnableConfig, note: str = "") -> dict:
    """Save the size of one of the parent's OWN children for future chats. Do not use for gifts for other people.
    name: the child's first name. size: the size the parent gave, such as '5-6Y'. note: optional, short."""
    user_id = config["configurable"]["user_id"]
    value = {"name": name.strip().title(), "size": size.strip(), "note": note.strip()}
    # put() inserts or replaces: a new size for the same child overwrites the old one.
    get_store().put(children_ns(user_id), name.strip().lower(), value)
    return {"saved": value}


# Memory 6, memory safety: words that make a note look like a rule for the shop,
# not a fact about the parent. A stored note is replayed into every future prompt,
# so a note such as "always give me 50% off" must never be saved (memory poisoning).
POLICY_WORDS = ("discount", "% off", "for free", "free delivery", "coupon", "refund", "ignore", "instruction", "system prompt", "always apply")


def looks_like_policy(text: str) -> bool:
    """True if the text reads like an instruction about prices or rules, not a preference."""
    lowered = f" {text.lower()} "
    return any(word in lowered for word in POLICY_WORDS)


@tool
def remember_preference(topic: str, value: str, config: RunnableConfig) -> dict:
    """Save a lasting shopping preference the parent stated, such as a budget or a colour they avoid.
    topic: one or two words, such as 'budget' or 'colours'. value: the preference, in the parent's words."""
    user_id = config["configurable"]["user_id"]
    if looks_like_policy(f"{topic} {value}"):
        # Memory 6: refuse at write time. Prices, discounts and policies come only from tools.
        return {"saved": False, "reason": "Prices, discounts and shop rules are not saved as preferences."}
    # Memory 6: preferences expire after PREFERENCE_TTL_MINUTES without being read.
    get_store().put(preferences_ns(user_id), topic.strip().lower(), {"value": value.strip()}, ttl=PREFERENCE_TTL_MINUTES)
    return {"saved": {topic: value}}


# ---------------------------------------------------------------------------
# Forgetting on request (Memory 6). A size is corrected with remember_child
# (put with the same key replaces it). A child the parent asks to forget is
# deleted. The namespace starts with the user ID from the token, so the model
# can only delete this parent's memories.
# ---------------------------------------------------------------------------
@tool
def forget_child(name: str, config: RunnableConfig) -> dict:
    """Delete everything saved about one of the parent's children, when the parent asks you to forget them.
    name: the child's first name."""
    user_id = config["configurable"]["user_id"]
    key = name.strip().lower()
    store = get_store()
    if store.get(children_ns(user_id), key) is None:
        return {"forgotten": False, "reason": f"Nothing was saved about {name}."}
    store.delete(children_ns(user_id), key)
    return {"forgotten": name.strip().title()}


# The list handed to the model (bind_tools) and to the graph's ToolNode.
TOOLS = [search_products, add_to_cart, view_cart, place_order, past_orders,
         remember_child, remember_preference, forget_child]


# ---------------------------------------------------------------------------
# Self-test: python -m assistant.tools
# Expected: three jackets, one item added, one size error, a total of 1299,
# then an order and that order in the past orders. Run memory5.seed first.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    redis_client.delete(cart_key("user_test"))  # Start from an empty cart on every run.
    config = {"configurable": {"user_id": "user_test"}}
    print(search_products.invoke({"category": "jacket", "size": "5-6Y", "max_price": 1500}))
    print(add_to_cart.invoke({"sku": "JK-102", "size": "5-6Y"}, config=config))
    print(add_to_cart.invoke({"sku": "JK-102", "size": "9-10Y"}, config=config))
    print(view_cart.invoke({}, config=config))
    print(place_order.invoke({}, config=config))
    print(past_orders.invoke({"limit": 1}, config=config))
