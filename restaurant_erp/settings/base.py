"""
Base settings shared by ALL environments.

Rule: Nothing environment-specific lives here.
Every secret, toggle, or host is read from the environment via decouple.
"""

from pathlib import Path

from decouple import Csv, config
from dj_database_url import parse as db_url

# ─── Paths ────────────────────────────────────────────────────────────────────

# Project root  →  restaurant_erp/  (the outer folder with manage.py)
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Django project package  →  restaurant_erp/restaurant_erp/
DJANGO_DIR = BASE_DIR / "restaurant_erp"

# All business domain apps live here  →  restaurant_erp/apps/
APPS_DIR = BASE_DIR / "apps"

# ─── Security ─────────────────────────────────────────────────────────────────

SECRET_KEY: str = config("SECRET_KEY")

DEBUG: bool = config("DEBUG", default=False, cast=bool)

ALLOWED_HOSTS: list[str] = config(
    "ALLOWED_HOSTS",
    default="localhost,127.0.0.1",
    cast=Csv(),
)

# ─── Application Definition ───────────────────────────────────────────────────

DJANGO_APPS: list[str] = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS: list[str] = [
    "rest_framework",
    "rest_framework_simplejwt",
    "django_filters",
    "corsheaders",
    "channels",
    "django_celery_beat",
    "django_celery_results",
]

LOCAL_APPS: list[str] = [
    # Core / shared utilities  — must be first; everything else depends on it
    "apps.common.apps.CommonConfig",
    # Tenant foundation
    "apps.organization.apps.OrganizationConfig",
    # Identity & access
    "apps.authentication.apps.AuthenticationConfig",
    # Supply chain
    "apps.procurement.apps.ProcurementConfig",
    # Stock
    "apps.inventory.apps.InventoryConfig",
    # Kitchen
    "apps.production.apps.ProductionConfig",
    # Menu & costing
    "apps.recipes.apps.RecipesConfig",
    # Front-of-house
    "apps.pos.apps.PosConfig",
    # Ledger
    "apps.finance.apps.FinanceConfig",
    # Analytics
    "apps.reporting.apps.ReportingConfig",
    # KPIs
    "apps.dashboard.apps.DashboardConfig",
    # Alerts
    "apps.notifications.apps.NotificationsConfig",
    # Immutable event log
    "apps.audit.apps.AuditConfig",
]

INSTALLED_APPS: list[str] = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

# ─── Middleware ────────────────────────────────────────────────────────────────
# Order matters — Security → CORS → Session → Common → CSRF → Auth → Messages

MIDDLEWARE: list[str] = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",          # Must be before CommonMiddleware
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Tenant resolution middleware — injected here after auth is resolved
    "apps.organization.middleware.TenantMiddleware",
]

# ─── URL Configuration ────────────────────────────────────────────────────────

ROOT_URLCONF: str = "restaurant_erp.urls"

# ─── Templates ────────────────────────────────────────────────────────────────

TEMPLATES: list[dict] = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],          # Global templates directory
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# ─── WSGI / ASGI ──────────────────────────────────────────────────────────────

WSGI_APPLICATION: str = "restaurant_erp.wsgi.application"
ASGI_APPLICATION: str = "restaurant_erp.asgi.application"

# ─── Database ─────────────────────────────────────────────────────────────────
# All environments parse DATABASE_URL from the environment.
# SQLite is explicitly disallowed in production.

DATABASES: dict = {
    "default": config(
        "DATABASE_URL",
        default="postgres://erp_user:erp_password@localhost:5432/restaurant_erp_dev",
        cast=db_url,
    )
}

# Wrap all database operations in a transaction by default (safety net)
DATABASES["default"]["CONN_MAX_AGE"] = 60  # seconds — persistent connections

# ─── Currency Settings ────────────────────────────────────────────────────────
CURRENCY_CODE: str = "NGN"
CURRENCY_SYMBOL: str = "₦"

# ─── Authentication ───────────────────────────────────────────────────────────

# Point to the custom User model defined in apps.authentication
AUTH_USER_MODEL = "authentication.User"

AUTH_PASSWORD_VALIDATORS: list[dict] = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ─── Internationalization ─────────────────────────────────────────────────────

LANGUAGE_CODE: str = "en-us"
TIME_ZONE: str = "UTC"
USE_I18N: bool = True
USE_TZ: bool = True          # Always store in UTC; convert at display layer

# ─── Static & Media Files ─────────────────────────────────────────────────────

STATIC_URL: str = "/static/"
STATIC_ROOT: Path = BASE_DIR / "staticfiles"
STATICFILES_DIRS: list[Path] = [BASE_DIR / "static"]

MEDIA_URL: str = "/media/"
MEDIA_ROOT: Path = BASE_DIR / "media"

# ─── Default Primary Key ──────────────────────────────────────────────────────
# BigAutoField is fine for relational PKs; we will also use UUIDs as public
# identifiers (exposed via API) on top of integer PKs (used for FK joins).

DEFAULT_AUTO_FIELD: str = "django.db.models.BigAutoField"

# ─── Django REST Framework ────────────────────────────────────────────────────

REST_FRAMEWORK: dict = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "EXCEPTION_HANDLER": "apps.common.exceptions.custom_exception_handler",
}

# ─── SimpleJWT ────────────────────────────────────────────────────────────────

from datetime import timedelta  # noqa: E402 — imported here to keep JWT config co-located

SIMPLE_JWT: dict = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "ALGORITHM": "HS256",
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# ─── CORS ─────────────────────────────────────────────────────────────────────
# Tightened in production.py; kept permissive in development.py.

CORS_ALLOW_ALL_ORIGINS: bool = False
CORS_ALLOWED_ORIGINS: list[str] = []

# ─── Cache (Redis) ────────────────────────────────────────────────────────────

CACHES: dict = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": config("REDIS_URL", default="redis://127.0.0.1:6379/0"),
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
            "IGNORE_EXCEPTIONS": True,     # Graceful degradation if Redis is down
        },
        "KEY_PREFIX": "erp",
        "TIMEOUT": 300,                    # 5 minutes default TTL
    }
}

# ─── Sessions ─────────────────────────────────────────────────────────────────

SESSION_ENGINE: str = "django.contrib.sessions.backends.cache"
SESSION_CACHE_ALIAS: str = "default"

# ─── Celery ───────────────────────────────────────────────────────────────────

CELERY_BROKER_URL: str = config("CELERY_BROKER_URL", default="redis://127.0.0.1:6379/1")
CELERY_RESULT_BACKEND: str = config("CELERY_RESULT_BACKEND", default="redis://127.0.0.1:6379/2")
CELERY_ACCEPT_CONTENT: list[str] = ["json"]
CELERY_TASK_SERIALIZER: str = "json"
CELERY_RESULT_SERIALIZER: str = "json"
CELERY_TIMEZONE: str = TIME_ZONE
CELERY_TASK_TRACK_STARTED: bool = True
CELERY_TASK_TIME_LIMIT: int = 30 * 60         # 30 minutes hard limit per task
CELERY_TASK_SOFT_TIME_LIMIT: int = 25 * 60    # 25 minutes — raises SoftTimeLimitExceeded
CELERY_BEAT_SCHEDULER: str = "django_celery_beat.schedulers:DatabaseScheduler"
CELERY_RESULT_EXTENDED: bool = True            # Store task metadata (args, kwargs, etc.)

# ─── Django Channels ──────────────────────────────────────────────────────────

CHANNEL_LAYERS: dict = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [config("REDIS_URL", default="redis://127.0.0.1:6379/0")],
        },
    },
}

# ─── Email ────────────────────────────────────────────────────────────────────
# Overridden per environment. Default to console for safety.

EMAIL_BACKEND: str = config(
    "EMAIL_BACKEND",
    default="django.core.mail.backends.console.EmailBackend",
)
EMAIL_HOST: str = config("EMAIL_HOST", default="localhost")
EMAIL_PORT: int = config("EMAIL_PORT", default=587, cast=int)
EMAIL_USE_TLS: bool = config("EMAIL_USE_TLS", default=True, cast=bool)
EMAIL_HOST_USER: str = config("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD: str = config("EMAIL_HOST_PASSWORD", default="")
DEFAULT_FROM_EMAIL: str = config(
    "DEFAULT_FROM_EMAIL",
    default="Restaurant ERP <noreply@restaurant-erp.local>",
)

# ─── Logging ──────────────────────────────────────────────────────────────────
# Structured logging to stdout. Production ships logs to Sentry & file.

LOGGING: dict = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[{asctime}] {levelname} {name} {process:d} {thread:d} {message}",
            "style": "{",
        },
        "simple": {
            "format": "[{asctime}] {levelname} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "simple",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "WARNING",
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "apps": {                           # All our business apps log under 'apps.*'
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
        "celery": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}
