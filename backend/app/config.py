from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    app_secret_key: str  # Fernet key: encrypts learners' API keys at rest
    database_url: str = "sqlite:///./data/app.db"
    content_dir: Path = Path(__file__).resolve().parents[2] / "content"
    data_dir: Path = Path(__file__).resolve().parents[1] / "data"  # workspaces, run outputs
    sandbox_image: str = "platform-sandbox:dev"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from env
