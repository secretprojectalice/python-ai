import os

import pytest
from agent_config import ConfigError, load_settings, mask

KEY = "sk-ant-api03-Xq7v9LmN2pR4tY6wZ8bC-a1b2"


def test_defaults() -> None:
    settings = load_settings({"ANTHROPIC_API_KEY": KEY})
    assert settings.model == "claude-haiku-5-5"
    assert settings.max_tokens == 1024
    assert settings.anthropic_api_key.get_secret_value() == KEY
    assert settings.tavily_api_key is None


def test_values_from_the_environment() -> None:
    settings = load_settings(
        {
            "ANTHROPIC_API_KEY": KEY,
            "AGENT_MODEL": "claude-sonnet-5-5",
            "AGENT_MAX_TOKENS": "2048",
            "TAVILY_API_KEY": "tvly-123",
        }
    )
    assert settings.model == "claude-sonnet-5-5"
    assert settings.max_tokens == 2048, "environment values are strings: convert to int"
    assert settings.tavily_api_key is not None
    assert settings.tavily_api_key.get_secret_value() == "tvly-123"


def test_empty_values_count_as_missing() -> None:
    settings = load_settings({"ANTHROPIC_API_KEY": KEY, "AGENT_MODEL": "", "TAVILY_API_KEY": ""})
    assert settings.model == "claude-haiku-5-5"
    assert settings.tavily_api_key is None


@pytest.mark.parametrize("env", [{}, {"ANTHROPIC_API_KEY": ""}], ids=["absent", "empty"])
def test_missing_api_key_is_a_config_error(env: dict[str, str]) -> None:
    with pytest.raises(ConfigError, match="ANTHROPIC_API_KEY"):
        load_settings(env)


@pytest.mark.parametrize("bad", ["lots", "0", "-5", "1.5"])
def test_invalid_max_tokens_is_a_config_error(bad: str) -> None:
    with pytest.raises(ConfigError, match="AGENT_MAX_TOKENS"):
        load_settings({"ANTHROPIC_API_KEY": KEY, "AGENT_MAX_TOKENS": bad})


def test_the_key_never_shows_when_printed() -> None:
    settings = load_settings({"ANTHROPIC_API_KEY": KEY, "TAVILY_API_KEY": "tvly-secret-value"})
    for text in (str(settings), repr(settings), str(settings.model_dump())):
        assert KEY not in text
        assert "tvly-secret-value" not in text


def test_reads_the_real_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    monkeypatch.setenv("AGENT_MAX_TOKENS", "300")
    assert load_settings(os.environ).max_tokens == 300


@pytest.mark.parametrize(
    ("secret", "expected"),
    [
        (KEY, "sk-ant-...a1b2"),
        ("abcdefghijklmnopqrst", "abcdefg...qrst"),
        ("short-key", "****"),
        ("", "****"),
    ],
)
def test_mask(secret: str, expected: str) -> None:
    assert mask(secret) == expected
