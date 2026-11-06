---
title: Structured outputs
tags: [output, json, validation]
---
Programs need data they can parse, not prose. When an agent's output feeds other code, ask for structured output, usually JSON that matches a schema.

## Three levels of strictness

1. **Ask in the prompt:** "Reply with JSON containing title and year." Simple, but the model may add text around the JSON or miss a field.
2. **Use a tool as the output:** define a tool whose input schema is the shape you want and read the model's tool input as the result.
3. **Constrained decoding:** some APIs accept a JSON schema and guarantee that the response matches it. This removes parsing errors, though the content can still be wrong.

## Validate anyway

A response that has the right shape can still contain a wrong year or an empty title. Validate it in your own code, for example with a Pydantic model, and check the rules a schema cannot express: ranges, cross-field consistency, ids that must exist.

## Retry with feedback

If validation fails, send the error back and ask for a corrected version. Including the exact validation message ("year: must be at most 2026") usually fixes the problem in one retry. Limit the retries, and fail clearly if the output is still invalid.

## Watch the stop reason

A response cut off by the token limit contains truncated JSON. Check why the model stopped before trying to parse its output, and treat a refusal as a refusal, not as malformed data.
