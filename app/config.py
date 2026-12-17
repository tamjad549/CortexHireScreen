from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    llm_api_key: str = ""
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    max_upload_mb: int = 5
    llm_model: str = "claude-haiku-5-5"
    hirescreen_data_file: str = "data/hire_screen.json"
    cors_origins: str = "*"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
