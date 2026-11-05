---
id: m1-extract-paper
lesson: m1-controlling-output
title: Extract a paper record
timeout_s: 90
hints:
  - "The call: `client.messages.create(model=model, max_tokens=max_tokens, output_config={\"format\": {\"type\": \"json_schema\", \"schema\": SCHEMA}}, messages=messages)`, where `messages` starts as `[{\"role\": \"user\", \"content\": f\"{INSTRUCTIONS}\\n\\n{text}\"}]`."
  - "Check `response.stop_reason` before parsing: for `\"max_tokens\"` or `\"refusal\"`, raise `ExtractionError` with the stop reason in the message. Then join the text blocks into `raw` and try `Paper.model_validate_json(raw)`."
  - "Loop twice. On `ValidationError as e` in the first round: `messages += [{\"role\": \"assistant\", \"content\": raw}, {\"role\": \"user\", \"content\": f\"That JSON failed validation:\\n{e}\\nReturn corrected JSON.\"}]` and go again. In the second round, raise `ExtractionError` instead."
---
Turn free text about a research paper into a validated `Paper` record, the kind of step your Research Assistant will use to store sources.

Edit **`extract.py`** (`Paper`, `SCHEMA`, `INSTRUCTIONS` and `ExtractionError` are given) and implement `extract_paper(client, text, *, model, max_tokens=1000)`:

1. Send one user message, exactly `f"{INSTRUCTIONS}\n\n{text}"`, with **structured outputs**: `output_config={"format": {"type": "json_schema", "schema": SCHEMA}}`.
2. If `stop_reason` is `"max_tokens"` or `"refusal"`, raise `ExtractionError` with the stop reason in its message. Don't retry: the output is unusable.
3. Parse the text as a `Paper` with Pydantic. The schema guarantees types and fields, but not that `year` is between 1950 and 2026.
4. If validation fails the **first** time, ask again, **once**, sending the whole conversation: your original message, then the model's JSON as an `assistant` message, then a `user` message containing the validation error (Pydantic's `str(error)` mentions the field and the limit), for example `"That JSON failed validation:\n<error>\nReturn corrected JSON."`. Use the same `output_config`.
5. If the second answer fails too, raise `ExtractionError`. Return the `Paper` as soon as one is valid.

**Run** extracts records from two real paper descriptions. **Check** runs the hidden tests against recorded responses, including a year the model got wrong (`2093`).
