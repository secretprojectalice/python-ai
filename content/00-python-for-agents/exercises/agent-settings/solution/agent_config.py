"""Load the agent's settings from environment variables, validated and with secrets hidden."""

from collections.abc import Mapping

from pydantic import BaseModel, SecretStr

DEFAULT_MODEL = "claude-haiku-5-5"
DEFAULT_MAX_TOKENS = 1024


class ConfigError(Exception):
    """The environment is missing a setting or has an invalid one."""


class Settings(BaseModel):
    model: str
    max_tokens: int
    anthropic_api_key: SecretStr
    tavily_api_key: SecretStr | None = None


def load_settings(env: Mapping[str, str]) -> Settings:
    """Build Settings from AGENT_MODEL, AGENT_MAX_TOKENS, ANTHROPIC_API_KEY, TAVILY_API_KEY."""
    api_key = env.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise ConfigError("ANTHROPIC_API_KEY is not set")

    raw_max_tokens = env.get("AGENT_MAX_TOKENS") or str(DEFAULT_MAX_TOKENS)
    try:
        max_tokens = int(raw_max_tokens)
    except ValueError:
        max_tokens = 0
    if max_tokens <= 0:
        raise ConfigError(f"AGENT_MAX_TOKENS must be a positive integer, got {raw_max_tokens!r}")

    return Settings(
        model=env.get("AGENT_MODEL") or DEFAULT_MODEL,
        max_tokens=max_tokens,
        anthropic_api_key=SecretStr(api_key),
        tavily_api_key=SecretStr(tavily) if (tavily := env.get("TAVILY_API_KEY")) else None,
    )


def mask(secret: str) -> str:
    """A loggable hint of a secret: 'sk-ant-...a1b2', or '****' when it's short."""
    if len(secret) < 20:
        return "****"
    return f"{secret[:7]}...{secret[-4:]}"
