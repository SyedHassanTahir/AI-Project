"""Application settings loaded from environment variables."""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SUPPORTED_LANGUAGES = ("python", "cpp", "java", "javascript", "c")


class Settings(BaseSettings):
    """Typed runtime configuration for the FastAPI backend."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "Online Code Judge Platform"

    database_url: str = "sqlite:///./ocj_dev.db"
    redis_url: str = ""

    session_secret: str = "dev-only-session-secret-change-in-prod"
    session_ttl_hours: int = 24
    session_cookie_name: str = "ocj_session"
    csrf_cookie_name: str = "ocj_csrf"
    cookie_secure: bool = False
    cors_origins: str = "http://localhost:3000"

    login_max_attempts: int = 5
    login_lockout_seconds: int = 900

    admin_email: str = "admin@ocj.example.com"
    admin_password: str = ""

    email_transport: str = "smtp"  # "smtp" | "fake"
    smtp_host: str = "mailpit"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@ocj.example.com"
    smtp_tls: bool = False

    runner_url: str = "http://runner:9000"
    next_public_app_url: str = "http://localhost:3000"

    ai_provider: str = "mock"  # "mock" | "gemini" | "openai" | "groq" | "ollama"
    ai_api_key: str = ""
    ai_model: str = "mock-judge-v1"
    max_runs_per_minute: int = 15

    @field_validator("cors_origins")
    @classmethod
    def _strip_cors(cls, value: str) -> str:
        return value.strip()

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()

