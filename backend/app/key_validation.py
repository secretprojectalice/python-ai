"""Checks that a provider accepts an API key before we store it."""

from typing import Protocol

import httpx

from app.schemas import Provider

ANTHROPIC_MODELS_URL = "https://api.anthropic.com/v1/models"
TAVILY_USAGE_URL = "https://api.tavily.com/usage"


_transport: httpx.AsyncBaseTransport | None = None  # tests swap in an httpx.MockTransport


class InvalidKeyError(Exception):
    pass


class KeyValidator(Protocol):
    async def __call__(self, provider: Provider, key: str) -> None: ...


async def validate_key(provider: Provider, key: str) -> None:
    """Raise InvalidKeyError if the provider rejects the key."""
    if provider is Provider.anthropic:
        # Listing models costs no tokens: a cheap way to verify the key.
        url, headers, name = (
            ANTHROPIC_MODELS_URL,
            {"x-api-key": key, "anthropic-version": "2023-06-01"},
            "Anthropic",
        )
    else:
        # The usage endpoint reads account info instead of running a search.
        url, headers, name = TAVILY_USAGE_URL, {"authorization": f"Bearer {key}"}, "Tavily"
    async with httpx.AsyncClient(timeout=10, transport=_transport) as client:
        response = await client.get(url, headers=headers)
    if response.status_code in (401, 403):
        raise InvalidKeyError(f"{name} rejected this API key.")
    response.raise_for_status()
