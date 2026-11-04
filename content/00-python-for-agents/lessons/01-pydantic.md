---
id: m0-pydantic
title: Type hints and Pydantic
minutes: 15
---
# Type hints and Pydantic

> **Why this matters for agents:** when a model calls a tool, it sends you JSON that it *generated*. You describe what that JSON should look like with a **JSON Schema**, and you check what actually arrives before acting on it. Pydantic does both from one Python class.

## Type hints: a 30-second refresher

Type hints describe what a value should be. Python doesn't enforce them at runtime; tools like mypy and your editor use them.

```python
def search(query: str, max_results: int = 5, tags: list[str] | None = None) -> list[str]:
    ...
```

- `str`, `int`, `bool`, `float`: basic types
- `list[str]`, `dict[str, int]`: containers with element types
- `X | None`: "an X or nothing" (often with a default of `None`)
- `Literal["celsius", "fahrenheit"]`: one of a fixed set of values

Pydantic reads exactly these hints, and **does** enforce them.

## Pydantic models

A model is a class whose annotated attributes become validated fields:

```python
from pydantic import BaseModel

class WeatherArgs(BaseModel):
    city: str
    days: int = 3

args = WeatherArgs(city="Kyiv", days="2")   # "2" is converted to 2 (lax mode)
print(args)               # city='Kyiv' days=2
print(args.model_dump())  # {'city': 'Kyiv', 'days': 2}
```

Wrong data raises a `ValidationError` that says exactly what's wrong and where:

```python
from pydantic import ValidationError

try:
    WeatherArgs(days="soon")
except ValidationError as e:
    for err in e.errors():
        print(err["loc"], err["msg"])
# ('city',) Field required
# ('days',) Input should be a valid integer, unable to parse string as an integer
```

## Constraints and descriptions with `Field`

`Field(...)` adds rules and documentation:

```python
from typing import Literal
from pydantic import BaseModel, Field

class WeatherArgs(BaseModel):
    city: str = Field(min_length=1, description="City name, e.g. 'Kyiv' or 'Lisbon'.")
    days: int = Field(default=3, ge=1, le=7, description="How many days to forecast (1-7).")
    units: Literal["celsius", "fahrenheit"] = Field(default="celsius", description="Temperature units.")
```

- `ge` / `le` (greater/less or equal), `min_length` / `max_length`, `pattern`: validation rules
- `description`: **the model reads this**. Write it like a docstring for a colleague: what the field means, its format, and an example.

## From model to JSON Schema to tool definition

Every Pydantic model can describe itself as JSON Schema:

```python
schema = WeatherArgs.model_json_schema()
print(schema["required"])                    # ['city']
print(schema["properties"]["days"])
# {'default': 3, 'description': 'How many days to forecast (1-7).', 'maximum': 7,
#  'minimum': 1, 'title': 'Days', 'type': 'integer'}
```

That schema is exactly what a tool definition needs. For the Anthropic Messages API, a tool is a dict with a name, a description and an `input_schema`:

```python
weather_tool = {
    "name": "get_weather",
    "description": "Get the weather forecast for a city.",
    "input_schema": WeatherArgs.model_json_schema(),
}
```

One class now documents the tool for the model **and** validates what the model sends back.

## Validating what the model sends

Tool inputs arrive as JSON. Validate them directly from the JSON string:

```python
raw = '{"city": "Lisbon", "days": 10}'
try:
    args = WeatherArgs.model_validate_json(raw)
except ValidationError as e:
    ...  # don't crash: tell the model what was wrong
```

Models make mistakes: a missing field, a value out of range, sometimes invalid JSON. A good agent doesn't crash. It sends the error back as the tool result, and the model usually fixes its call on the next try. Make the message short and specific, naming the field and the problem:

```python
problems = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
# days: Input should be less than or equal to 7
```

You'll build exactly this loop in Module 2.

## Key points

- Type hints describe data; **Pydantic enforces** them at runtime.
- `Field(...)` adds constraints, plus a `description` that the model reads.
- `Model.model_json_schema()` becomes a tool's `input_schema`.
- `Model.model_validate_json(raw)` checks the model's output; turn a `ValidationError` into a clear message the model can act on.
