"""
Production settings.

Hardened for live deployments:
  - DEBUG off
  - Strict security headers
  - WhiteNoise for static files
  - Sentry error tracking
  - Structured file logging
  - HTTPS enforcement
"""

from .base import *  # noqa: F401, F403
from .base import INSTALLED_APPS, MIDDLEWARE

from decouple import Csv, config

# ─── Core ─────────────────────────────────────────────────────────────────────

DEBUG: bool = False

ALLOWED_HOSTS: list[str] = config("ALLOWED_HOSTS", cast=Csv())

# ─── Static Files — WhiteNoise ────────────────────────────────────────────────

INSTALLED_APPS = ["whitenoise.runserver_nostatic"] + INSTALLED_APPS  # type: ignore[assignment]

MIDDLEWARE = [
    MIDDLEWARE[0],                                 # SecurityMiddleware stays first
    "whitenoise.middleware.WhiteNoiseMiddleware",  # Immediately after Security
    *MIDDLEWARE[1:],
]

STATICFILES_STORAGE: str = "whitenoise.storage.CompressedManifestStaticFilesStorage"

# ─── Security Headers ─────────────────────────────────────────────────────────

SECURE_SSL_REDIRECT: bool = config("SECURE_SSL_REDIRECT", default=True, cast=bool)
SECURE_HSTS_SECONDS: int = 31536000       # 1 year
SECURE_HSTS_INCLUDE_SUBDOMAINS: bool = True
SECURE_HSTS_PRELOAD: bool = True
SECURE_CONTENT_TYPE_NOSNIFF: bool = True
SECURE_BROWSER_XSS_FILTER: bool = True

SESSION_COOKIE_SECURE: bool = True
SESSION_COOKIE_HTTPONLY: bool = True
SESSION_COOKIE_SAMESITE: str = "Lax"

CSRF_COOKIE_SECURE: bool = True
CSRF_COOKIE_HTTPONLY: bool = True
CSRF_COOKIE_SAMESITE: str = "Strict"

X_FRAME_OPTIONS: str = "DENY"

# ─── CORS ─────────────────────────────────────────────────────────────────────

CORS_ALLOW_ALL_ORIGINS: bool = False
CORS_ALLOWED_ORIGINS: list[str] = config(
    "CORS_ALLOWED_ORIGINS",
    default="",
    cast=Csv(),
)

# ─── Sentry ───────────────────────────────────────────────────────────────────

_SENTRY_DSN: str = config("SENTRY_DSN", default="")

if _SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.celery import CeleryIntegration
    from sentry_sdk.integrations.django import DjangoIntegration
    from sentry_sdk.integrations.redis import RedisIntegration

    sentry_sdk.init(
        dsn=_SENTRY_DSN,
        integrations=[
            DjangoIntegration(transaction_style="url"),
            CeleryIntegration(monitor_beat_tasks=True),
            RedisIntegration(),
        ],
        traces_sample_rate=0.1,   # 10% of transactions for performance monitoring
        send_default_pii=False,   # GDPR — never send PII to Sentry
        environment="production",
    )

# ─── Email ────────────────────────────────────────────────────────────────────

EMAIL_BACKEND: str = "django.core.mail.backends.smtp.EmailBackend"

# ─── Logging ──────────────────────────────────────────────────────────────────
# JSON-structured logs suitable for aggregation (Datadog, Loki, CloudWatch, etc.)

LOGGING: dict = {  # type: ignore[assignment]
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "format": '{"time":"%(asctime)s","level":"%(levelname)s","name":"%(name)s","message":"%(message)s"}',
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "WARNING",
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
        "apps": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "celery": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
    },
}
