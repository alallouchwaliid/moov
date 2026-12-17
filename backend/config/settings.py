"""Paramètres Django du backend MOOV.

Toute la configuration sensible passe par des variables d'environnement
(voir .env.example). Base de données, par ordre de priorité :
DATABASE_URL (hébergeur, ex. Render) → POSTGRES_DB (Docker) → SQLite (dev local).
"""
import os
from datetime import timedelta
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def load_env_file(path):
    """Charge un fichier .env simple (CLE=valeur) sans écraser les variables déjà définies.

    Utilisé sur PythonAnywhere, où l'on ne peut pas définir de variables
    d'environnement pour l'application web depuis l'interface.
    """
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env_file(BASE_DIR / ".env")


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-insecure-change-me-0123456789-abcdefghijklmnop")
DEBUG = env_bool("DJANGO_DEBUG", True)
# En développement (DEBUG), on accepte toutes les adresses pour qu'un téléphone
# sur le même Wi-Fi puisse joindre le PC. En production, lister les domaines.
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "*" if DEBUG else "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

# Render fournit automatiquement le nom de domaine du service (ex. moov-api.onrender.com).
RENDER_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
if RENDER_HOST:
    ALLOWED_HOSTS.append(RENDER_HOST)
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_HOST}")

if not DEBUG:
    # Derrière le proxy HTTPS de l'hébergeur.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

INSTALLED_APPS = [
    "jazzmin",  # thème du back-office (avant django.contrib.admin)
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Tiers
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "corsheaders",
    "drf_spectacular",
    # Apps MOOV
    "accounts",
    "trips",
    "bookings",
    "reviews",
    "notifications",
    "communities",
    "support",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # fichiers statiques (admin, Swagger) en production
    "corsheaders.middleware.CorsMiddleware",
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

if os.environ.get("DATABASE_URL"):
    # Supabase / hébergeur : connexion chiffrée obligatoire hors de la machine locale.
    _db_url = os.environ["DATABASE_URL"]
    DATABASES = {"default": dj_database_url.parse(
        _db_url, conn_max_age=60, conn_health_checks=True,
        ssl_require="localhost" not in _db_url and "127.0.0.1" not in _db_url,
    )}
    # Mot de passe à part (DATABASE_PASSWORD) : évite d'avoir à encoder les caractères spéciaux dans l'URL.
    if os.environ.get("DATABASE_PASSWORD"):
        DATABASES["default"]["PASSWORD"] = os.environ["DATABASE_PASSWORD"]
elif os.environ.get("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ["POSTGRES_DB"],
            "USER": os.environ.get("POSTGRES_USER", "moov"),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
            "HOST": os.environ.get("POSTGRES_HOST", "db"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Africa/Casablanca"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
# Fichiers privés (photos de cartes étudiant) : jamais servis publiquement
PRIVATE_MEDIA_ROOT = Path(os.environ.get("PRIVATE_MEDIA_ROOT", BASE_DIR / "private_media"))
# Version web de l'app (Flutter build web), servie sur /app/
WEBAPP_DIR = Path(os.environ.get("WEBAPP_DIR", BASE_DIR.parent / "webapp"))
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "private": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": str(PRIVATE_MEDIA_ROOT)},
    },
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
# Sert les photos de profil via Django, y compris en production (suffisant pour la V1).
SERVE_MEDIA = env_bool("SERVE_MEDIA", True)

# --- Supabase Storage (API compatible S3) : indispensable sur Render, dont le disque est effacé
# à chaque redémarrage. Bucket public « media » (photos de profil) et bucket privé « cards »
# (cartes étudiant, jamais accessibles par lien).
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_S3_ACCESS_KEY_ID = os.environ.get("SUPABASE_S3_ACCESS_KEY_ID", "")
if SUPABASE_URL and SUPABASE_S3_ACCESS_KEY_ID:
    _s3 = {
        "endpoint_url": os.environ.get("SUPABASE_S3_ENDPOINT", f"{SUPABASE_URL}/storage/v1/s3"),
        "region_name": os.environ.get("SUPABASE_S3_REGION", "eu-west-1"),
        "access_key": SUPABASE_S3_ACCESS_KEY_ID,
        "secret_key": os.environ.get("SUPABASE_S3_SECRET_ACCESS_KEY", ""),
        "addressing_style": "path",
        "signature_version": "s3v4",
        "file_overwrite": False,
    }
    _public_bucket = os.environ.get("SUPABASE_MEDIA_BUCKET", "media")
    STORAGES["default"] = {
        "BACKEND": "config.storage.SupabaseStorage",
        "OPTIONS": {
            **_s3,
            "bucket_name": _public_bucket,
            "querystring_auth": False,
            # Adresse publique des fichiers : https://<projet>.supabase.co/storage/v1/object/public/media/...
            "custom_domain": f"{SUPABASE_URL.split('://', 1)[1]}/storage/v1/object/public/{_public_bucket}",
        },
    }
    STORAGES["private"] = {
        "BACKEND": "config.storage.SupabaseStorage",
        "OPTIONS": {**_s3, "bucket_name": os.environ.get("SUPABASE_PRIVATE_BUCKET", "cards"), "querystring_auth": True},
    }
    SERVE_MEDIA = False

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- CORS (l'app Flutter n'en a pas besoin, mais utile pour Flutter Web / outils)
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS")
CORS_ALLOW_ALL_ORIGINS = DEBUG and not CORS_ALLOWED_ORIGINS

# --- Django REST Framework
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.environ.get("JWT_ACCESS_MINUTES", 60))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(os.environ.get("JWT_REFRESH_DAYS", 7))),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "MOOV API",
    "DESCRIPTION": "API REST de l'application de covoiturage universitaire MOOV.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {
        "TripStatusEnum": "trips.models.Trip.Status",
        "BookingStatusEnum": "bookings.models.Booking.Status",
    },
}

# --- Emails (codes de vérification des communautés)
# Sans EMAIL_HOST : en développement les emails s'affichent dans la console.
# Sur PythonAnywhere (compte gratuit) : utiliser le SMTP de Gmail avec un « mot de passe d'application ».
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
# Render (offre gratuite) bloque le SMTP : on envoie alors par l'API HTTPS de Brevo.
BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "")
# Mieux : le relais PythonAnywhere expédie avec le SMTP Gmail de MOOV (rapide), Brevo en secours.
# EMAIL_RELAY_SECRET seul (sur PythonAnywhere) active l'adresse /relay/send-email/ ;
# EMAIL_RELAY_URL + EMAIL_RELAY_SECRET (sur Render) font passer les emails par ce relais.
EMAIL_RELAY_URL = os.environ.get("EMAIL_RELAY_URL", "").strip()
EMAIL_RELAY_SECRET = os.environ.get("EMAIL_RELAY_SECRET", "").strip()
if EMAIL_RELAY_URL and EMAIL_RELAY_SECRET:
    EMAIL_BACKEND = "accounts.email_backends.EmailRelayBackend"
    EMAIL_HOST_USER = os.environ.get("EMAIL_SENDER", "")
elif BREVO_API_KEY:
    EMAIL_BACKEND = "accounts.email_backends.BrevoEmailBackend"
    EMAIL_HOST_USER = os.environ.get("EMAIL_SENDER", "")
elif EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_PORT = int(os.environ.get("EMAIL_PORT", 587))
    EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
    EMAIL_HOST_PASSWORD = EMAIL_HOST_PASSWORD.replace(" ", "")  # Gmail affiche le mot de passe d'application en 4 blocs
    EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
    EMAIL_TIMEOUT = 20
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
    EMAIL_HOST_USER = ""
# Vrai seulement si un serveur SMTP réel est configuré (sinon les emails restent dans la console).
EMAIL_CONFIGURED = bool((EMAIL_HOST or BREVO_API_KEY or EMAIL_RELAY_URL) and EMAIL_HOST_USER)
# Gmail refuse / remplace un expéditeur différent du compte : on utilise le compte par défaut.
DEFAULT_FROM_EMAIL = os.environ.get(
    "DEFAULT_FROM_EMAIL", f"MOOV <{EMAIL_HOST_USER}>" if EMAIL_HOST_USER else "MOOV <no-reply@moov.ma>"
)
# Logo des emails : par lien public si défini (Brevo n'accepte pas les images intégrées), sinon intégré.
EMAIL_LOGO_URL = os.environ.get("EMAIL_LOGO_URL", "")
if RENDER_HOST and (not EMAIL_LOGO_URL or ".onrender.com/" in EMAIL_LOGO_URL):
    # Sur Render, le logo est servi par l'app web du service lui-même (adresse réelle, ex. moov-api-xxxx).
    EMAIL_LOGO_URL = f"https://{RENDER_HOST}/app/assets/assets/logo.jpeg"

# --- Journaux : en production, les erreurs (avec leur trace) s'affichent dans les logs du serveur.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {"django": {"handlers": ["console"], "level": "WARNING", "propagate": False}},
}

# --- Notifications push (Firebase Cloud Messaging) : contenu JSON du compte de service Firebase.
FIREBASE_SERVICE_ACCOUNT = os.environ.get("FIREBASE_SERVICE_ACCOUNT", "").strip()
PUSH_SYNC = False  # True dans les tests : envoi immédiat au lieu d'un fil en arrière-plan

# --- Alertes SOS (bouton d'urgence pendant un trajet) : emails de l'équipe à prévenir, séparés par des virgules.
SOS_ALERT_EMAILS = env_list("SOS_ALERT_EMAILS", "")

# --- Back-office (thème Jazzmin aux couleurs de MOOV), pensé pour les membres de l'équipe.
JAZZMIN_SETTINGS = {
    "site_title": "MOOV Équipe",
    "site_header": "MOOV",
    "site_brand": "MOOV Équipe",
    "site_logo": "moov/logo.jpeg",
    "login_logo": "moov/logo.jpeg",
    "site_icon": "moov/logo.jpeg",
    "site_logo_classes": "img-rounded",
    "welcome_sign": "Espace de l'équipe MOOV",
    "copyright": "MOOV · covoiturage universitaire",
    "search_model": ["accounts.User", "trips.Trip"],
    "topmenu_links": [
        {"name": "Accueil", "url": "admin:index"},
        {"name": "Ouvrir l'application", "url": "/app/", "new_window": True},
    ],
    "usermenu_links": [{"name": "Ouvrir l'application", "url": "/app/", "new_window": True, "icon": "fas fa-mobile-alt"}],
    "show_sidebar": True,
    "navigation_expanded": True,
    "hide_apps": ["token_blacklist"],
    "order_with_respect_to": [
        "trips.sosalert", "communities.membership", "support", "reviews", "accounts", "trips", "bookings",
        "communities", "notifications", "auth",
    ],
    "icons": {
        "auth": "fas fa-users-cog", "auth.group": "fas fa-users",
        "accounts.user": "fas fa-user", "accounts.vehicle": "fas fa-car",
        "trips.trip": "fas fa-route", "trips.savedroute": "fas fa-bookmark", "trips.sosalert": "fas fa-life-ring",
        "bookings.booking": "fas fa-ticket-alt", "reviews.review": "fas fa-star",
        "communities.university": "fas fa-university", "communities.community": "fas fa-school",
        "communities.membership": "fas fa-id-card", "notifications.notification": "fas fa-bell",
        "notifications.device": "fas fa-mobile-alt", "support.complaint": "fas fa-headset",
    },
    "default_icon_parents": "fas fa-folder",
    "default_icon_children": "fas fa-circle",
    "related_modal_active": False,
    "custom_css": "moov/admin.css",
    "changeform_format": "horizontal_tabs",
    "language_chooser": False,
    "show_ui_builder": False,
}
JAZZMIN_UI_TWEAKS = {"theme": "flatly"}
