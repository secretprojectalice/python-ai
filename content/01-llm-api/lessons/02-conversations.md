---
id: m1-conversations
title: Conversations and system prompts
minutes: 15
---
# Conversations and system prompts

> **Why this matters for agents:** an agent is one long conversation: the task, the model's steps, every tool result. The model remembers **none** of it between calls; your code keeps the history and sends it every time. And the system prompt is where you tell the agent who it is and how to behave. Getting the history and the system prompt right is half of building an agent.

## The API has no memory

Each call to `messages.create` is independent. If you ask a follow-up question alone, the model has no idea what came before:

```python
ask("My name is Ada.")
ask("What's my name?")   # "I don't know your name..."
```

To have a conversation, **you** keep the history and send all of it with every call:

```python
messages = [
    {"role": "user", "content": "My name is Ada."},
    {"role": "assistant", "content": "Nice to meet you, Ada!"},
    {"role": "user", "content": "What's my name?"},
]
response = client.messages.create(model=model, max_tokens=300, messages=messages)
# "Your name is Ada."
```

The pattern for every turn:

1. Append the user's message (`role: "user"`).
2. Send the whole list.
3. Append the model's reply (`role: "assistant"`), so the next call includes it.

Messages alternate between `user` and `assistant`. The model's reply can go back as plain text, as above, or as the response's content blocks (`response.content`); with tools in lesson 1.4 you'll need the blocks.

## Keep the history consistent

If a call fails, don't leave a dangling `user` message in the history: the next turn would send two user messages in a row, the first of which never got an answer. Append the user message **only after** the call succeeds (or remove it again on failure):

```python
pending = messages + [{"role": "user", "content": text}]
response = client.messages.create(model=model, max_tokens=300, messages=pending)  # may raise
messages = pending + [{"role": "assistant", "content": reply_text(response)}]
```

## The system prompt

The `system` parameter sets the model's role, rules and output style for the whole conversation. It is **not** a message; it's a separate parameter:

```python
client.messages.create(
    model=model,
    max_tokens=300,
    system="You are a research assistant. Answer in at most three sentences. "
    "If you are not sure, say so instead of guessing.",
    messages=messages,
)
```

What belongs there:

- **Role and goal:** "You are a research assistant for a team of data engineers."
- **Rules:** what to do when unsure, what not to do, which tools to prefer.
- **Output format:** length, Markdown or not, a structure to follow.
- **Context** that holds for every turn: today's date, the user's preferences.

Be specific, and explain **why** a rule exists: "Answer in at most three sentences, because answers are shown on a phone" works better than "Be brief." Instructions in the system prompt apply to every turn; instructions in a user message apply to that turn.

## History costs tokens

Every call sends the full history again, so input tokens grow with each turn:

| Turn | Sent (input tokens, roughly) |
|---|---|
| 1 | system + question 1 |
| 2 | system + question 1 + answer 1 + question 2 |
| 10 | system + all 9 earlier exchanges + question 10 |

The total over a conversation grows roughly with the **square** of its length. The simplest fix is to send only the last few exchanges; Module 3 covers smarter ways (summaries, selection, caching).

## Key points

- The API is stateless: you keep the history and send all of it on every call.
- Each turn: append `user`, call, append `assistant`. Keep the history consistent when a call fails.
- `system=` sets role, rules and format for the whole conversation; be specific and say why.
- Input tokens grow with every turn; trimming old turns is the simplest control.
