import logging

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration

from .base import *
from .base import MIDDLEWARE, env

DEBUG = False
MIDDLEWARE = [
    MIDDLEWARE[0],
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[1:],
]

# Production security hardening
SECURE_BROWSER_XSS_FILTER = True
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = env("EMAIL_HOST", default="localhost")
EMAIL_PORT = env.int("EMAIL_PORT", default=1025)
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=False)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="noreply@ticketdesk.local")

ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
SESSION_COOKIE_SECURE = env.bool("DJANGO_SECURE_COOKIES", default=True)
CSRF_COOKIE_SECURE = env.bool("DJANGO_SECURE_COOKIES", default=True)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_SECONDS = 3600

# HSTS preload is a near-permanent browser list (needs max-age >= 1 year, apex domain only).
# Not suitable for this project, so the check is silenced on purpose.
SILENCED_SYSTEM_CHECKS = ["security.W021"]

# Internal health checks hit Gunicorn over plain HTTP (no X-Forwarded-Proto from Nginx)
SECURE_REDIRECT_EXEMPT = [r"^healthz/$"]

# Nginx serves /media/attachments/ in production. The local Docker stack has no
SERVE_MEDIA = env.bool("DJANGO_SERVE_MEDIA", default=False)

# Sentry: error monitoring. Disabled when SENTRY_DSN is empty (local, CI).
SENTRY_DSN = env("SENTRY_DSN", default="")
if SENTRY_DSN:
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=env("SENTRY_ENVIRONMENT", default="production"),
        traces_sample_rate=0.1,
        integrations=[LoggingIntegration(event_level=logging.ERROR)],
        data_collection={
            "user_info": False,
            "http_bodies": [],
            "stack_frame_variables": {
                "mode": "denylist",
                "terms": ["refresh", "access"],
            },
        },
    )
