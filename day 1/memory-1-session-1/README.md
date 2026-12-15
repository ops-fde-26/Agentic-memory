# Memory 1: Production Memory (Session 1)

An LLM remembers nothing between calls. In this session we give a chatbot memory in two steps:

1. **History list.** Keep the conversation in a Python list and send the whole list on every call.
2. **Redis.** Move that list out of the process and into Redis, so it survives restarts and can be shared by more than one server.

## What's in this repo

| File | What it is |
| --- | --- |
| `history_list_demo.ipynb` | The history list: watch it grow 1 → 3 → 5 → 7 messages, and see the model remember your name only because turn 1 is still in the list. |
| `redis_demo.ipynb` | Store messages in a Redis list with `LPUSH`, read them back with `LRANGE`, and turn them back into LangChain messages. |
| `.env.example` | Template for your API key and Redis URL. Copy it to `.env`. |
| `requirements.txt` | Python packages for both notebooks. |

> The two notebooks are added during the live session. If you don't see them yet, pull again after class.

## Setup

You need **Python 3.10+**, an **OpenRouter API key**, and a **Redis database** (a free [Upstash](https://upstash.com) database works, or run Redis locally).

### 1. Clone the repo

```bash
git clone https://github.com/ops-fde-26/Agentic-memory.git
cd "Agentic-memory/day 1/memory-1-session-1"
```

Or click **Code → Download ZIP** on GitHub and unzip it.

### 2. Create and activate a virtual environment

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install the packages

```bash
pip install -r requirements.txt
```

### 4. Create your `.env`

Windows (PowerShell):

```powershell
Copy-Item .env.example .env
```

macOS / Linux:

```bash
cp .env.example .env
```

Open `.env` and fill in:

- `OPEN_ROUTER_API_KEY`: your key from https://openrouter.ai/keys
- `REDIS_URL`: from your Upstash database page (starts with `rediss://`), or `redis://localhost:6379` for local Redis

**Never commit `.env`.** It is already listed in `.gitignore`.

### 5. Open the notebooks

Use either VS Code or Jupyter in the browser.

**VS Code:** open the folder, open a notebook, click **Select Kernel** (top right) → **Python Environments** → **.venv**, then choose **Run All**. You need the **Python** and **Jupyter** extensions.

**Jupyter in the browser:** with the venv still active, run:

```bash
jupyter notebook
```

Your browser opens on the project folder. Open a notebook and choose **Run → Run All Cells**. Because Jupyter is installed in the venv, it already uses the venv's packages.

Run the notebooks in this order:

1. `history_list_demo.ipynb`
2. `redis_demo.ipynb`

## Walk through `history_list_demo.ipynb`

Open the notebook and run it from top to bottom with the `.venv` kernel. The model stores nothing between calls. This notebook keeps a Python list named `history` and sends that whole list every time. A successful run prints these counts:

| After | Messages in `history` | Roles |
| --- | --- | --- |
| Cell 2 | 1 | `system` |
| Turn 1 | 3 | `system -> human -> ai` |
| Turn 2 | 5 | `system -> human -> ai -> human -> ai` |
| Turn 3 | 7 | `system -> human -> ai -> human -> ai -> human -> ai` |

Each turn adds two messages: the human question, then the model's answer. The reply wording can vary. The counts and the name recall should not.

### Cell 0 — the idea

The title cell states the rule for the rest of the notebook: the model remembers nothing, so the application stores the conversation and resends every earlier message on the next call.

### Cell 1 — connect to the model

```python
import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

load_dotenv()

llm = ChatOpenAI(
    model="google/gemini-3.8-flash",
    api_key=os.environ["OPEN_ROUTER_API_KEY"],
    base_url="https://openrouter.ai/api/v1",
    temperature=0,
)
```

- `os` reads environment variables. `load_dotenv()` loads `.env` into them, including `OPEN_ROUTER_API_KEY`.
- `ChatOpenAI` is the client that calls the model. `HumanMessage` is something the user said. `SystemMessage` is the standing instruction.
- `model` is Gemini Flash, reached through OpenRouter. `base_url` sends the request to OpenRouter. `temperature=0` asks for the least random answer.
- This cell does not send a chat message. It only builds `llm`.

### Cell 2 — start the list

```python
history = [SystemMessage(content="You are a helpful Hopscotch shopping assistant. Keep answers short.")]

print(len(history), "message(s):", " -> ".join(m.type for m in history))
```

`history` begins as a one-item list. The system message tells the model to act as a Hopscotch shopping assistant and keep answers short. That message stays at the front of every later call.

The print line shows the length, then each message role joined by ` -> `. Expected output: `1 message(s): system`.

### Cell 3 — one turn

```python
def chat(user_input):
    history.append(HumanMessage(content=user_input))  # 1. add the question
    response = llm.invoke(history)                     # 2. send the WHOLE list
    history.append(response)                           # 3. add the answer
    return response.content
```

`chat` does three things:

1. Wrap the user's text in a `HumanMessage` and append it to `history`.
2. Call the model with the entire list, not only the new sentence. `llm.invoke(history)` is the model call.
3. Append the model's reply. That reply is an AI message. `return response.content` gives back only the reply text.

`history` lives outside the function, so the next call still sees everything appended so far. Closing the kernel clears the list. This notebook does not write it to a file or to Redis.

### Cell 4 — turn 1

```python
print(chat("Hi, I'm Asha."))
print()
print(len(history), "messages:", " -> ".join(m.type for m in history))
```

The list sent on this call is the system message plus `Hi, I'm Asha.` The model knows the name because that sentence is in the list it just received. The blank `print()` separates the reply from the count.

Expected count: `3 messages: system -> human -> ai`.

### Cell 5 — turn 2

```python
print(chat("Do you have rain jackets for a 5-year-old?"))
```

Before this call, `history` already holds the system message, Asha's introduction, and the first reply. `chat` appends the rain-jacket question and sends all of it. The model answers about rain jackets, and the count becomes `5 messages: system -> human -> ai -> human -> ai`.

### Cell 6 — the memory check

```python
print(chat("What's my name?"))
```

The new question does not contain the name. The model still answers that the name is Asha, because the first human message is still in the list this call sends. Drop that earlier message and this call would only contain "What's my name?"

Expected count: `7 messages: system -> human -> ai -> human -> ai -> human -> ai`.

### Cell 7

This cell is empty.

## Walk through `redis_demo.ipynb`

This notebook moves the conversation list out of Python memory and into Redis. It shows the full round trip: turn LangChain messages into JSON text, push them into a Redis list, read them back out, reverse the order, and send the restored history to the model.

| Stage | Cells | What happens |
| --- | --- | --- |
| Connect | 0–4 | Load `.env`, connect to Redis with `decode_responses=True`, test with `ping()`, create `llm`. |
| Serialise & write | 5–9 | Build `HumanMessage` + `AIMessage`, convert to JSON strings, clear old data, push with `LPUSH`. |
| Read & rebuild | 11–15 | Read all items with `LRANGE 0 -1`, parse JSON to dicts, rebuild LangChain messages, call `reverse()`. |
| Memory check | 16 | Append `"What is my name?"` and call `llm.invoke(messages)` — the model recalls `"Kartik"`. |

### Cells 0–1 — imports and `.env`

```python
import os
import json
from redis import Redis
from langchain_openai import ChatOpenAI
from langchain_core.messages import (
    HumanMessage,
    AIMessage,
    message_to_dict,
    messages_from_dict
)
from dotenv import load_dotenv
load_dotenv(override=True)
```

- `json` converts Python dicts to JSON strings (`json.dumps`) and back (`json.loads`).
- `Redis` is the Python client for Redis.
- `message_to_dict` and `messages_from_dict` convert LangChain message objects to plain Python dictionaries and back.
- `load_dotenv(override=True)` loads `OPEN_ROUTER_API_KEY` and `REDIS_URL` from `.env`, replacing any stale/empty values already sitting in the kernel's environment.
- Cell 1 explicitly ensures both variables are present in `os.environ`.

### Cells 2–3 — connect to Redis and verify

```python
redis_client = Redis.from_url(
    os.environ["REDIS_URL"],
    decode_responses=True
)
redis_client.ping()
```

- `Redis.from_url(...)` parses the connection string (`rediss://...` for TLS/Upstash, `redis://...` for local Redis).
- `decode_responses=True` tells the client to return normal Python `str` values instead of raw `bytes` (`b'...'`), so `json.loads` can read them directly.
- `redis_client.ping()` sends a health check and returns `True` when the connection works.

### Cell 4 — create the chat model

```python
llm = ChatOpenAI(
    model="google/gemini-3.8-flash",
    api_key=os.environ["OPEN_ROUTER_API_KEY"],
    base_url="https://openrouter.ai/api/v1",
    temperature=0,
    timeout=60,
    max_retries=0,
)
```

Same OpenRouter client as `history_list_demo.ipynb`, with `timeout=60` and `max_retries=0` so errors fail fast during testing.

### Cells 5–7 — create messages and serialise to JSON

```python
human_message = HumanMessage(content="My name is Kartik.")
ai_message = AIMessage(content="Hello Kartik.")

human_json = json.dumps(message_to_dict(human_message))
ai_json = json.dumps(message_to_dict(ai_message))
```

Redis stores text, not live Python objects. Each message goes through two steps before it can be stored:

1. `message_to_dict(msg)` turns the LangChain object into a plain dictionary with `"type"` (`"human"` or `"ai"`) and `"data"` (`{"content": ..., ...}`).
2. `json.dumps(...)` turns that dictionary into a JSON string that Redis can save.

### Cells 8–9 — push messages into a Redis list

```python
redis_client.delete("user_id:session_id")

redis_client.lpush("user_id:session_id", human_json)
redis_client.lpush("user_id:session_id", ai_json)
```

- `delete("user_id:session_id")` clears the key so re-running the notebook starts with a clean list instead of duplicating messages.
- `lpush` inserts each JSON string at the **head (left)** of the list.
  - After pushing `human_json`: `[human_json]`
  - After pushing `ai_json`: `[ai_json, human_json]`
- Output is `2` (the new length of the Redis list).

### Cells 11–12 — read the list back from Redis

```python
MESSAGES_KEY = "user_id:session_id"
stored_json = redis_client.lrange(MESSAGES_KEY, 0, -1)
```

- Cell 11 inspects `redis_client`, showing the active connection (host, port, SSL).
- `lrange(MESSAGES_KEY, 0, -1)` reads every item from index `0` (head) through `-1` (tail).
- Notice the order in `stored_json`: `ai_json` is first and `human_json` is second, because `LPUSH` stored newest first.

### Cells 13–14 — deserialise back into LangChain messages

```python
stored_dicts = [json.loads(item) for item in stored_json]
messages = messages_from_dict(stored_dicts)
```

This reverses the write pipeline:

1. `json.loads(item)` turns each JSON string back into a Python dict.
2. `messages_from_dict(stored_dicts)` rebuilds real `AIMessage` and `HumanMessage` objects.

At this point `messages` is still newest-first: `[AIMessage(...), HumanMessage(...)]`.

### Cell 15 — reverse into chronological order

```python
messages.reverse()
```

Reversing puts the conversation back into the order it actually happened: `[HumanMessage("My name is Kartik."), AIMessage("Hello Kartik.")]`. Without this step, the model would read the answer before the question.

### Cell 16 — continue the conversation

```python
messages.append(HumanMessage(content="What is my name?"))
response = llm.invoke(messages)
response.content
```

Appends a new question to the restored history and sends the whole list to `llm.invoke(messages)`. The model replies `'Your name is Kartik.'` even though those earlier turns were reconstructed from Redis — proving any server instance with the same `REDIS_URL` and key can pick up the conversation.

## What to look for

**`history_list_demo.ipynb`**

- The count line under each turn goes **1 → 3 → 5 → 7**: every turn adds a question and an answer.
- In turn 3 the model knows the name only because turn 1 is still in the list it receives.

**`redis_demo.ipynb`**

- In the `LRANGE` output the **AI message comes first**, even though the human spoke first. `LPUSH` adds to the front of the list, so Redis stores **newest first**. Reverse the list before sending it to the model.
- In the Upstash **Data Browser**, refresh to see the `user_id:session_id` key.

## No Upstash? Run Redis locally

With Docker (any OS):

```bash
docker run -p 6379:6379 redis
```

macOS with Homebrew:

```bash
brew install redis && redis-server
```

Then set `REDIS_URL=redis://localhost:6379` in `.env`.

## Troubleshooting

- **`KeyError: 'OPEN_ROUTER_API_KEY'`**: `.env` is missing or the key is empty. Check that `.env` sits next to the notebooks.
- **`redis.exceptions.ConnectionError`**: check `REDIS_URL`. Upstash URLs start with `rediss://` (two s's).
- **`ModuleNotFoundError`**: the notebook is not using the `.venv` kernel. Pick it from the kernel selector at the top right.
- **`jupyter` is not recognized**: the venv is not active. Activate it (step 2) and run `jupyter notebook` again.
