"""Configuration from environment variables (`.env` at the project root)."""
from __future__ import annotations

import json
import os
from urllib.parse import quote_plus


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "si", "sí"}


def _int(name: str, default: int) -> int:
    value = os.getenv(name)
    return int(value) if value and value.strip() else default


def database_url(db_name: str | None = None) -> str:
    """DATABASE_URL wins; otherwise the URL is built from the POSTGRES_* parts."""
    explicit = os.getenv("DATABASE_URL")
    if explicit and not db_name:
        return explicit
    user = os.getenv("POSTGRES_USER", "unihub")
    password = quote_plus(os.getenv("POSTGRES_PASSWORD", ""))
    host = os.getenv("POSTGRES_HOST", "localhost")
    port = os.getenv("POSTGRES_PORT", "5432")
    name = db_name or os.getenv("POSTGRES_DB", "unihub")
    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{name}"


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY", "")
    API_PREFIX = "/api"
    # Reverse proxies in front of the API (0 = direct). Enables ProxyFix.
    TRUSTED_PROXIES = _int("TRUSTED_PROXIES", 0)

    SQLALCHEMY_DATABASE_URI = database_url()
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Bulk imports arrive as small chunks (see services/bulk_import_service.py),
    # never as one giant request, so this only needs to clear one chunk's size.
    MAX_CONTENT_LENGTH = _int("MAX_CONTENT_LENGTH_MB", 24) * 1024 * 1024

    SESSION_COOKIE_NAME = "unihub_session"
    CSRF_COOKIE_NAME = "unihub_csrf"
    CSRF_HEADER_NAME = "X-CSRF-Token"
    SESSION_COOKIE_SECURE = _bool("SESSION_COOKIE_SECURE", False)
    SESSION_TTL_HOURS = _int("SESSION_TTL_HOURS", 12)

    # Account switcher that signs in as any user WITHOUT a password; it also needs debug mode. Turn it off for real users.
    DEV_ACCOUNT_SWITCH = _bool("DEV_ACCOUNT_SWITCH", True)
    ACTIVATION_CODE_REQUIRED = _bool("ACTIVATION_CODE_REQUIRED", True)
    ACTIVATION_CODE_TTL_DAYS = _int("ACTIVATION_CODE_TTL_DAYS", 30)
    # Outgoing mail (credentials of new accounts). Empty SMTP_HOST/USER/PASSWORD = e-mail is not configured.
    SMTP_HOST = os.getenv("SMTP_HOST", "")
    SMTP_PORT = _int("SMTP_PORT", 587)
    SMTP_USER = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM = os.getenv("SMTP_FROM", "")
    SMTP_SECURITY = os.getenv("SMTP_SECURITY", "starttls").lower()
    # Demo/staging safety valve: every credentials e-mail actually lands here instead of whatever
    # contact e-mail was typed in (often fake while testing, which otherwise bounces back at the
    # sender). The UI still reports the address it was meant for. Empty = send to the real address.
    MAIL_TEST_REDIRECT_TO = os.getenv("MAIL_TEST_REDIRECT_TO", "")
    # Public address of the web app, used for the link inside e-mails.
    APP_PUBLIC_URL = os.getenv("APP_PUBLIC_URL", "http://localhost:4200")
    # Video rooms are built in. ICE_SERVERS: JSON list of STUN/TURN servers (empty = same machine / LAN only);
    # WS_ALLOWED_ORIGINS: extra browser origins allowed to open a room socket (the page's own host always is).
    ROOM_MAX_PEERS = _int("ROOM_MAX_PEERS", 12)
    ICE_SERVERS = json.loads(os.getenv("ICE_SERVERS", "[]") or "[]")
    # Self-hosted TURN relay (e.g. coturn --use-auth-secret): TURN_URLS is the list of turn: URIs, and
    # TURN_SECRET is its static-auth-secret. Each client gets a time-limited username/credential derived
    # from the secret (see room_hub.ice_servers) instead of one permanent pair shipped to every browser.
    TURN_SECRET = os.getenv("TURN_SECRET", "")
    TURN_URLS = json.loads(os.getenv("TURN_URLS", "[]") or "[]")
    # Demo switch: lets Admisiones skip the document/face photos. Off unless the environment turns it on.
    ADMISSIONS_ALLOW_SKIP_PHOTOS = os.getenv("ADMISSIONS_ALLOW_SKIP_PHOTOS", "").lower() in {"1", "true"}
    WS_ALLOWED_ORIGINS = [o.strip() for o in os.getenv("WS_ALLOWED_ORIGINS", "").split(",") if o.strip()]
    # Nivelación: how many lost required subjects can be retaken alongside the next semester, and the extra price (COP) per credit.
    NIVELACION_MAX_SUBJECTS = _int("NIVELACION_MAX_SUBJECTS", 2)
    NIVELACION_PRICE_PER_CREDIT = _int("NIVELACION_PRICE_PER_CREDIT", 150000)
    MAX_FAILED_LOGINS = _int("MAX_FAILED_LOGINS", 5)
    LOCKOUT_MINUTES = _int("LOCKOUT_MINUTES", 15)


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    # Development conveniences: on by default here, each one can be turned off from .env.
    ADMISSIONS_ALLOW_SKIP_PHOTOS = _bool("ADMISSIONS_ALLOW_SKIP_PHOTOS", True)
    WS_ALLOWED_ORIGINS = BaseConfig.WS_ALLOWED_ORIGINS + ["http://localhost:4200", "http://127.0.0.1:4200"]


class TestingConfig(BaseConfig):
    TESTING = True
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URL") or database_url(
        f"{os.getenv('POSTGRES_DB', 'unihub')}_test"
    )


class ProductionConfig(BaseConfig):
    DEBUG = False


_CONFIGS = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(name: str | None = None) -> type[BaseConfig]:
    key = name or os.getenv("UNIHUB_ENV", "development")
    return _CONFIGS.get(key, DevelopmentConfig)
