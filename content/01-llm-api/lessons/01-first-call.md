---
id: m1-first-call
title: Your first call
minutes: 15
---
# Your first call

> **Why this matters for agents:** an agent is a program that calls a model again and again. Every one of those calls has the same shape, and every response tells you three things you must handle: **what** the model said (content blocks), **why** it stopped (`stop_reason`), and **what it cost** (`usage`). Get these right once, and the agent loop in lesson 1.4 is just a `while` around them.

## The call

```python
from anthropic import Anthropic

client = Anthropic()   # reads ANTHROPIC_API_KEY from the environment

response = client.messages.create(
    model="claude-haiku-5-5",
    max_tokens=300,
    messages=[{"role": "user", "content": "What is an AI agent? Two sentences."}],
)
print("".join(block.text for block in response.content if block.type == "text"))
```

That last line picks the text out of the response; the next section shows why it's written that way.

Three parameters are required:

- `model`: which Claude model answers. Haiku is fast and cheap; Sonnet and Opus are stronger and pricier.
- `max_tokens`: the **most** the model may write. It's a ceiling, not a target.
- `messages`: the conversation so far. For now, one `user` message; lesson 1.2 adds more.

On this platform, your Run gets a temporary `ANTHROPIC_API_KEY` that works only through the platform's proxy (lesson 0.6), plus `AGENT_MODEL` from your profile. Every call shows up in the **Trace** panel.

## What comes back

The response is a `Message` object. As JSON, it looks like this:

```json
{
  "id": "msg_01XFDUDYJgAACzvnptvVoYEL",
  "type": "message",
  "role": "assistant",
  "model": "claude-haiku-5-5",
  "content": [
    {"type": "text", "text": "An AI agent is a program that uses a model to decide..."}
  ],
  "stop_reason": "end_turn",
  "stop_sequence": null,
  "usage": {"input_tokens": 18, "output_tokens": 41}
}
```

**`content` is a list of blocks**, not a string. Often it holds a single `text` block, but not always:

- Current models (Haiku, Sonnet and Opus 5.5) **think by default**, without any `thinking` parameter, whenever a prompt needs it. The response then **starts with a `thinking` block**, whose text is omitted by default.
- With tools (lesson 1.4), you also get `tool_use` blocks.

So `response.content[0].text` is a trap: it works on simple prompts, then fails with `AttributeError: 'ThinkingBlock' object has no attribute 'text'` on the first prompt that makes the model think. A quick test can pass while a real run fails. The robust way:

```python
text = "".join(block.text for block in response.content if block.type == "text")
```

## Why it stopped: `stop_reason`

| `stop_reason` | Meaning | What you do |
|---|---|---|
| `end_turn` | The model finished its answer | Use it |
| `max_tokens` | It hit your `max_tokens` ceiling mid-answer | The text is **cut off**: raise the limit, or ask for less |
| `stop_sequence` | It wrote one of your `stop_sequences` (lesson 1.3) | Expected, if you set one |
| `tool_use` | It wants to call a tool | Run the tool (lesson 1.4) |
| `refusal` | It declined for safety reasons | Don't retry the same request |

Always check it. A truncated answer looks just like a complete one unless you do.

## What it cost: `usage`

You pay per **token**, a chunk of text of roughly 3–4 characters of English. Input (everything you send) and output (everything the model writes) are counted separately, and output is more expensive. Prices are quoted in USD **per million tokens**:

| Model | Input | Output |
|---|---|---|
| `claude-haiku-5-5` | $0.10 | $0.50 |
| `claude-sonnet-5-5` | $2.00 | $10.00 |
| `claude-opus-5-5` | $4.00 | $20.00 |

```python
cost = (usage.input_tokens * 0.10 + usage.output_tokens * 0.50) / 1_000_000
```

One call costs a fraction of a cent. But an agent resends the whole conversation on **every** step, so input tokens pile up fast; that's why lesson 1.2's history and Module 3's context engineering matter.

## When it fails

The SDK raises typed exceptions, all subclasses of `anthropic.APIError`: for example `AuthenticationError` (bad key, `401`), `BadRequestError` (`400`, an invalid request), `RateLimitError` (`429`). As you saw in lesson 0.5, it already **retries** connection errors, `429` and `5xx` twice with backoff, so by the time you see one of these, retrying again rarely helps.

## Key points

- `client.messages.create(model=..., max_tokens=..., messages=[...])` returns a `Message`.
- `content` is a list of blocks: join the `text` blocks instead of assuming `content[0]`.
- Check `stop_reason`: `max_tokens` means the answer is cut off.
- `usage` counts input and output tokens; cost = tokens × price per million.
- The SDK raises typed errors and retries temporary failures for you.
