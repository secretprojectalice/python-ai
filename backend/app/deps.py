from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.key_validation import KeyValidator, validate_key
from app.models import User
from app.runs import RunManager, get_run_manager
from app.sandbox.base import Sandbox
from app.sandbox.docker import DockerSandbox

SessionDep = Annotated[Session, Depends(get_session)]


def get_current_user(session: SessionDep) -> User:
    """MVP: the single implicit user seeded by init_db(). Replace with auth later."""
    user = session.scalars(select(User).order_by(User.id).limit(1)).first()
    if user is None:
        raise RuntimeError("Implicit user missing: init_db() did not run.")
    return user


def get_key_validator() -> KeyValidator:
    return validate_key


CurrentUser = Annotated[User, Depends(get_current_user)]
KeyValidatorDep = Annotated[KeyValidator, Depends(get_key_validator)]


@lru_cache
def get_sandbox() -> Sandbox:
    s = get_settings()
    return DockerSandbox(
        image=s.sandbox_image,
        network=s.sandbox_network,
        gateway_name=s.gateway_name,
        gateway_target=f"{s.sandbox_host_alias}:{s.llm_proxy_port}",
    )


SandboxDep = Annotated[Sandbox, Depends(get_sandbox)]
RunManagerDep = Annotated[RunManager, Depends(get_run_manager)]
