from functools import lru_cache
import os
from pathlib import Path
from typing import Any, List, Literal, Optional

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_BACKEND_ENV_FILE = _BACKEND_DIR / ".env"

_INSECURE_SECRET_VALUES = {
    "",
    "dev-only-insecure-change-me-in-production-32chars",
    "change-this-to-a-long-random-secret-key-at-least-32-chars",
}


def normalize_database_url(database_url: str) -> str:
    """Normalize PostgreSQL scheme aliases while preserving SQLite URLs."""
    url = database_url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_BACKEND_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def _apply_vercel_runtime_defaults(self) -> "Settings":
        vercel_env = (os.getenv("VERCEL_ENV") or "").strip().lower()
        if vercel_env == "production":
            if not (os.getenv("ENVIRONMENT") or "").strip() and "ENVIRONMENT" not in self.model_fields_set:
                self.ENVIRONMENT = "production"
            elif vercel_env == "production" and not (os.getenv("ENVIRONMENT") or "").strip():
                self.ENVIRONMENT = "production"
            if "DEBUG" not in os.environ:
                self.DEBUG = False
            if "TRUST_PROXY_HEADERS" not in os.environ:
                self.TRUST_PROXY_HEADERS = True
        return self

    APP_NAME: str = "BriefReady API"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: Literal["text", "json"] = "text"
    CLEANUP_INTERVAL_MINUTES: int = 0
    CSRF_PROTECTION_ENABLED: bool = True

    DATABASE_URL: str = "sqlite:///./briefready.db"
    MONGODB_URL: str = ""
    MONGODB_URI: str = ""
    MONGODB_DB_NAME: str = "briefready"
    MONGODB_CONNECT_TIMEOUT_MS: int = 10000
    MONGODB_SERVER_SELECTION_TIMEOUT_MS: int = 10000
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_RECYCLE_SECONDS: int = 1800

    SECRET_KEY: str = "dev-only-insecure-change-me-in-production-32chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REMEMBER_TOKEN_EXPIRE_MINUTES: int = 43200
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 30
    EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES: int = 1440
    REQUIRE_EMAIL_VERIFICATION: bool = False
    COOKIE_NAME: str = "briefready_access_token"
    REFRESH_COOKIE_NAME: str = "briefready_refresh_token"
    COOKIE_SECURE: Optional[bool] = None
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    COOKIE_DOMAIN: Optional[str] = None
    FRONTEND_APP_URL: str = "http://localhost:3000"

    EMAIL_PROVIDER: Literal["console", "smtp", "disabled"] = "console"
    EMAIL_FROM_ADDRESS: str = "no-reply@briefready.local"
    EMAIL_FROM_NAME: str = "BriefReady"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = ""
    SMTP_USE_TLS: bool = True
    SMTP_STARTTLS: Optional[bool] = None
    SMTP_TIMEOUT_SECONDS: int = 15

    CORS_ORIGINS: str = (
        "http://localhost:3000,http://127.0.0.1:3000,"
        "http://localhost:3001,http://127.0.0.1:3001,"
        "http://localhost:3002,http://127.0.0.1:3002"
    )
    FRONTEND_URL: str = ""
    TRUST_PROXY_HEADERS: bool = False
    ENABLE_API_DOCS: Optional[bool] = None

    MAX_UPLOAD_SIZE_BYTES: int = 5 * 1024 * 1024
    UPLOAD_DIR: str = "./uploads"

    AI_PROVIDER: str = "gemini"
    ALLOW_AI_FALLBACK: bool = True
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    AI_TIMEOUT_SECONDS: int = 30
    AI_MAX_RETRIES: int = 2
    AI_RETRY_BACKOFF_SECONDS: float = 0.5

    AUTH_RATE_LIMIT_PER_MINUTE: int = 30
    AI_RATE_LIMIT_PER_MINUTE: int = 15
    REDIS_URL: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [origin.strip().rstrip("/") for origin in self.CORS_ORIGINS.split(",") if origin.strip()]
        if self.FRONTEND_URL.strip():
            fe_url = self.FRONTEND_URL.strip().rstrip("/")
            if fe_url not in origins:
                origins.append(fe_url)
        if os.getenv("VERCEL"):
            app_url = self.FRONTEND_APP_URL.strip().rstrip("/")
            if app_url and app_url.startswith(("http://", "https://")) and app_url not in origins:
                origins.append(app_url)
            for env_key in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
                host = (os.getenv(env_key) or "").strip().strip("/")
                if host:
                    vercel_origin = host if host.startswith(("http://", "https://")) else f"https://{host}"
                    if vercel_origin not in origins:
                        origins.append(vercel_origin)
        return origins

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    @property
    def cookie_domain(self) -> Optional[str]:
        cleaned = (self.COOKIE_DOMAIN or "").strip()
        return cleaned or None

    @property
    def cookie_secure(self) -> bool:
        if self.COOKIE_SECURE is not None:
            return self.COOKIE_SECURE
        return self.is_production

    @property
    def docs_enabled(self) -> bool:
        if self.ENABLE_API_DOCS is not None:
            return self.ENABLE_API_DOCS
        return not self.is_production

    @property
    def normalized_database_url(self) -> str:
        return normalize_database_url(self.DATABASE_URL)

    @property
    def mongo_uri(self) -> str:
        return (self.MONGODB_URL or self.MONGODB_URI).strip()

    @property
    def upload_path(self) -> Path:
        raw = Path(self.UPLOAD_DIR)
        if (
            not raw.is_absolute()
            and os.getenv("VERCEL")
            and self.UPLOAD_DIR.strip() in {"./uploads", "uploads"}
        ):
            return Path("/tmp/briefready-uploads")
        return raw if raw.is_absolute() else _BACKEND_DIR / raw

    @property
    def effective_smtp_from_email(self) -> str:
        candidate = (self.SMTP_FROM_EMAIL or "").strip()
        if candidate:
            return candidate
        fallback = (self.EMAIL_FROM_ADDRESS or "").strip()
        if fallback and fallback != "no-reply@briefready.local":
            return fallback
        username = (self.SMTP_USERNAME or "").strip()
        if "@" in username:
            return username
        return fallback or "no-reply@briefready.local"

    @property
    def effective_smtp_from_name(self) -> str:
        return (self.SMTP_FROM_NAME or self.EMAIL_FROM_NAME or "BriefReady").strip() or "BriefReady"

    @property
    def effective_smtp_starttls(self) -> bool:
        if self.SMTP_STARTTLS is not None:
            return self.SMTP_STARTTLS
        return self.SMTP_USE_TLS

    @property
    def effective_frontend_base_url(self) -> str:
        base = (self.FRONTEND_APP_URL or "http://localhost:3000").strip().rstrip("/")
        if os.getenv("VERCEL") and base == "http://localhost:3000":
            for env_key in ("VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_BRANCH_URL", "VERCEL_URL"):
                host = (os.getenv(env_key) or "").strip().strip("/")
                if host:
                    return host if host.startswith(("http://", "https://")) else f"https://{host}"
        if self.is_production and base.startswith("http://") and not base.startswith(("http://localhost", "http://127.0.0.1")):
            return "https://" + base[len("http://"):]
        return base

    def validate_smtp_settings(self) -> list[str]:
        """Validate SMTP configuration without raising or exposing credentials."""
        errors: list[str] = []
        host = (self.SMTP_HOST or "").strip()
        if not host:
            errors.append("SMTP_HOST must be configured when EMAIL_PROVIDER=smtp.")
        if not (1 <= int(self.SMTP_PORT) <= 65535):
            errors.append("SMTP_PORT must be between 1 and 65535.")
        if int(self.SMTP_TIMEOUT_SECONDS) < 1:
            errors.append("SMTP_TIMEOUT_SECONDS must be at least 1.")

        is_gmail = host.lower() == "smtp.gmail.com"
        username = (self.SMTP_USERNAME or "").strip()
        password = self.SMTP_PASSWORD or ""
        if is_gmail:
            if not username:
                errors.append("SMTP_USERNAME must be set to your Gmail address when using smtp.gmail.com.")
            elif "@" not in username:
                errors.append("SMTP_USERNAME must be a valid email address when using smtp.gmail.com.")
            if not password.strip():
                errors.append("SMTP_PASSWORD must be configured with a Google App Password when using smtp.gmail.com.")
        elif username and not password.strip():
            errors.append("SMTP_PASSWORD must be provided when SMTP_USERNAME is set.")

        from_email = self.effective_smtp_from_email
        if "@" not in from_email or any(ch.isspace() for ch in from_email):
            errors.append("SMTP_FROM_EMAIL (or EMAIL_FROM_ADDRESS) must be a valid email address.")
        return errors

    def validate_runtime_settings(self) -> None:
        """Fail fast if unsafe placeholder configuration is used in production."""
        if self.COOKIE_SAMESITE == "none" and not self.cookie_secure:
            raise RuntimeError("COOKIE_SAMESITE='none' requires COOKIE_SECURE=true.")

        if self.mongo_uri and not self.mongo_uri.startswith(("mongodb://", "mongodb+srv://")):
            raise RuntimeError("MONGODB_URL must use 'mongodb://' or 'mongodb+srv://' scheme.")

        if not self.is_production:
            return

        errors: list[str] = []
        if not self.mongo_uri:
            errors.append("MONGODB_URL must be configured when ENVIRONMENT=production.")
        if not self.MONGODB_DB_NAME.strip():
            errors.append("MONGODB_DB_NAME must not be empty.")
        secret = self.SECRET_KEY.strip()
        if (
            secret in _INSECURE_SECRET_VALUES
            or secret.startswith(("dev-only-", "change-this-", "pytest-"))
            or len(secret.encode("utf-8")) < 32
        ):
            errors.append("SECRET_KEY must be replaced with a random secret of at least 32 bytes.")

        if self.DEBUG:
            errors.append("DEBUG must be false when ENVIRONMENT=production.")

        origins = self.cors_origin_list
        if not origins:
            errors.append("CORS_ORIGINS must define at least one explicit frontend origin.")
        elif "*" in origins:
            errors.append("CORS_ORIGINS cannot include wildcard '*' with credentialed requests.")

        if self.EMAIL_PROVIDER.strip().lower() == "smtp":
            errors.extend(self.validate_smtp_settings())

        if errors:
            raise RuntimeError("Invalid production configuration: " + " ".join(errors))


@lru_cache
def get_settings() -> Settings:
    return Settings()
