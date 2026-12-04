from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./storyforge.db"
    cors_origins: list[str] = ["http://localhost:5173"]

    # LLM generation is optional; without a key the rule-based generator is used
    llm_provider: str = "auto"  # auto | anthropic | openai | gemini | rules
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-haiku-5-5"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4.1-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.6-flash"
    llm_timeout_s: float = 60.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
