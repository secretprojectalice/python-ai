---
id: m1-chat
lesson: m1-conversations
title: Build a chat with memory
timeout_s: 60
hints:
  - "Build the request first, without touching `self.messages`: `user = {\"role\": \"user\", \"content\": text}`, then `client.messages.create(model=..., max_tokens=..., system=self.system, messages=[*history, user])`."
  - "`history` is `self.messages`, or its last `2 * max_exchanges` items when `max_exchanges` is set (each exchange is a user and an assistant message). Careful: `lst[-0:]` is the whole list, not an empty one, so handle `0` separately."
  - "After the call: join the text blocks into `reply`, then `self.messages += [user, {\"role\": \"assistant\", \"content\": reply}]` and add `response.usage.input_tokens` / `output_tokens` to the totals. If `create` raises, none of this runs, so the history stays consistent."
---
Give Claude a memory: keep the conversation in your code and send it on every call.

Edit **`chat.py`** and implement `Chat.send(text)`:

1. Call the API with `model`, `max_tokens`, the **system prompt** (`system=`), and the history plus the new `user` message.
2. If `max_exchanges` is set, send only the last `max_exchanges` **exchanges** before the new message. One exchange is **two messages**, a user message and the assistant's reply, so that's the last `2 * max_exchanges` messages. For example, with `max_exchanges=1` the third call sends `[user 2, assistant 2, user 3]`. `max_exchanges=0` sends only the new message, and `None` sends everything. `self.messages` always keeps the **full** history.
3. After a **successful** call, append the user message and the reply as `{"role": "assistant", "content": "<the reply's text>"}` to `self.messages`, add the call's usage to `input_tokens` and `output_tokens`, and return the reply's text.
4. If the call raises, let the error propagate and leave `self.messages` unchanged.

**Run** holds a 3-turn conversation with real calls and shows the input tokens growing, then asks a fresh `Chat` the same follow-up. **Check** runs the hidden tests against recorded responses.
