"""Run me: load settings from this run's real environment, then from a few broken ones."""

import os

from agent_config import ConfigError, Settings, load_settings, mask


def show(settings: Settings) -> None:
    tavily = settings.tavily_api_key
    print(f"  model:             {settings.model}")
    print(f"  max_tokens:        {settings.max_tokens}")
    print(f"  anthropic_api_key: {mask(settings.anthropic_api_key.get_secret_value())}")
    print(f"  tavily_api_key:    {mask(tavily.get_secret_value()) if tavily else '(not set)'}")
    print(f"  print(settings):   {settings}")


# The platform gives every Run a temporary ANTHROPIC_API_KEY (a run token, not your real
# key) that only works through its LLM proxy.
print("This run's environment:")
show(load_settings(os.environ))

broken = {
    "no key": {},
    "empty key": {"ANTHROPIC_API_KEY": ""},
    "bad max_tokens": {"ANTHROPIC_API_KEY": "sk-test", "AGENT_MAX_TOKENS": "lots"},
}
for label, env in broken.items():
    try:
        load_settings(env)
        print(f"\n{label}: loaded?! It should have failed.")
    except ConfigError as e:
        print(f"\n{label}: ConfigError: {e}")
