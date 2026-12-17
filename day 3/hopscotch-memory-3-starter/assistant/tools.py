"""The three tools the agent can call: search, add to cart and view cart.

The cart is stored in Redis as one hash per user, so every running copy of the
app sees the same cart. This file is the first example in the project of a
Redis key built per user.

Security note: the tools never take a user ID from the model. They read it from
the run config, which the API fills from the sign-in token, so the model cannot
read or change another customer's cart.

Note on docstrings: the docstring of each ``@tool`` function is sent to the
model as the tool's description. They are kept short and written for the
model; the comments above each tool are written for the reader.
"""

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool

from assistant.config import CART_TTL_SECONDS, redis_client
from assistant.data import PRODUCTS, PRODUCTS_BY_SKU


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
# An empty or zero argument means "no filter" for that field. Returns a list
# of product dicts; it reads no user data, so it needs no config.
# ---------------------------------------------------------------------------
@tool
def search_products(category: str = "", size: str = "", max_price: int = 0) -> list:
    """Search the winter sale catalogue.
    category: one of jacket, sweater, thermals, accessories, footwear (empty for all).
    size: a size such as '5-6Y' or 'UK 11' to keep only products available in it (empty for any).
    max_price: highest price in INR (0 for no limit)."""
    results = []
    for p in PRODUCTS:
        # Skip any product that fails one of the filters that were given.
        if category and p["category"] != category.lower():
            continue
        if size and size not in p["sizes"]:
            continue
        if max_price and p["price"] > max_price:
            continue
        results.append(p)
    return results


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
    product = PRODUCTS_BY_SKU.get(sku.upper())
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
        product = PRODUCTS_BY_SKU[sku]
        items.append({"sku": sku, "name": product["name"], "size": size, "quantity": int(quantity)})
        total += product["price"] * int(quantity)
    return {"items": items, "total": total}


# The list handed to the model (bind_tools) and to the graph's ToolNode.
TOOLS = [search_products, add_to_cart, view_cart]


# ---------------------------------------------------------------------------
# Self-test: python -m assistant.tools
# Expected: three jackets, one item added, one size error, and a total of 1299.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    redis_client.delete(cart_key("user_test"))  # Start from an empty cart on every run.
    config = {"configurable": {"user_id": "user_test"}}
    print(search_products.invoke({"category": "jacket", "size": "5-6Y", "max_price": 1500}))
    print(add_to_cart.invoke({"sku": "JK-102", "size": "5-6Y"}, config=config))
    print(add_to_cart.invoke({"sku": "JK-102", "size": "9-10Y"}, config=config))
    print(view_cart.invoke({}, config=config))
