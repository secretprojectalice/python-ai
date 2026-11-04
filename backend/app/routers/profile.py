from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy.orm import Session

from app import crypto
from app.catalog import MODEL_IDS, MODELS
from app.deps import CurrentUser, KeyValidatorDep, SessionDep
from app.key_validation import InvalidKeyError
from app.llm.tracing import month_spend
from app.models import ApiKey, User
from app.schemas import ApiKeyIn, ApiKeyStatus, ModelInfo, Profile, ProfileUpdate, Provider, Role

router = APIRouter(tags=["profile"])


def _key_statuses(user: User) -> list[ApiKeyStatus]:
    stored = {k.provider: k for k in user.api_keys}
    return [
        ApiKeyStatus(
            provider=p,
            configured=p.value in stored,
            masked=f"…{stored[p.value].last4}" if p.value in stored else None,
        )
        for p in Provider
    ]


def _profile(user: User, session: Session) -> Profile:
    return Profile(
        display_name=user.display_name,
        role=Role(user.role),
        onboarding_completed=user.onboarding_completed,
        model=user.model,
        monthly_budget_usd=user.monthly_budget_usd,
        month_spend_usd=round(month_spend(session, user.id), 6),
        keys=_key_statuses(user),
    )


@router.get("/models")
def list_models() -> list[ModelInfo]:
    return MODELS


@router.get("/profile")
def get_profile(user: CurrentUser, session: SessionDep) -> Profile:
    return _profile(user, session)


@router.patch("/profile")
def update_profile(update: ProfileUpdate, user: CurrentUser, session: SessionDep) -> Profile:
    changes = update.model_dump(exclude_unset=True)
    if "model" in changes and changes["model"] not in MODEL_IDS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Unknown model.")
    for field, value in changes.items():
        setattr(user, field, value)
    session.commit()
    return _profile(user, session)


@router.put(
    "/profile/keys/{provider}",
    responses={422: {"description": "Key rejected by the provider"}},
)
async def save_key(
    provider: Provider,
    body: ApiKeyIn,
    user: CurrentUser,
    session: SessionDep,
    validate: KeyValidatorDep,
) -> ApiKeyStatus:
    key = body.key.strip()
    try:
        await validate(provider, key)
    except InvalidKeyError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from e

    existing = next((k for k in user.api_keys if k.provider == provider.value), None)
    if existing is None:
        existing = ApiKey(provider=provider.value)
        user.api_keys.append(existing)
    existing.ciphertext = crypto.encrypt(key)
    existing.last4 = key[-4:]
    session.commit()
    return ApiKeyStatus(provider=provider, configured=True, masked=f"…{existing.last4}")


@router.delete("/profile/keys/{provider}", status_code=status.HTTP_204_NO_CONTENT)
def delete_key(provider: Provider, user: CurrentUser, session: SessionDep) -> Response:
    user.api_keys[:] = [k for k in user.api_keys if k.provider != provider.value]
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
