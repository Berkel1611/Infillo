"""Django settings for the Infillo API. Values that differ between machines come from .env."""

from datetime import timedelta
from pathlib import Path

import environ
from corsheaders.defaults import default_headers

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(DEBUG=(bool, False))
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    # Django's built-in apps (admin, auth, sessions...) — each brings its own models and migrations
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "corsheaders",
    # Social login (etap 12): the OAuth flow only; the session it uses is turned into our JWT
    # cookie by apps.accounts.social (spec docs/specs/2026-12-20-social-login.md)
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "allauth.socialaccount.providers.discord",
    "allauth.socialaccount.providers.github",
    "allauth.socialaccount.providers.microsoft",
    # Our apps
    "apps.core",
    "apps.accounts",
    "apps.themes",
    "apps.catalog",
    "apps.notifications",
    "apps.community",
    "apps.gallery",
    "apps.orders",
]

# Must be set before the first migrate
AUTH_USER_MODEL = "accounts.User"
# Log in with e-mail or username (also in the Django admin). Replaces the default ModelBackend;
# ours extends it, so permission checks keep working.
AUTHENTICATION_BACKENDS = ["apps.accounts.backends.EmailOrUsernameBackend"]


# Password rules used by validate_password() in RegisterSerializer (Django has none by default).
# Minimum length is 8 (the default of MinimumLengthValidator).
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

MIDDLEWARE = [
    # CORS must run before anything that can return a response
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # The admin must not accept a session opened by a portal (needs session and user above)
    "apps.accounts.middleware.EndPortalSessionOnAdminMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",  # required by allauth
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        # Needed only by the Django admin (our UI is the Next.js frontend)
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {"default": env.db("DATABASE_URL")}
# Fail fast instead of hanging when the database is down (/health reports the error)
DATABASES["default"]["OPTIONS"] = {"connect_timeout": 5}

LANGUAGE_CODE = "pl"
TIME_ZONE = "Europe/Warsaw"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"

# User uploads (product photos): the database keeps only a path relative to MEDIA_ROOT
MEDIA_URL = "media/"
MEDIA_ROOT = env("MEDIA_ROOT", default=str(BASE_DIR / "uploads"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# API paths have no trailing slash (/health, /auth/login) — same contract as before
APPEND_SLASH = False

# Where the Next.js app lives: the social login ends with a redirect here, and its forms POST to
# this API from this origin (Django checks the Origin header of a POST, so it must be trusted)
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:3000").rstrip("/")
CSRF_TRUSTED_ORIGINS = [FRONTEND_URL]

CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=["http://localhost:3000"])
CORS_ALLOW_CREDENTIALS = True
# The image upload requires this header. A custom header forces a CORS preflight, so a page
# from another origin cannot send the multipart request at all (CSRF).
CORS_ALLOW_HEADERS = (*default_headers, "x-infillo-upload")

REST_FRAMEWORK = {
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
    # Token from the httpOnly cookie, user loaded from the database
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.authentication.CookieJWTAuthentication"],
    # Closed by default; public views opt out with AllowAny
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    # JSON only: together with SameSite=Lax this is our CSRF protection (R1). The one exception
    # is the image upload view, which accepts multipart and requires a custom header instead
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
}


# --- Social login (allauth) ---
# Keys of the apps registered at each portal. A portal without keys is simply not configured:
# its button leads to an error, nothing else breaks.
def _portal_app(name: str) -> list[dict[str, str]]:
    client_id, secret = env(f"{name}_CLIENT_ID", default=""), env(f"{name}_SECRET", default="")
    return [{"client_id": client_id, "secret": secret}] if client_id and secret else []


SOCIALACCOUNT_PROVIDERS = {
    "google": {"APPS": _portal_app("GOOGLE"), "SCOPE": ["profile", "email"]},
    "discord": {"APPS": _portal_app("DISCORD"), "SCOPE": ["identify", "email"]},
    "github": {"APPS": _portal_app("GITHUB"), "SCOPE": ["read:user", "user:email"]},
    # "consumers" = personal accounts only: the address of a work or school account is set by
    # the organisation's administrator, so it proves nothing about its owner
    "microsoft": {"APPS": _portal_app("MICROSOFT"), "TENANT": "consumers"},
}
# PKCE: the code a portal sends back can be exchanged only together with a secret that stays
# in our session, so an intercepted code is useless (allauth leaves it off by default)
for _portal in SOCIALACCOUNT_PROVIDERS.values():
    _portal["OAUTH_PKCE_ENABLED"] = True
SOCIALACCOUNT_ADAPTER = "apps.accounts.social.InfilloSocialAccountAdapter"
# Matching an existing account by e-mail is done by our adapter (stricter than allauth's)
SOCIALACCOUNT_EMAIL_AUTHENTICATION = False
# GitHub gives the verified flag and private addresses only in /user/emails. allauth asks for it
# only when this is on (its default follows the sign-up form fields, which we do not use), and
# without it the login gets just the public profile address: often none, and never verified
SOCIALACCOUNT_QUERY_EMAIL = True
SOCIALACCOUNT_STORE_TOKENS = False  # we never call the portal again, so its tokens are not kept
# The project does not verify e-mails. With allauth's default ("optional") a verification mail
# would be sent after every portal sign-up, and the project has no mail server configured.
ACCOUNT_EMAIL_VERIFICATION = "none"
SOCIALACCOUNT_EMAIL_VERIFICATION = "none"
# Where allauth sends the browser after a successful login: the view that exchanges its short
# session for our JWT cookie
LOGIN_REDIRECT_URL = "/auth/social/complete"
# A new account is created straight from what the portal returned (no extra signup form)
SOCIALACCOUNT_AUTO_SIGNUP = True
# Starting the flow with a GET is refused (it needs a POST with a CSRF token): this is the default
SOCIALACCOUNT_LOGIN_ON_GET = False

# --- Payments (Stripe, test mode only) ---
# Empty means "not configured": the shop works, paying answers 503. See apps/orders/payments.py
STRIPE_SECRET_KEY = env("STRIPE_SECRET_KEY", default="")
STRIPE_WEBHOOK_SECRET = env("STRIPE_WEBHOOK_SECRET", default="")

# --- E-mail (development: Mailpit from Docker Compose) ---
EMAIL_HOST = env("EMAIL_HOST", default="localhost")
EMAIL_PORT = env.int("EMAIL_PORT", default=1025)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="Infillo <sklep@infillo.test>")
# The customer's request waits for the mail server, so not for long
EMAIL_TIMEOUT = env.int("EMAIL_TIMEOUT", default=5)

# JWT in a cookie: 8 h, no refresh token
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=8),
    "SIGNING_KEY": env("JWT_SECRET"),  # separate from SECRET_KEY
}
AUTH_COOKIE_NAME = "infillo_access_token"
AUTH_COOKIE_SECURE = env.bool("AUTH_COOKIE_SECURE", default=False)  # True behind HTTPS
AUTH_COOKIE_SAMESITE = "Lax"
# The social login keeps a short Django session and a CSRF cookie: as sensitive as the JWT
SESSION_COOKIE_SECURE = AUTH_COOKIE_SECURE
CSRF_COOKIE_SECURE = AUTH_COOKIE_SECURE
# The portal forms are full page posts, so a CSRF refusal must land on the frontend
CSRF_FAILURE_VIEW = "apps.accounts.views.csrf_failure"
