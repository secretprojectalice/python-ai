---
id: m0-agent-settings
lesson: m0-config
title: Load agent settings
timeout_s: 30
hints:
  - "Use `env.get(\"NAME\")` and treat both `None` and `\"\"` as missing: `env.get(\"AGENT_MODEL\") or DEFAULT_MODEL`."
  - "For `AGENT_MAX_TOKENS`, wrap `int(raw)` in `try` / `except ValueError` (`int(\"1.5\")` fails too), then check `> 0`. In both failure cases, `raise ConfigError(f\"AGENT_MAX_TOKENS must be a positive integer, got {raw!r}\")`."
  - "Pass plain strings to `Settings(...)`: Pydantic wraps them in `SecretStr` for you. For `mask`: `if len(secret) < 20: return \"****\"`, else `f\"{secret[:7]}...{secret[-4:]}\"`."
---
Give the Research Assistant a proper config: read from the environment, validated at startup, and never leaking a key.

Edit **`agent_config.py`** (the `Settings` model and `ConfigError` are given) and implement:

1. `load_settings(env)`, where `env` is a mapping such as `os.environ`:

   | Variable | Setting | If missing |
   |---|---|---|
   | `ANTHROPIC_API_KEY` | `anthropic_api_key` | raise `ConfigError` naming the variable |
   | `AGENT_MODEL` | `model` | `"claude-haiku-5-5"` |
   | `AGENT_MAX_TOKENS` | `max_tokens`, a positive `int` | `1024` |
   | `TAVILY_API_KEY` | `tavily_api_key` | `None` |

   An **empty** value counts as missing. A `AGENT_MAX_TOKENS` that isn't a positive integer raises `ConfigError` naming `AGENT_MAX_TOKENS`.
2. `mask(secret)`: a hint you can safely log. For 20 characters or more, the first 7, then `...`, then the last 4 (`sk-ant-...a1b2`); for anything shorter, `****`.

**Run** loads the settings from the run's real environment (the platform injects a temporary key), then tries a few broken environments. **Check** runs the hidden tests.
