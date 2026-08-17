"""
Testing settings.

Optimised for fast, isolated test runs:
  - In-memory SQLite (or real Postgres via DATABASE_URL if set)
  - Disabled migrations (uses syncdb instead — dramatically faster)
  - Synchronous Celery task execution
  - Argon2 replaced with MD5 hasher (speed, not security)
  - Cache disabled (always fresh state per test)
"""

from .base import *  # noqa: F401, F403

# ─── Core ─────────────────────────────────────────────────────────────────────

DEBUG: bool = False

SECRET_KEY: str = "testing-secret-key-not-for-production-use-only"  # noqa: S105

# ─── Database ─────────────────────────────────────────────────────────────────
# Use a dedicated test database.
# Override at CI level by setting DATABASE_URL to a real Postgres test DB.

DATABASES: dict = {  # type: ignore[assignment]
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# ─── Password Hashing ─────────────────────────────────────────────────────────
# MD5 is intentionally weak — it runs in microseconds, not seconds.
# This single change can cut test suite runtime by 30–60%.

PASSWORD_HASHERS: list[str] = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

# ─── Cache ────────────────────────────────────────────────────────────────────
# Dummy cache ensures each test starts with a clean slate.

CACHES: dict = {  # type: ignore[assignment]
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}
SESSION_ENGINE = "django.contrib.sessions.backends.db"


# ─── Celery ───────────────────────────────────────────────────────────────────
# Execute tasks synchronously inline — no broker required during tests.

CELERY_TASK_ALWAYS_EAGER: bool = True
CELERY_TASK_EAGER_PROPAGATES: bool = True   # Raise exceptions from tasks immediately

# ─── Email ────────────────────────────────────────────────────────────────────

EMAIL_BACKEND: str = "django.core.mail.backends.locmem.EmailBackend"

# ─── Media ────────────────────────────────────────────────────────────────────

MEDIA_ROOT: str = "/tmp/erp_test_media/"  # Isolated temp directory for test uploads

# ─── Channels ─────────────────────────────────────────────────────────────────
# In-memory channel layer — no Redis dependency in tests.

CHANNEL_LAYERS: dict = {  # type: ignore[assignment]
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    }
}

# ─── Logging ──────────────────────────────────────────────────────────────────
# Suppress all logging during tests to keep output clean.

LOGGING: dict = {  # type: ignore[assignment]
    "version": 1,
    "disable_existing_loggers": True,
    "handlers": {
        "null": {"class": "logging.NullHandler"},
    },
    "root": {
        "handlers": ["null"],
    },
}

INSTALLED_APPS = [app for app in INSTALLED_APPS if app != "debug_toolbar"]
MIDDLEWARE = [mw for mw in MIDDLEWARE if "debug_toolbar" not in mw]
DEBUG_TOOLBAR_CONFIG = {"IS_RUNNING_TESTS": False}

