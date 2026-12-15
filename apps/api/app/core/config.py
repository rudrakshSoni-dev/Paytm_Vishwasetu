from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: str = "development"

    # Supabase
    supabase_url: str
    supabase_service_role_key: str
    # Legacy HS256 projects sign JWTs with this secret; newer projects use asymmetric JWKS.
    supabase_jwt_secret: str | None = None
    database_url: str = Field(
        description="Postgres URL (postgresql://...) — direct or session pooler"
    )
    documents_bucket: str = "documents"

    # Gemini (Google AI Studio key)
    gemini_api_key: str = ""
    gemini_model_router: str = "gemini-3.5-flash-lite"
    gemini_model_reasoning: str = "gemini-3.6-flash"
    gemini_model_vision: str = "gemini-3.6-flash"
    # Used when the tier's model is overloaded (429/5xx after retries).
    gemini_model_fallback: str = "gemini-3.1-flash-lite"
    # minimal | low | medium | high; models that reject a level run with their default.
    gemini_thinking_router: str = "minimal"
    gemini_thinking_reasoning: str = "low"
    gemini_thinking_vision: str = "minimal"

    # HTTP
    cors_origins: list[str] = ["http://localhost:3100"]
    cron_secret: str = "change-me"
    max_upload_mb: int = 10

    # Only used by `python -m app.demo_seed`.
    demo_password: str = ""

    @property
    def async_database_url(self) -> str:
        url = self.database_url
        for prefix in ("postgresql://", "postgres://"):
            if url.startswith(prefix):
                return "postgresql+asyncpg://" + url[len(prefix) :]
        return url

    @property
    def jwks_url(self) -> str:
        return f"{self.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"

    @property
    def jwt_issuer(self) -> str:
        return f"{self.supabase_url.rstrip('/')}/auth/v1"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
