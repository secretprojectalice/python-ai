---
id: m0-decorators
title: Decorators
minutes: 15
---
# Decorators

> **Why this matters for agents:** agent frameworks turn plain Python functions into tools with one line, `@tool`. Behind it, a decorator reads the function's name, docstring and parameters, builds a tool definition, and records the function in a registry. Decorators also add retries, timing and logging around tool calls without touching the tools themselves.

## Functions are objects

In Python you can pass a function around like any value, store it in a dict, and call it later:

```python
def greet(name: str) -> str:
    return f"hi {name}"

actions = {"greet": greet}
print(actions["greet"]("ada"))   # hi ada
```

A **decorator** is a function that takes a function and returns a function (often the same one). This:

```python
@register
def greet(name: str) -> str: ...
```

is exactly the same as:

```python
def greet(name: str) -> str: ...
greet = register(greet)
```

The decorator runs **once, when the function is defined**, usually at import time, not each time the function is called.

## Wrapping: adding behaviour around a call

The classic decorator returns a new `wrapper` function that does something before and after calling the original:

```python
import time
from functools import wraps

def timed(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            print(f"{fn.__name__} took {time.perf_counter() - start:.2f}s")
    return wrapper

@timed
def slow_search(query: str) -> str:
    time.sleep(0.2)
    return f"results for {query}"

slow_search("agents")   # slow_search took 0.20s
```

**Always use `@wraps(fn)`.** Without it, the decorated function's `__name__` becomes `"wrapper"` and its docstring disappears. Anything that reads them, like a tool registry, then breaks.

## Decorators with arguments

`@retry(times=3)` has an extra layer: `retry(times=3)` runs first and **returns** the actual decorator.

```python
def retry(times: int):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            for attempt in range(1, times + 1):
                try:
                    return fn(*args, **kwargs)
                except ConnectionError:
                    if attempt == times:
                        raise
        return wrapper
    return decorator

@retry(times=3)
def fetch_page(url: str) -> str: ...
```

So there are three levels: `retry(times)` returns `decorator`, `decorator(fn)` returns `wrapper`, and `wrapper(...)` does the work.

## Registries: decorators that record

Not every decorator wraps. A **registry** decorator just records the function and hands it back unchanged:

```python
HANDLERS: dict[str, object] = {}

def on(event: str):
    def decorator(fn):
        HANDLERS[event] = fn
        return fn          # the function itself, unchanged
    return decorator

@on("start")
def hello() -> str:
    return "agent started"

print(HANDLERS["start"]())   # agent started
```

Importing the module fills the registry, and the rest of the program looks things up by name. That's how `@tool` works.

## Reading a function: `inspect`

To describe a tool, the decorator reads the function's signature and docstring:

```python
import inspect

def get_weather(city: str, days: int = 3) -> str:
    """Get the forecast for a city.

    Longer details can follow after a blank line.
    """

sig = inspect.signature(get_weather)
for name, param in sig.parameters.items():
    required = param.default is inspect.Parameter.empty
    print(name, param.annotation.__name__, "required" if required else f"default={param.default}")
# city str required
# days int default=3

print(inspect.getdoc(get_weather).splitlines()[0])   # Get the forecast for a city.
```

- `param.annotation` is the type hint (`str`, `int`, …)
- `param.default is inspect.Parameter.empty` means "no default", so the parameter is **required**
- `inspect.getdoc(fn)` returns the cleaned docstring; its first line is a good tool description

Map Python types to JSON Schema types (`str` → `"string"`, `int` → `"integer"`, `float` → `"number"`, `bool` → `"boolean"`), and you can build a tool's `input_schema` straight from the signature. In the exercise, you'll build exactly that.

## Key points

- `@deco` above `def f` means `f = deco(f)`, run once at definition time.
- Wrapping decorators add behaviour around calls; always use `@functools.wraps`.
- `@deco(args)` is a function that **returns** a decorator.
- Registry decorators record the function and return it unchanged. Combined with `inspect`, they turn functions into tool definitions.
