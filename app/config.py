from functools import lru_cache
import secrets

from pydantic_settings import BaseSettings, SettingsConfigDict

_DEVELOPMENT_SESSION_SECRET = secrets.token_urlsafe(48)


class Settings(BaseSettings):
    app_env: str = "development"
    llm_api_key: str = ""
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    max_upload_mb: int = 5
    llm_model: str = "claude-haiku-5-5"
    hirescreen_data_file: str = "data/hire_screen.json"
    cors_origins: str = ""
    database_url: str = "sqlite:///./data/hire_screen.db"
    session_secret_key: str = ""
    session_max_age_seconds: int = 60 * 60 * 12
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def effective_session_secret(self) -> str:
        if self.session_secret_key:
            if self.app_env.lower() != "development" and len(self.session_secret_key) < 32:
                raise ValueError("SESSION_SECRET_KEY must contain at least 32 characters")
            return self.session_secret_key
        if self.app_env.lower() == "development":
            return _DEVELOPMENT_SESSION_SECRET
        raise ValueError("SESSION_SECRET_KEY must be set outside development")


@lru_cache
def get_settings() -> Settings:
    return Settings()
