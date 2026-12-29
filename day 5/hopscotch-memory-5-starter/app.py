# Streamlit demo front end for the Hopscotch shopping assistant.
#
# Run with: streamlit run app.py (after starting the copies on ports 8001 and 8002).
# Learners do not write this file.
#
# The browser keeps only the token and the open thread ID. Chat lists and the
# cart live in Redis, and each chat's state is saved by the graph's checkpointer. Requests are spread
# across the copies the way a load balancer would spread them.
#
# Note: header comments use "#" rather than a docstring, because Streamlit can
# render a bare string at the top of the script on the page.

import requests
import streamlit as st

# The backend copies, tried in turn for each request.
COPIES = ["http://127.0.0.1:8001", "http://127.0.0.1:8002"]

# The questions shown under "Try asking", in the order the demo uses them.
EXAMPLES = [
    "My son is 5 and wears 5-6Y. Keep each item under 1,500.",
    "Show me jackets.",
    "Add the second one.",
    "Any sweaters?",
    "What's in my cart?",
]

# ---------------------------------------------------------------------------
# Page setup and per-browser state
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Hopscotch Shopping Assistant", page_icon="🧥", layout="wide")
st.session_state.setdefault("requests_sent", 0)  # Round-robin counter across the copies.
st.session_state.setdefault("served", {})  # Which copy wrote each answer, for the labels only.


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def call(method: str, path: str, body: dict | None = None):
    """Send a request to the next copy, like a load balancer, skipping copies that are down.

    Args:
        method: The HTTP method, such as ``"GET"`` or ``"POST"``.
        path: The API path, such as ``"/chat"``.
        body: The JSON body, if any.

    Returns:
        The decoded JSON response. On an expired sign-in, an error or no copy
        running, it shows a message and stops the script instead of returning.
    """
    for _ in COPIES:
        # Pick the next copy in turn, so consecutive requests land on different copies.
        base = COPIES[st.session_state.requests_sent % len(COPIES)]
        st.session_state.requests_sent += 1
        try:
            headers = {"Authorization": f"Bearer {st.session_state.get('token', '')}"}
            r = requests.request(method, base + path, json=body, headers=headers, timeout=90)
        except requests.ConnectionError:
            continue  # This copy is down; try the next one.
        if r.status_code == 401:
            # The token expired in Redis: forget it and ask the user to sign in again.
            st.session_state.pop("token", None)
            st.error("Your sign-in expired. Please sign in again.")
            st.stop()
        if r.status_code != 200:
            st.error(f"{base} answered {r.status_code}. Check that copy's terminal; it is often a Redis problem.")
            st.stop()
        return r.json()
    st.error("No copy is running. Start one with: python api.py 8001")
    st.stop()


def is_up(base: str) -> bool:
    """Return True if the copy at ``base`` answers its health check within two seconds."""
    try:
        return requests.get(base + "/health", timeout=2).ok
    except requests.RequestException:
        return False


def sign_in(email: str):
    """Sign in and remember the token and the chat that the backend opened."""
    result = call("POST", "/login", {"email": email})  # Every sign-in gets a new token.
    st.session_state.update(email=email, token=result["token"], thread_id=result["thread_id"])


def ask(text: str):
    """Button callback: queue an example question to be sent on this run."""
    st.session_state.question = text


def open_chat(thread_id: str):
    """Button callback: switch the screen to another of the user's chats."""
    st.session_state.thread_id = thread_id


# ---------- Sign in ----------
# Without a token, show only the sign-in form and stop.
if "token" not in st.session_state:
    st.title("🧥 Hopscotch winter sale")
    email = st.text_input("Email", value="asha@example.com")
    if st.button("Sign in", type="primary"):
        sign_in(email)
        st.rerun()
    st.caption("Sample accounts: asha@example.com, ravi@example.com, meera@example.com")
    st.stop()

# ---------- Send a message, typed or clicked ----------
# A typed message takes priority; otherwise use a clicked example, if any.
question = st.chat_input("Tell me your child's size and budget, then ask for jackets, sweaters, boots...")
question = question or st.session_state.pop("question", None)
if question:
    reply = call("POST", "/chat", {"thread_id": st.session_state.thread_id, "message": question})
    st.session_state.served[reply["answer"]] = reply["served_by"]

# Load everything the screen shows. These two requests may land on different copies.
screen = call("GET", f"/history/{st.session_state.thread_id}")
chats = call("GET", "/threads")["threads"]

# ---------- Left: account, chats, example questions ----------
with st.sidebar:
    st.header("🧥 Hopscotch")
    st.write(f"Signed in as {st.session_state.email}")
    if st.button("Sign out", width="stretch"):
        for key in ("token", "thread_id"):  # The browser forgets everything; Redis keeps the chats and cart.
            st.session_state.pop(key)
        st.rerun()

    st.subheader("Your chats")
    if st.button("➕ New chat", width="stretch"):
        st.session_state.thread_id = call("POST", "/threads")["thread_id"]
        st.rerun()
    # One button per chat; the open chat is highlighted.
    for chat in chats:
        is_open = chat["thread_id"] == st.session_state.thread_id
        st.button(chat["title"], key=chat["thread_id"], width="stretch", type="primary" if is_open else "secondary",
                  on_click=open_chat, args=(chat["thread_id"],))

    st.subheader("Try asking")
    for text in EXAMPLES:
        st.button(text, width="stretch", type="tertiary", on_click=ask, args=(text,))

# ---------- Middle: the chat. Right: what is behind it ----------
chat_col, info_col = st.columns([3, 2], gap="large")

# The conversation, with a label under each answer naming the copy that wrote it.
with chat_col, st.container(height=520, border=True):
    for message in screen["messages"]:
        role = "user" if message["role"] == "human" else "assistant"
        with st.chat_message(role, avatar="🙂" if role == "user" else "🛍️"):
            st.markdown(message["content"])
            if message["content"] in st.session_state.served:
                st.caption(f":gray-badge[answered by {st.session_state.served[message['content']]}]")

with info_col:
    # The cart, read from Redis by whichever copy answered.
    with st.container(border=True):
        st.markdown("**🛒 Cart**")
        for item in screen["cart"]["items"]:
            st.write(f"{item['quantity']} x {item['name']} ({item['size']})")
        st.markdown(f"**Total: INR {screen['cart']['total']:,}**")

    # Which backend copies are currently up.
    with st.container(border=True):
        st.markdown("**Backend copies**")
        for base in COPIES:
            st.markdown(f"{':green-badge[up]' if is_up(base) else ':red-badge[down]'} `{base}`")

    # What the checkpointer holds for this chat, and the Redis keys that Memory 2 still uses.
    with st.container(border=True):
        mem = screen["memory"]
        st.markdown("**Inside memory**")
        a, b, c = st.columns(3)
        a.metric("Saved", mem["saved"], help="Messages the checkpointer holds for this chat, tool messages included.")
        b.metric("Checkpoints", mem["checkpoints"], help="Snapshots saved for this chat, one per graph step.")
        c.metric("Chats", mem["threads"], help="Chats this user has.")
        st.markdown(f"Context strategy: `{mem['strategy']}`")
        if mem["summary"]:
            with st.expander("Running summary (replaces the deleted messages)"):
                st.markdown(mem["summary"])
        st.markdown(f"Thread `{mem['thread_id']}`, "
                    f"{mem['tool_messages']} tool messages saved, idle threads expire after {mem['ttl_minutes']} min")
        st.markdown(f"Token `{st.session_state.token[:8]}...` belongs to `{mem['user_id']}`")
        st.markdown(f"Chat list `{mem['threads_key']}`")
        st.markdown(f"Cart `{mem['cart_key']}`")
        st.caption(f"This screen was loaded from {screen['served_by']}.")
