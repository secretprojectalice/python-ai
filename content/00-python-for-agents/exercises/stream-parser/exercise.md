---
id: m0-stream-parser
lesson: m0-generators
title: Parse a streamed response
timeout_s: 30
hints:
  - "Both functions are generators: loop over the input and `yield` as you go. Never build a list first, or the tests that check laziness fail."
  - "`parse_sse`: `if line.startswith(\"data:\"): yield json.loads(line.removeprefix(\"data:\"))`. `json.loads` ignores the surrounding spaces and the trailing newline."
  - "`text_deltas`: check `event[\"type\"]`. For `\"content_block_delta\"`, yield `event[\"delta\"][\"text\"]` only when `event[\"delta\"][\"type\"] == \"text_delta\"`. For `\"message_stop\"`, `return` ends the generator. For `\"error\"`, `raise RuntimeError(f\"{err['type']}: {err['message']}\")`."
---
`response.sse` is a real-shaped streamed response from the Messages API. Turn it into text, piece by piece, the way the SDK does.

Edit **`stream_parser.py`** and implement two **generators**:

1. `parse_sse(lines)`: for each line that starts with `data:`, parse the JSON after the prefix and yield the resulting dict. Skip all other lines (`event: ...`, blank lines).
2. `text_deltas(events)`: yield the text of each `content_block_delta` event whose `delta.type` is `"text_delta"`, and ignore every other event. Then:
   - stop at a `message_stop` event, even if more events follow;
   - on an `error` event such as `{"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}`, raise `RuntimeError("overloaded_error: Overloaded")`.

Both must be **lazy**: yield each item as soon as it's ready, without reading the whole input first.

**Run** replays the file slowly, like a network stream, and prints the text as it arrives. **Check** runs the hidden tests.
