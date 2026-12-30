"""Application settings for Swiggy CampusOS."""
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_prefix="CAMPUSOS_",
        env_file=str(BASE_DIR / ".env"),
        extra="ignore",
    )

    app_name: str = "Swiggy CampusOS"
    env: str = "development"
    host: str = "127.0.0.1"
    port: int = 8000
    database_url: str = f"sqlite:///{(BASE_DIR / 'backend' / 'data' / 'campusos.db').as_posix()}"
    jwt_secret: str = "dev-only-change-before-staging-campusos-secret-key"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7
    demo_seed: bool = True

    ai_provider: str = "none"
    ai_api_key: str = ""
    ai_base_url: str = ""
    ai_model: str = ""
    ai_rate_limit_per_min: int = 20

    weather_provider: str = "none"
    weather_api_key: str = ""

    @property
    def is_ai_configured(self) -> bool:
        return self.ai_provider.lower() not in {"", "none"} and bool(self.ai_api_key.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
