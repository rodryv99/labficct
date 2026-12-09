"""Configuración común. Todo valor variable sale del archivo .env."""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parents[2]

env = environ.Env()
if (BASE_DIR / ".env").exists():
    environ.Env.read_env(BASE_DIR / ".env")

# ── Núcleo ──────────────────────────────────────────────
SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

# Rutas configurables desde el .env
API_PREFIX = env("API_PREFIX", default="api/v1/")
WS_PREFIX = env("WS_PREFIX", default="ws/")
ADMIN_URL = env("ADMIN_URL", default="panel-django/")
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:5173")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    # Terceros
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "corsheaders",
    "drf_spectacular",
    # Propias
    "apps.core",
    "apps.usuarios",
    "apps.laboratorios",
    "apps.planificacion",
    "apps.objetos_perdidos",
    "apps.notificaciones",
    "apps.preferencias",
    "apps.asistencia",
    "apps.marcaciones",
    "apps.respaldos",
    "apps.bitacora",
    "apps.tareas",
    "apps.inventario",
    "apps.reportes",
    "apps.asistente",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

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

# ── Base de datos ───────────────────────────────────────
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB"),
        "USER": env("POSTGRES_USER"),
        "PASSWORD": env("POSTGRES_PASSWORD"),
        "HOST": env("POSTGRES_HOST", default="localhost"),
        "PORT": env.int("POSTGRES_PORT", default=5432),
        "CONN_MAX_AGE": 60,
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ── Usuarios y contraseñas ──────────────────────────────
AUTH_USER_MODEL = "usuarios.Usuario"
AUTHENTICATION_BACKENDS = ["apps.usuarios.backends.CorreoOCodigoBackend"]

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ── Idioma y hora ───────────────────────────────────────
LANGUAGE_CODE = "es"
TIME_ZONE = env("TIME_ZONE", default="America/La_Paz")
USE_I18N = True
USE_TZ = True

# ── Archivos ────────────────────────────────────────────
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = env("MEDIA_URL", default="/media/")
MEDIA_ROOT = env("MEDIA_ROOT", default=str(BASE_DIR / "media"))
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
TAMANO_MAXIMO_IMAGEN = 5 * 1024 * 1024  # 5 MB
# Archivos sensibles (fotos del CI al entregar un objeto perdido). Van fuera de
# MEDIA_ROOT: no tienen URL pública y solo se ven por la API, con permiso.
PRIVADO_ROOT = env("PRIVADO_ROOT", default=str(BASE_DIR / "privado"))

# ── Horario de atención de los laboratorios ─────────────
# Clases y reservas deben caber aquí. La web y la app lo leen de /configuracion/.
ATENCION_INICIO = env("ATENCION_INICIO", default="07:00")
ATENCION_FIN = env("ATENCION_FIN", default="22:45")
FRANJAS_HABITUALES = env.list(
    "FRANJAS_HABITUALES",
    default=[
        "07:00-09:15", "09:15-11:30", "11:30-13:45", "13:45-16:00",
        "16:00-18:15", "18:15-20:30", "20:30-22:45",
        "07:00-08:30", "08:30-10:00", "10:00-11:30", "11:30-13:00",
        "14:00-15:30", "15:30-17:00", "18:15-19:45", "19:45-21:15",
    ],
)

# ── Caché (también la usa el límite de intentos de login) ──
REDIS_URL = env("REDIS_URL", default="redis://localhost:6379/0")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
    }
}

# ── Django REST framework ───────────────────────────────
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "apps.core.paginacion.Paginacion",
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.core.errores.manejador_de_errores",
    "DEFAULT_THROTTLE_RATES": {"login": "5/min"},
    "DATETIME_FORMAT": "iso-8601",
    "TIME_FORMAT": "%H:%M",
    "TIME_INPUT_FORMATS": ["%H:%M", "%H:%M:%S"],
}

JWT_ACCESS_MINUTES = env.int("JWT_ACCESS_MINUTES", default=15)
JWT_REFRESH_DAYS = env.int("JWT_REFRESH_DAYS", default=7)
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=JWT_ACCESS_MINUTES),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=JWT_REFRESH_DAYS),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}
# El token de renovación de la web viaja en una cookie httpOnly.
JWT_REFRESH_COOKIE_NAME = env("JWT_REFRESH_COOKIE_NAME", default="labficct_refresh")
JWT_REFRESH_COOKIE_PATH = f"/{API_PREFIX}auth/"
JWT_REFRESH_COOKIE_SECURE = not DEBUG
# "Lax" sirve cuando web y API comparten dominio (local). Si la web va en otro
# dominio que la API (Netlify ↔ Render), hay que poner "None" (y Secure=True) para
# que el navegador mande la cookie en las peticiones cross-site. Ver prod.py.
JWT_REFRESH_COOKIE_SAMESITE = env("JWT_REFRESH_COOKIE_SAMESITE", default="Lax")

# ── CORS y CSRF ─────────────────────────────────────────
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[FRONTEND_URL])
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    "accept",
    "authorization",
    "content-type",
    "origin",
    "x-cliente",
    "x-origen-app",
    "x-csrftoken",
    "x-requested-with",
]
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[FRONTEND_URL])

# ── Cifrado de credenciales de laboratorio ──────────────
FIELD_ENCRYPTION_KEY = env("FIELD_ENCRYPTION_KEY", default="")

# ── Celery ──────────────────────────────────────────────
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://localhost:6379/1")
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TRACK_STARTED = True
# Sin worker (p. ej. en el plan gratis de Render): con True, las tareas ".delay()" se ejecutan
# en el momento dentro del propio proceso web, sin pasar por Redis. Los push salen igual.
# Las tareas periódicas las dispara entonces /notificaciones/tick/ (ver TICK_CLAVE).
CELERY_TASK_ALWAYS_EAGER = env.bool("CELERY_TASK_ALWAYS_EAGER", default=False)
CELERY_TASK_EAGER_PROPAGATES = False
# Clave para el endpoint que un cron externo llama cada minuto. Vacía = endpoint desactivado.
TICK_CLAVE = env("TICK_CLAVE", default="")
# Tareas periódicas. El worker las ejecuta porque arranca con --beat (docker-compose.yml).
CELERY_BEAT_SCHEDULE = {
    # Alistar/cerrar aulas: cada minuto revisa qué clases y reservas empiezan o terminan.
    "avisos-de-aulas": {"task": "notificaciones.avisos_de_aulas", "schedule": 60.0},
    # Revisiones periódicas que vencen: pasan al pizarrón de tareas y se avisa.
    "revisiones-vencidas": {"task": "bitacora.revisiones_vencidas", "schedule": 15 * 60.0},
    "limpiar-notificaciones": {"task": "notificaciones.limpiar", "schedule": 24 * 60 * 60.0},
    # Recordatorio "tu turno empieza pronto": cada minuto revisa los horarios asignados.
    **(
        {"recordatorio-turno": {"task": "notificaciones.recordatorio_turno", "schedule": 60.0}}
        if env.bool("RECORDATORIO_TURNO", default=True)
        else {}
    ),
    # Respaldo automático diario (si el servidor tiene pg_dump). Activable/desactivable con RESPALDO_AUTOMATICO.
    **(
        {"respaldo-automatico": {"task": "respaldos.automatico", "schedule": 24 * 60 * 60.0}}
        if env.bool("RESPALDO_AUTOMATICO", default=True)
        else {}
    ),
}

# ── Asistente virtual (chatbot con LLM) ─────────────────
# Proveedor gratuito del modelo de lenguaje. Por defecto "groq" (rápido):
#   - groq   → API key gratis en https://console.groq.com/keys  (variable GROQ_API_KEY)
#   - gemini → API key gratis en https://aistudio.google.com/apikey (variable GEMINI_API_KEY)
# Si no hay key para el proveedor elegido, el asistente avisa y no rompe nada.
ASISTENTE_HABILITADO = env.bool("ASISTENTE_HABILITADO", default=True)
ASISTENTE_PROVEEDOR = env("ASISTENTE_PROVEEDOR", default="groq")
GROQ_API_KEY = env("GROQ_API_KEY", default="")
GEMINI_API_KEY = env("GEMINI_API_KEY", default="")
# Vacío = usa el modelo por defecto del proveedor (ver services.MODELOS_POR_DEFECTO).
ASISTENTE_MODELO = env("ASISTENTE_MODELO", default="")
ASISTENTE_MAX_HISTORIAL = env.int("ASISTENTE_MAX_HISTORIAL", default=12)
ASISTENTE_TIMEOUT = env.int("ASISTENTE_TIMEOUT", default=18)  # segundos por intento
ASISTENTE_INTENTOS = env.int("ASISTENTE_INTENTOS", default=3)  # reintenta si está saturado

# ── Términos y condiciones ──────────────────────────────
# Versión vigente de los términos. Al cambiarla (p. ej. "2"), todos los usuarios
# vuelven a ver la pantalla de aceptación en su próximo inicio de sesión.
TERMINOS_VERSION = env("TERMINOS_VERSION", default="1")

# ── Avisos a los auxiliares ─────────────────────────────
# Cuántos minutos antes de cada clase o reserva se avisa que alisten el aula.
AVISO_ALISTAR_MINUTOS = env.int("AVISO_ALISTAR_MINUTOS", default=15)

# ── Notificaciones push (Firebase Cloud Messaging) ──────
# Interruptor general del push. En false, nadie recibe push (la campana sigue igual).
PUSH_HABILITADO = env.bool("PUSH_HABILITADO", default=True)
# Ruta al JSON de la cuenta de servicio de Firebase. Vacío = push apagado (degrada solo).
FCM_CREDENCIALES = env("FCM_CREDENCIALES", default="")
# Cuántos minutos antes del inicio del turno se le recuerda al auxiliar que marque.
RECORDATORIO_TURNO_MINUTOS = env.int("RECORDATORIO_TURNO_MINUTOS", default=15)

# ── Control de asistencia de auxiliares ─────────────────
# Con un GPS más impreciso que esto (en metros) no se acepta la marca de entrada o salida.
MARCACION_PRECISION_MAXIMA_M = env.int("MARCACION_PRECISION_MAXIMA_M", default=150)
# Tolerancia del horario (min): se puede marcar la entrada hasta estos minutos antes del
# inicio del turno, y la salida cuenta a tiempo hasta estos minutos después del fin.
MARCACION_TOLERANCIA_MIN = env.int("MARCACION_TOLERANCIA_MIN", default=15)

# ── Respaldos (copias de seguridad) de la base ──────────
# Carpeta donde se guardan los .sql. Por defecto backend/backups (persiste por el volumen).
RESPALDO_DIR = env("RESPALDO_DIR", default=str(BASE_DIR / "backups"))
# Cuántos respaldos se conservan; al crear uno nuevo se borran los más viejos.
RESPALDO_MAXIMOS = env.int("RESPALDO_MAXIMOS", default=20)
# Ruta de pg_dump; vacío usa el que esté en el PATH (lo trae la imagen del backend).
PG_DUMP_BIN = env("PG_DUMP_BIN", default="")

# ── Documentación de la API (OpenAPI) ───────────────────
SPECTACULAR_SETTINGS = {
    "TITLE": "API · Laboratorios FICCT",
    "DESCRIPTION": "Gestión de laboratorios de la FICCT (UAGRM).",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": r"/api/v[0-9]+",
}

# ── Registro ────────────────────────────────────────────
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
