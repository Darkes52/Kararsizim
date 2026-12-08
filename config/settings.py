"""Django settings for the Kararsızım project."""

import os
import sys
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env_list(name, default=""):
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


TESTING = len(sys.argv) > 1 and sys.argv[1] == "test"
DEBUG = os.getenv("DEBUG", "False").lower() in ("1", "true", "yes")

SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY:
    if not (DEBUG or TESTING):
        raise ImproperlyConfigured("SECRET_KEY ortam değişkeni tanımlı değil.")
    SECRET_KEY = "insecure-local-development-key"

# Vercel sets VERCEL=1 both during the build and at run time.
ON_VERCEL = os.getenv("VERCEL") == "1"

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", ".vercel.app" if ON_VERCEL else "localhost,127.0.0.1")
# Only needed for other origins; requests from the site's own address pass without it.
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

if ON_VERCEL:
    # HTTPS ends at Vercel's proxy, which reports it in this header.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "polls",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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
AUTH_USER_MODEL = "accounts.User"
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "polls:home"
LOGOUT_REDIRECT_URL = "polls:home"

# Database: Supabase Postgres through the transaction pooler (port 6543).
# Tests always run on a throwaway SQLite database. Without DATABASE_URL,
# local development (DEBUG=True) falls back to SQLite.
DATABASE_URL = os.getenv("DATABASE_URL", "")

if DATABASE_URL and not TESTING:
    # The password may be given on its own line, so the address can be pasted
    # exactly as Supabase shows it, placeholder included.
    url = DATABASE_URL.replace(":[YOUR-PASSWORD]", "")
    DATABASES = {"default": dj_database_url.parse(url, ssl_require=True)}
    if os.getenv("DATABASE_PASSWORD"):
        DATABASES["default"]["PASSWORD"] = os.getenv("DATABASE_PASSWORD")
    DATABASES["default"]["CONN_MAX_AGE"] = 0
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
elif DEBUG or TESTING:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
else:
    raise ImproperlyConfigured("DATABASE_URL ortam değişkeni tanımlı değil.")

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "tr"
TIME_ZONE = "Europe/Istanbul"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
# Locally WhiteNoise serves straight from the source folders and picks up CSS/JS
# edits on the next reload, even with DEBUG=False. On Vercel the build runs
# collectstatic into STATIC_ROOT and the CDN serves the files.
WHITENOISE_USE_FINDERS = not ON_VERCEL
WHITENOISE_AUTOREFRESH = not ON_VERCEL
if not ON_VERCEL:
    WHITENOISE_MAX_AGE = 0

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
