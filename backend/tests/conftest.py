from collections.abc import Iterator
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.config import get_settings
from app.content import get_course
from app.db import get_engine
from app.deps import get_key_validator, get_sandbox
from app.key_validation import InvalidKeyError
from app.main import app
from app.runs import get_run_manager
from app.schemas import Provider
from tests.fake_sandbox import FakeSandbox

VALID_KEY = "sk-ant-test-valid-a1b2"
FIXTURE_CONTENT = Path(__file__).parent / "fixtures" / "content"


async def fake_validator(provider: Provider, key: str) -> None:
    if key != VALID_KEY and provider is Provider.anthropic:
        raise InvalidKeyError("Anthropic rejected this API key.")


@pytest.fixture
def sandbox() -> FakeSandbox:
    return FakeSandbox()


@pytest.fixture
def client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sandbox: FakeSandbox
) -> Iterator[TestClient]:
    monkeypatch.setenv("APP_SECRET_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/test.db")
    monkeypatch.setenv("CONTENT_DIR", str(FIXTURE_CONTENT))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LLM_PROXY_ENABLED", "false")
    _clear_caches()
    app.dependency_overrides[get_key_validator] = lambda: fake_validator
    app.dependency_overrides[get_sandbox] = lambda: sandbox
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    _clear_caches()


def _clear_caches() -> None:
    get_settings.cache_clear()
    get_engine.cache_clear()
    get_course.cache_clear()
    get_run_manager.cache_clear()
