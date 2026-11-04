"""API request/response models. FastAPI generates the OpenAPI contract from these."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    """camelCase on the wire, snake_case in Python."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Provider(StrEnum):
    anthropic = "anthropic"
    tavily = "tavily"


class Role(StrEnum):
    learner = "learner"
    mentor = "mentor"


class ModelInfo(ApiModel):
    id: str
    name: str
    note: str


class ApiKeyStatus(ApiModel):
    provider: Provider
    configured: bool
    masked: str | None = Field(default=None, examples=["…a1b2"])


class ApiKeyIn(ApiModel):
    key: str = Field(min_length=1)


class Profile(ApiModel):
    display_name: str
    role: Role
    onboarding_completed: bool
    model: str
    monthly_budget_usd: float | None = Field(description="Soft warning threshold, per month")
    keys: list[ApiKeyStatus]


class ProfileUpdate(ApiModel):
    display_name: str | None = Field(default=None, min_length=1)
    onboarding_completed: bool | None = None
    model: str | None = None
    monthly_budget_usd: float | None = Field(default=None, ge=0)
