# Agentic-memory
This repo will showcase different solution we can use for assigning and managing Agentic workflow memory solutions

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
