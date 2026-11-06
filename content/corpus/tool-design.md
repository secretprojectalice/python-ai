---
title: Designing tools for language models
tags: [tools, design]
---
A tool is an interface designed for a reader who sees only its name, its description and its input schema. The model cannot read your code, so everything it needs to use the tool well must be in those three places.

## Names and descriptions

Use specific, verb-first names: `search_papers` beats `query`, and `get_weather_forecast` beats `weather`. The description should say what the tool does, when to use it, when not to use it, and what it returns. A few clear sentences are better than one vague line; the description is the tool's documentation.

## Inputs

Keep inputs few and obvious. Prefer enums over free text when there is a fixed set of values, give every parameter a description, and mark only truly necessary fields as required. If a parameter has a format, such as a date, say which format and give an example.

## Granularity

One tool per meaningful action works better than one tool per API endpoint. A `find_customer` tool that searches by name or email is easier to use than three separate lookups. On the other hand, a single "do anything" tool with a mode parameter hides the choices the model has to make.

## Results

Return what the model needs to take the next step, and nothing else. Prefer readable fields over internal ids, trim long text, and include identifiers the model will need for follow-up calls. Results are paid for as input tokens on every later turn, so a compact result is also a cheaper one.

## Errors

When a call fails, return an error result that explains what went wrong and how to fix it: "date must be YYYY-MM-DD, for example 2026-03-01" lets the model correct itself on the next turn.
