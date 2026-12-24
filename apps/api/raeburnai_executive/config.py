from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RAEBURNAI_", env_file=".env", extra="ignore")

    env: str = "development"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    web_url: str = "http://localhost:3000"
    api_url: str = "http://localhost:8000"
    secret_key: str | None = None
    # Multi-customer mode: JSON object mapping each API key to the one organisation it may access.
    tenant_keys_json: str | None = None
    # Only trust X-Forwarded-For when a reverse proxy you control sets it.
    trust_proxy: bool = False
    database_url: str = "sqlite:///./raeburnai_executive.db"
    redis_url: str = "redis://localhost:6379/0"
    llm_provider: str = "mock"
    router_url: str | None = None
    router_key: str | None = None
    router_timeout: float = 90
    # Demonstration signals. Unset means: only in development and test.
    sample_data: bool | None = None

    @property
    def use_sample_data(self) -> bool:
        if self.sample_data is None:
            return self.env in ("development", "test")
        return self.sample_data


@lru_cache
def get_settings() -> Settings:
    return Settings()
