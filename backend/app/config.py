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
    anthropic_api_url: str = "https://api.anthropic.com"  # upstream of the LLM proxy
    tavily_api_url: str = "https://api.tavily.com"  # upstream of the proxy's /tavily routes
    # LLM proxy: its own port, served from the backend process (sandboxes reach only this).
    llm_proxy_enabled: bool = True
    llm_proxy_host: str = "127.0.0.1"
    llm_proxy_port: int = 8001
    # Sandbox networking: internal network (no internet) + a gateway relaying to the proxy.
    sandbox_network: str = "academy-sandbox"
    sandbox_host_alias: str = "host.containers.internal"  # Docker Desktop: host.docker.internal
    # Developer tools (/api/debug: reset profile/progress). Turn off before any shared deploy.
    debug_tools: bool = True

    @property
    def gateway_name(self) -> str:
        return f"academy-llm-gateway-{self.llm_proxy_port}"

    @property
    def sandbox_llm_base_url(self) -> str:
        """How learner code inside the sandbox reaches the LLM proxy."""
        return f"http://{self.gateway_name}:8080"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from env
