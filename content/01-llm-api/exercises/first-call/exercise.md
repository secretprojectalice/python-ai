---
id: m1-first-call
lesson: m1-first-call
title: Ask Claude a question
timeout_s: 60
hints:
  - "The call: `client.messages.create(model=model, max_tokens=max_tokens, messages=[{\"role\": \"user\", \"content\": question}])`."
  - "Text: `\"\".join(block.text for block in response.content if block.type == \"text\")`. The rest is on the response: `response.stop_reason`, `response.model`, `response.usage.input_tokens`, `response.usage.output_tokens`."
  - "Cost: `input_price, output_price = PRICES[answer.model]`, then `(input_tokens * input_price + output_tokens * output_price) / 1_000_000`. Check `if answer.model not in PRICES:` first and raise `ValueError` with the model's name."
---
Make your first real call to Claude, and read the response the way an agent must.

Edit **`first_call.py`** and implement:

1. `ask(client, question, *, model, max_tokens=500)`: send `question` as a single `user` message and return an `Answer` with:
   - `text`: **all** text blocks joined together (other block types are skipped);
   - `stop_reason`, `model`, `input_tokens` and `output_tokens`, from the response.
2. `cost_usd(answer)`: the call's cost in USD, using `PRICES` (per million tokens). An unknown model raises `ValueError` naming the model.

**Run** asks Claude two real questions with your key and the model from your profile; the second one has a deliberately small `max_tokens`. Open the **Trace** panel to see both calls. **Check** runs the hidden tests against recorded responses, with no real calls.
