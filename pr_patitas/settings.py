# configuracion de la tienda para trabajar en local y en render

import os
from pathlib import Path
from django.contrib.messages import constants as mensajes

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/

# aca miramos si la pagina esta corriendo en render
IS_RENDER = os.environ.get("RENDER") == "true"
DEBUG = not IS_RENDER and os.environ.get("DEBUG", "true").lower() == "true"

SECRET_KEY = os.environ.get("SECRET_KEY")
if not SECRET_KEY:
    if not DEBUG:
        raise RuntimeError("Defina SECRET_KEY para ejecutar Django con DEBUG desactivado.")
    SECRET_KEY = "patitas-del-valle-clave-exclusiva-del-entorno-local-sin-secreto"

ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
render_hostname = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
ORIGEN_PUBLICO = f"https://{render_hostname}" if render_hostname else ""
if render_hostname:
    ALLOWED_HOSTS = [render_hostname] if IS_RENDER else [*ALLOWED_HOSTS, render_hostname]
    CSRF_TRUSTED_ORIGINS = [f"https://{render_hostname}"]
    # con esto django sabe si la visita llego por https a render
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 3600


# Application definition

INSTALLED_APPS = [
    'pr_patitas.apps.PanelConfig',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'app_usuarios',
    'app_catalogo',
    'app_pedidos',
    'app_agenda',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'pr_patitas.middleware.sin_cache',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'pr_patitas.middleware.ControlIngreso',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'pr_patitas.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / "templates"],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'app_pedidos.context_processors.datos_carrito',
                'app_usuarios.permisos.menu_admin',
                'app_usuarios.antibot.contexto',
            ],
        },
    },
]

WSGI_APPLICATION = 'pr_patitas.wsgi.application'


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

database_url = os.environ.get("DATABASE_URL")
if IS_RENDER and not database_url:
    # en render necesitamos la conexion a la base de datos de neon
    raise RuntimeError("Defina DATABASE_URL con la cadena de PostgreSQL de Neon.")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        # Esperar el turno de escritura antes de leer y actualizar los contadores.
        "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 15},
    }
}

if database_url:
    import dj_database_url

    DATABASES["default"] = dj_database_url.parse(
        database_url, conn_max_age=300, conn_health_checks=True,
    )
    if IS_RENDER:
        if DATABASES["default"]["ENGINE"] != "django.db.backends.postgresql":
            raise RuntimeError("DATABASE_URL debe apuntar a PostgreSQL en Render.")
        DATABASES["default"].setdefault("OPTIONS", {}).setdefault("sslmode", "require")


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = 'es-co'

TIME_ZONE = 'America/Bogota'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / "staticfiles"

if not DEBUG:
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }


# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

MESSAGE_TAGS = {mensajes.ERROR: "danger"}
LOGIN_URL = "/usuarios/login/"
USE_THOUSAND_SEPARATOR = True


# Nueva cookie para obligar a las sesiones anteriores a pasar por la verificación.
SESSION_COOKIE_NAME = 'patitas_sesion_v2'
SESSION_COOKIE_AGE = 60 * 60 * 4
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
X_FRAME_OPTIONS = 'DENY'
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
AUTH_PASSWORD_VALIDATORS[1]['OPTIONS'] = {'min_length': 12}
PASSWORD_RESET_TIMEOUT = 900
RESEND_API_KEY = os.environ.get('RESEND_API_KEY', '')
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'Patitas del Valle <no-reply@localhost>')
EMAIL_BACKEND = ('django.core.mail.backends.console.EmailBackend'
                 if DEBUG and not RESEND_API_KEY else 'pr_patitas.email_backend.ResendBackend')

# El archivo de OAuth solo se usa al pedirlo explícitamente en desarrollo.
_gmail = os.environ
if DEBUG and not IS_RENDER and os.environ.get("PATITAS_GMAIL_LOCAL") == "1":
    from pathlib import Path
    _archivo = Path(os.environ["LOCALAPPDATA"]) / "PatitasDelValle" / "gmail.env"
    with _archivo.open(encoding="utf-8") as _entrada:
        _gmail = dict(linea.strip().split("=", 1) for linea in _entrada if "=" in linea)

GMAIL_CLIENT_ID = _gmail.get("GMAIL_CLIENT_ID", "").strip()
GMAIL_CLIENT_SECRET = _gmail.get("GMAIL_CLIENT_SECRET", "").strip()
GMAIL_REFRESH_TOKEN = _gmail.get("GMAIL_REFRESH_TOKEN", "").strip()
if any((GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN)):
    EMAIL_BACKEND = "pr_patitas.gmail_backend.GmailBackend"
    DEFAULT_FROM_EMAIL = os.environ.get(
        "DEFAULT_FROM_EMAIL", "Patitas del Valle <patitasdelvalle.cali@gmail.com>"
    )
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 31536000

VERIFICAR_CORREO = os.environ.get("VERIFICAR_CORREO", "true").lower() == "true"

TURNSTILE_SITE_KEY = os.environ.get("TURNSTILE_SITE_KEY", "").strip()
TURNSTILE_SECRET_KEY = os.environ.get("TURNSTILE_SECRET_KEY", "").strip()

# Muestra en los registros de Render los avisos de la app (por ejemplo, por qué se rechazó un formulario).
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"consola": {"class": "logging.StreamHandler"}},
    "loggers": {
        "app_usuarios": {"handlers": ["consola"], "level": "WARNING", "propagate": False},
        "pr_patitas": {"handlers": ["consola"], "level": "WARNING", "propagate": False},
    },
}
