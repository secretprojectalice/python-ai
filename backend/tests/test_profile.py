from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import crypto
from app.db import get_engine
from app.models import ApiKey
from tests.conftest import VALID_KEY


def test_default_profile(client: TestClient) -> None:
    body = client.get("/api/profile").json()
    assert body["role"] == "learner"
    assert body["onboardingCompleted"] is False
    assert body["model"] == "claude-haiku-5-5"
    assert body["monthlyBudgetUsd"] is None
    assert {k["provider"]: k["configured"] for k in body["keys"]} == {
        "anthropic": False,
        "tavily": False,
    }


def test_models_list(client: TestClient) -> None:
    ids = [m["id"] for m in client.get("/api/models").json()]
    assert "claude-haiku-5-5" in ids


def test_update_profile(client: TestClient) -> None:
    body = client.patch(
        "/api/profile",
        json={"displayName": "Dmytro", "model": "claude-sonnet-5-5", "monthlyBudgetUsd": 10},
    ).json()
    assert (body["displayName"], body["model"], body["monthlyBudgetUsd"]) == (
        "Dmytro",
        "claude-sonnet-5-5",
        10,
    )


def test_update_profile_rejects_unknown_model(client: TestClient) -> None:
    assert client.patch("/api/profile", json={"model": "gpt-x"}).status_code == 422


def test_save_key_stores_encrypted_and_masks(client: TestClient) -> None:
    response = client.put("/api/profile/keys/anthropic", json={"key": VALID_KEY})
    assert response.json() == {"provider": "anthropic", "configured": True, "masked": "…a1b2"}

    with Session(get_engine()) as s:
        stored = s.scalars(select(ApiKey)).one()
    assert VALID_KEY.encode() not in stored.ciphertext
    assert crypto.decrypt(stored.ciphertext) == VALID_KEY

    keys = client.get("/api/profile").json()["keys"]
    assert {"provider": "anthropic", "configured": True, "masked": "…a1b2"} in keys


def test_save_key_rejected(client: TestClient) -> None:
    response = client.put("/api/profile/keys/anthropic", json={"key": "sk-ant-bad"})
    assert response.status_code == 422


def test_delete_key(client: TestClient) -> None:
    client.put("/api/profile/keys/anthropic", json={"key": VALID_KEY})
    assert client.delete("/api/profile/keys/anthropic").status_code == 204
    keys = client.get("/api/profile").json()["keys"]
    assert all(not k["configured"] for k in keys)
