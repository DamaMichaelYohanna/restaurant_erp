"""
Development settings.

Extends base.py with developer-friendly overrides:
  - DEBUG on
  - SQLite/local Postgres allowed
  - Console email backend
  - Django Debug Toolbar
  - Relaxed CORS
"""

from .base import *  # noqa: F401, F403
from .base import INSTALLED_APPS, MIDDLEWARE

from decouple import config

# ─── Core ─────────────────────────────────────────────────────────────────────

DEBUG: bool = True

ALLOWED_HOSTS: list[str] = ["localhost", "127.0.0.1", "0.0.0.0"]

# ─── Database ─────────────────────────────────────────────────────────────────
DATABASES: dict = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# ─── Email ────────────────────────────────────────────────────────────────────
# Print emails to the console in development — no SMTP required.

EMAIL_BACKEND: str = "django.core.mail.backends.console.EmailBackend"

# ─── CORS ─────────────────────────────────────────────────────────────────────
# Allow everything locally during development.

CORS_ALLOW_ALL_ORIGINS: bool = True

# ─── Debug Toolbar ────────────────────────────────────────────────────────────

INTERNAL_IPS: list[str] = config(
    "INTERNAL_IPS",
    default="127.0.0.1",
    cast=lambda v: [s.strip() for s in v.split(",")],
)

INSTALLED_APPS = INSTALLED_APPS + [
    "debug_toolbar",
    "django_extensions",
]

MIDDLEWARE = [
    "debug_toolbar.middleware.DebugToolbarMiddleware",  # Must be first
    *MIDDLEWARE,
]

DEBUG_TOOLBAR_CONFIG: dict = {
    "SHOW_TOOLBAR_CALLBACK": lambda request: DEBUG,
    "SHOW_COLLAPSED": True,
}

# ─── Logging ──────────────────────────────────────────────────────────────────
# Verbose logging in development for easier tracing.

LOGGING: dict = {  # type: ignore[assignment]
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "dev": {
            "format": "[{asctime}] {levelname:<8} {name}: {message}",
            "style": "{",
            "datefmt": "%H:%M:%S",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "dev",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "DEBUG",
    },
    "loggers": {
        "django.db.backends": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "apps": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
    },
}
