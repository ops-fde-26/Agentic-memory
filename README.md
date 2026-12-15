# Agentic-memory
This repo will showcase different solution we can use for assigning and managing Agentic workflow memory solutions

## Concepts we learned

1. An LLM is stateless. It only reads the messages that arrive in the current call, so the app stores the conversation and sends the whole list again.
2. That list grows by two messages every turn, the reply and then the next question. In one process it sits in a dictionary, one list per customer: `chat_history[user_id]`.
3. One running copy cannot take sale-day traffic. Scaling out means many identical instances behind a load balancer. A customer is not tied to one copy.
4. Each instance has its own dictionary. Asha's next message can land on a copy that has never seen her. A sticky session hides that split. It does not remove it.
5. The user ID names the customer and never changes. The token proves who is asking and is new at every sign-in. The thread ID names one conversation.
6. Redis is the shared store: one key, one list, reachable by every copy. A message is a Python object, so it is saved as JSON. `LPUSH` puts the newest item at the head, so the list is reversed before the model reads it.

## What to use in production

Store the conversation in **Redis**, not in the process. Every copy uses the same `REDIS_URL`. The servers stay stateless, so any instance can answer.

Prove the caller with the token, then save the list under the **user ID and the thread ID together**.

```text
token_abc → user_42
chat:user_42:thread_7:messages → [human, ai, human, ai]
```

Write JSON in and read JSON out. `LPUSH` keeps the newest messages at the front (so the latest `N` are always positions `0` to `N-1`), then `reverse()` puts them in chronological order before the model call. Do not mix `LPUSH` and `RPUSH` on the same key.

Some Points to be kept in mind before planning to work with memory 
1. LLMs are stateless - they are token generation machine and dont have memory.
2. Why we cannot use conversation history as list? - Answer  - Memory is a list the app resends everytime , and it used to be list of dictonaryies ( why dictonary - beacuse it got different type of roles , ai message, human messanges, system messages)

<img src="images/fig-memory.png" alt="Memory is a list the app sends again" width="1120" style="max-width:100%;height:auto">

Conversation memory is the list of earlier messages that the application stores and sends again with every model call. The model reads only what arrives in that call. The list grows by two messages every turn: the assistant reply, then the next human message. One list per customer, inside `app.py`.

```python
chat_history = {}
history = chat_history[user_id]
```

## Session 1

Day 1 keeps `chat_history` inside one running copy of `app.py`. That is the notebook in `day 1/memory-1-session-1`. One copy is enough for the demo. It is not enough when thousands of customers chat at the same time.

### One process cannot take sale day

<img src="images/fig-scale.png" alt="One process cannot take sale day" width="1120" style="max-width:100%;height:auto">

On a sale day, Asha, Ravi, Meera, Kabir, and thousands more all hit the same process. That one copy only serves so many requests at once. The rest wait, then time out. If it crashes, every customer loses the chat. Shipping new code means stopping it, so a release is downtime.

The response is **scaling out**: many identical copies, called instances. Load balancing and autoscaling add those copies and send requests to them.

- **Traffic** is shared across the copies.
- **One failure stays local.** The other instances keep answering.
- **A release moves one copy at a time**, so the shop stays up.

### Each instance keeps its own dictionary

<img src="images/fig-split.png" alt="Each instance keeps its own dictionary" width="1120" style="max-width:100%;height:auto">

Customers use one address. The load balancer sends each request to an instance, usually in turn or to the least busy one. A customer is not tied to a copy. Asha's next message can land on a different `app.py` from the one that answered her last message.

In the current code the dictionary is created inside the process:

```python
chat_history = {}
history = chat_history[user_id]
```

It is born when the process starts and dies when the process stops. Instance 1 has one dictionary. Instance 2 has another. No other copy can read it.

If "Hi, I'm Asha." was stored on instance 1 and the next turn is sent to instance 2, that copy answers "I have no record of that." A restart empties the dictionary. An instance removed after the sale takes its conversations with it.

### Pinning her to one copy still loses the chat

<img src="images/fig-store.png" alt="Sticky session beside one shared store" width="1120" style="max-width:100%;height:auto">

A **sticky session** always sends Asha back to the copy that holds her history. The other copies sit idle. That hides the split dictionary.

- The copy can crash, and her history goes with it.
- Every release restarts it, so the dictionary starts empty again.
- Quiet hours can remove it.
- Pinned customers overload one copy while the others never share the load.

The fix is **one shared store** that every copy reads and writes. For this session that store is Redis. The load balancer can still send any request to any instance, and Asha's list is there whichever instance answers. The servers stay **stateless**: copies can be added, removed, or restarted without losing a conversation. That is what the Redis notebook is for.

Two questions follow from the shared store.

1. **Where does the history live?** In Redis.
2. **What key finds Asha's history?** The store holds every customer's chats. The copy that receives her message has to name the key that loads her list. Part 2 answers that with a user ID, a token, and a thread ID.

## Part 2: Finding Asha's history

User ID, token, and thread ID each do a different job. The user ID names the customer. The token proves who is asking. The thread ID keeps one conversation apart from her others.

### The message does not name its list

<img src="images/fig-key.png" alt="The message does not name its list" width="1120" style="max-width:100%;height:auto">

"Show my cart" arrives at copy 2. The shared store holds Asha, Ravi, Meera, and thousands more. The message text does not say whose list to load.

Asha's account is created once. Her user ID is `user_42`. It never changes, so it is the natural key for her history:

```text
hopscotch:chat:user_42:messages
```

That key points at her message list: `human`, `ai`, `human`, `ai`.

### A user ID names her. A token proves it is her.

<img src="images/fig-proof.png" alt="A user ID names her. A token proves it is her." width="1120" style="max-width:100%;height:auto">

A request that only sends `{ "user_id": "user_42" }` looks the same whether Asha sent it or someone else did. Anyone can type any user ID. Those IDs appear in URLs, emails, and receipts. The server cannot tell Asha from an impostor.

She signs in with her username and password. After that succeeds, the shop gives her a token, `token_abc`. It is long and random, valid for a limited time, and cancelled when she signs out. Every later message carries it:

```text
Authorization: Bearer token_abc
```

The server looks the token up in a shared store of key-value pairs and gets her user ID back:

```text
token_abc → user_42
```

### Store the history under the user, not the token

<img src="images/fig-where.png" alt="Store the history under the user, not the token" width="1120" style="max-width:100%;height:auto">

A new sign-in creates a new token. On Monday the token is `token_abc` and the history under it has 6 messages. On Tuesday the token is `token_xyz`. A list stored under the token is empty, because the new token is a new key.

The user ID is the same on both days. A history stored under `user_42` is still those 6 messages.

```text
token → user_42 → her history
```

Prove with the token. Store by the user ID.

### One user, separate chats

<img src="images/fig-threads.png" alt="One user, separate chats" width="1120" style="max-width:100%;height:auto">

Asha can have two chats at once. One is a sneaker return. The other is a jacket size. One list under `user_42` would mix them.

A thread ID names one conversation. Combined with the user ID, it gives each chat its own history:

```text
chat:user_42:thread_7:messages    sneaker return
chat:user_42:thread_8:messages    jacket size
```

| ID | What it is for | Does it change? | In Asha's case |
| --- | --- | --- | --- |
| User ID | Names the customer | Never | `user_42` |
| Token | Proves the request comes from her | New at every sign-in | `token_abc` on Monday, `token_xyz` on Tuesday |
| Thread ID | Names one conversation | One per chat | `thread_7` sneaker return, `thread_8` jacket size |

The history is one chat of one user. The thread ID hangs off the user ID, and the token is only the proof that gets you to that user.

### Production use case

In production, store the conversation in **Redis**, not in the process. Prove the caller with the token, then save the list under the **user ID and the thread ID together**.

```text
token_abc → user_42
chat:user_42:thread_7:messages → [human, ai, human, ai]
```

A new sign-in can issue a new token and the chat is still there. Asha's other thread stays a separate list. Any instance can load that key and answer.

## Part 3: Redis, the shared store

The list leaves the process and lives in Redis. `day 1/memory-1-session-1/redis_demo.ipynb` is the walkthrough. In class the store is Upstash, and every copy uses the same `REDIS_URL`.

### One key, one list

<img src="images/fig-redis.png" alt="Redis holds one list per key" width="1046" style="max-width:100%;height:auto">

The store has to be reachable by every copy, fast enough to read on every message, and simple: one key per chat, one list per key. Redis is an in-memory key-value store those copies share.

```text
hopscotch:chat:user_42:messages
```

The value is a list. The head is the left end. `LPUSH key value` adds at the head. `LRANGE key 0 -1` returns every item, starting at the head. The notebook's key is `user_id:session_id`.

### A message is stored as JSON

<img src="images/fig-json.png" alt="Redis stores text, so a message becomes JSON" width="1046" style="max-width:100%;height:auto">

`HumanMessage(content="Show my cart")` is a Python object. Redis stores text, so the object is serialised to a JSON string. Reading the string back rebuilds the message.

Write path in the notebook:

```text
Message → message_to_dict → json.dumps → LPUSH
```

Read path:

```text
LRANGE 0 -1 → json.loads → messages_from_dict → Messages
```

### Newest first, then reverse

<img src="images/fig-order.png" alt="LPUSH keeps the newest message at the head" width="1046" style="max-width:100%;height:auto">

`LPUSH` puts the newest message at the head. Push the question, then the reply, and `LRANGE` returns the reply first. Sent that way, the model reads the chat backwards.

The notebook reads with `LRANGE`, calls `reverse()`, then builds the history.

### Why `LPUSH`, not `RPUSH`

<img src="images/fig-lpush.png" alt="Why LPUSH, not RPUSH" width="1046" style="max-width:100%;height:auto">

1. **The history grows every turn.** Forty messages today becomes hundreds next month.
2. **The model mainly needs the recent ones.** The latest few messages carry the active conversation.
3. **Newest first keeps them at the front.** With `LPUSH`, the latest 5 messages are always at positions `0` to `4`, no matter how long the list gets:

```text
LRANGE key 0 4
then reverse()
```

`RPUSH` appends to the tail instead, keeping natural chronological order and fetching the latest 5 with negative indices (`LRANGE key -5 -1`). Either convention works on its own, as long as you never mix `LPUSH` and `RPUSH` on the same key.

### Code walkthrough: `redis_demo.ipynb`

`day 1/memory-1-session-1/redis_demo.ipynb` implements the full Redis round trip in six steps:

1. **Load `.env` and connect (Cells 0–3).** `load_dotenv(override=True)` reads `OPEN_ROUTER_API_KEY` and `REDIS_URL` (overwriting any stale empty env vars in the kernel). `Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)` opens the connection and returns Python strings instead of raw bytes; `redis_client.ping()` verifies it returns `True`.
2. **Serialise messages to JSON (Cells 5–7).** `json.dumps(message_to_dict(msg))` turns each `HumanMessage` / `AIMessage` into a JSON string with `"type"` and `"data"` fields so Redis can store it as text.
3. **Push into a Redis list (Cell 9).** `redis_client.delete("user_id:session_id")` resets the demo key, then `lpush` pushes `human_json` followed by `ai_json` to the head of the list — leaving `[ai_json, human_json]` in Redis.
4. **Read everything back (Cell 12).** `redis_client.lrange("user_id:session_id", 0, -1)` fetches the full list from head (`0`) to tail (`-1`), newest first.
5. **Deserialise and reverse (Cells 13–15).** `[json.loads(item) for item in stored_json]` parses the JSON strings back to dicts, `messages_from_dict(stored_dicts)` rebuilds LangChain message objects, and `messages.reverse()` restores chronological order (`[HumanMessage, AIMessage]`).
6. **Send restored history to the LLM (Cell 16).** Appends `HumanMessage(content="What is my name?")` and calls `llm.invoke(messages)`. The model answers `"Your name is Kartik."` using only what came back from Redis.

### Five things to carry forward

1. One copy cannot carry real traffic. Run many copies behind a load balancer.
2. A dictionary lives inside one copy. Pinning a customer to that copy does not fix it. A shared store does. The servers stay stateless.
3. The user ID names the customer. The token proves who is asking.
4. Prove with the token. Store by the user ID, and add the thread ID when one customer has many chats.
5. Redis stores text: JSON in, JSON out. `LPUSH` stores newest first, so reverse before the model reads.
