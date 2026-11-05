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
    # TODO: read the four variables from `env` (an empty value counts as missing), apply
    #       the defaults, convert AGENT_MAX_TOKENS to a positive int, and raise ConfigError
    #       naming the variable when something is missing or invalid (see the task).
    raise NotImplementedError


def mask(secret: str) -> str:
    """A loggable hint of a secret: 'sk-ant-...a1b2', or '****' when it's short."""
    # TODO: 20 characters or more: the first 7, then "...", then the last 4. Shorter: "****".
    raise NotImplementedError
