# Agentic-memory
This repo will showcase different solution we can use for assigning and managing Agentic workflow memory solutions

Some Points to be kept in mind before planning to work with memory 
1. LLMs are stateless - they are token generation machine and dont have memory.
2. Why we cannot use conversation history as list? - Answer  - Memory is a list the app resends everytime , and it used to be list of dictonaryies ( why dictonary - beacuse it got different type of roles , ai message, human messanges, system messages)

![Memory is a list the app resends, kept in a dictionary](images/memory-is-a-list.png)

Conversation memory is the list of earlier messages that the application stores and sends again with every model call. The model reads only what arrives in that call. The list grows by two messages every turn (the assistant reply, then the next human message). One list per customer, inside `app.py`.

What each call sends:

| Turn | Messages in the call |
| --- | --- |
| Turn 1 | `system`, `human` |
| Turn 2 | `system`, `human`, `ai`, `human` |
| Turn 3 | `system`, `human`, `ai`, `human`, `ai`, `human` |

The lists live in a dictionary keyed by customer id:

```python
chat_history = {}
history = chat_history[user_id]
```

Example shape:

```python
chat_history = {
    "asha": ["human", "ai", "human"],
    "ravi": ["human", "ai"],
}
```

## Session 1


Issue with Once copy like we did tested in day1 

