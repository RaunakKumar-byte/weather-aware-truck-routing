import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=None):
    return os.environ.get(name, default)


SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-insecure-key")
DEBUG = env("DJANGO_DEBUG", "0") == "1"
ALLOWED_HOSTS = [h.strip() for h in env("DJANGO_ALLOWED_HOSTS", "*").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in env("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "rest_framework",
    "routing",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = []
DATABASES = {}          # no database: forecasts are cached, nothing is persisted
USE_TZ = True
TIME_ZONE = "UTC"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# The built React app (frontend/dist) is served from the site root by WhiteNoise.
FRONTEND_DIST = Path(env("FRONTEND_DIST", BASE_DIR.parent / "frontend" / "dist"))
if FRONTEND_DIST.exists():
    WHITENOISE_ROOT = FRONTEND_DIST
    WHITENOISE_INDEX_FILE = True

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"anon": env("API_RATE_LIMIT", "40/min")},
}

# ---- Provider configuration -------------------------------------------------
# Routing: public OSRM demo by default; set MAPBOX_TOKEN to use Mapbox Directions.
MAPBOX_TOKEN = env("MAPBOX_TOKEN")
ROUTING_BASE_URL = env("ROUTING_BASE_URL") or (
    "https://api.mapbox.com/directions/v5/mapbox" if MAPBOX_TOKEN else "https://router.project-osrm.org"
)
ROUTING_PROFILE = env("ROUTING_PROFILE", "driving")
GEOCODER_USER_AGENT = env("GEOCODER_USER_AGENT", "weather-aware-truck-routing/1.0 (set GEOCODER_USER_AGENT)")
GEOCODER_COUNTRIES = env("GEOCODER_COUNTRIES")      # e.g. "us,ca"; empty = worldwide

# Car routing times are scaled to approximate a loaded truck (see README).
TRUCK_TIME_FACTOR = float(env("TRUCK_TIME_FACTOR", "1.15"))
# "sustained" (10 m wind speed) or "gust". See README for the trade-off.
WIND_METRIC = env("WIND_METRIC", "sustained")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
