---
id: m0-config
title: Config, secrets and tests
minutes: 15
---
# Config, secrets and tests

> **Why this matters for agents:** every agent has settings (which model, how many tokens, which tools are on) and secrets (API keys). Hard-code them and you can't switch models without editing code, and sooner or later a key ends up on GitHub, where bots find leaked keys within minutes. And agents are full of code that talks to the outside world, so you need tests that run **without** real API calls.

## Config from environment variables

Settings that change between machines or runs come from the **environment**, not from the code:

```python
import os

model = os.environ.get("AGENT_MODEL", "claude-haiku-5-5")   # optional, with a default
api_key = os.environ["ANTHROPIC_API_KEY"]                   # required: KeyError if missing
max_tokens = int(os.environ.get("AGENT_MAX_TOKENS", "1024"))  # always strings: convert
```

Environment values are **always strings**, so convert and validate them. Load config **once, at startup**, and fail fast with a clear message: "ANTHROPIC_API_KEY is not set" at launch beats a confusing `401` ten steps into an agent run.

## Keeping secrets secret

- Put local secrets in a **`.env`** file and add `.env` to **`.gitignore`**. Commit a `.env.example` with the names but no values.
- Load it when running: `uv run --env-file .env python main.py`.
- **Never print or log a key.** Traces, error messages and debug output get shared. Use Pydantic's `SecretStr`, which hides the value everywhere except when you ask for it explicitly:

```python
from pydantic import BaseModel, SecretStr

class Settings(BaseModel):
    model: str
    api_key: SecretStr

s = Settings(model="claude-haiku-5-5", api_key="sk-ant-api03-...")
print(s)                            # model='claude-haiku-5-5' api_key=SecretStr('**********')
s.api_key.get_secret_value()        # the real key, only where you need it
```

Larger projects use `pydantic-settings`, which reads environment variables into a model like this automatically. This platform's backend does.

## Projects with `uv`

`uv` manages Python projects: dependencies, virtual environments and Python versions.

```bash
uv init research-agent      # new project with pyproject.toml
uv add anthropic httpx      # add dependencies (and install them)
uv add --dev pytest         # development-only dependencies
uv run python main.py       # run inside the project's environment
uv sync                     # install exactly what uv.lock says
```

`uv.lock` pins the exact version of every package. **Commit it**, so everyone (and every server) runs the same versions.

## Testing with pytest

pytest finds functions named `test_*` in files named `test_*.py`, and a plain `assert` is all you need:

```python
import pytest
from agent_config import ConfigError, load_settings

def test_default_model() -> None:
    settings = load_settings({"ANTHROPIC_API_KEY": "sk-test"})
    assert settings.model == "claude-haiku-5-5"

@pytest.mark.parametrize("bad", ["abc", "0", "-5"])    # one test, run for each value
def test_rejects_bad_max_tokens(bad: str) -> None:
    with pytest.raises(ConfigError, match="AGENT_MAX_TOKENS"):  # the error must happen
        load_settings({"ANTHROPIC_API_KEY": "sk-test", "AGENT_MAX_TOKENS": bad})
```

Notice that `load_settings` takes the environment **as a parameter**. Passing in what a function needs, instead of letting it reach for globals, is what makes it easy to test. When you do need the real environment, pytest's built-in **`monkeypatch` fixture** changes it for one test and restores it afterwards:

```python
import os

def test_reads_the_real_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert load_settings(os.environ).model == "claude-haiku-5-5"
```

Fixtures are values pytest passes to a test by **parameter name**. `monkeypatch` and `tmp_path` (a fresh temporary folder) are built in, and you can write your own with `@pytest.fixture`.

The same idea keeps agent tests off the network: inject a fake. In lesson 0.5's hidden tests, an `httpx.MockTransport` played the API server. In Module 1, recorded model responses play the model.

## Key points

- Read settings from environment variables; convert, validate, and fail fast at startup.
- Secrets live in a git-ignored `.env`; never print or log them; `SecretStr` hides them.
- `uv add`, `uv run`, `uv sync`; commit `uv.lock`.
- pytest: `test_*` functions, `assert`, `pytest.raises`, `parametrize`, and fixtures such as `monkeypatch`.
- Pass dependencies in (environment, HTTP client, model) so tests can swap in fakes.
