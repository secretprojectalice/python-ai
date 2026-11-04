"""Checks that a provider accepts an API key before we store it."""

from typing import Protocol

import httpx

from app.schemas import Provider

ANTHROPIC_MODELS_URL = "https://api.anthropic.com/v1/models"


class InvalidKeyError(Exception):
    pass


class KeyValidator(Protocol):
    async def __call__(self, provider: Provider, key: str) -> None: ...


async def validate_key(provider: Provider, key: str) -> None:
    """Raise InvalidKeyError if the provider rejects the key."""
    if provider is Provider.anthropic:
        # Listing models costs no tokens: a cheap way to verify the key.
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                ANTHROPIC_MODELS_URL,
                headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
            )
        if response.status_code in (401, 403):
            raise InvalidKeyError("Anthropic rejected this API key.")
        response.raise_for_status()
    # Tavily: non-empty check only for now (enforced by the schema).
