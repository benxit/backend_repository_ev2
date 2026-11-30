"""
Configuración del SGR (Sistema de Gestión de Resultados) - Municipalidad de La Serena.
Evaluación Sumativa 3 - Programación Back End (TI3041).

Todos los datos sensibles (clave secreta, base de datos, correo) se leen desde el archivo .env
(ver .env.example). Así el mismo código funciona en tu PC (WAMP) y en AWS EC2 sin modificarlo.
"""
from pathlib import Path
import os
from dotenv import load_dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent
# Cargamos las variables de entorno del archivo .env
load_dotenv(BASE_DIR / '.env')
# Creamos una ruta para nuestros html
TEMPLATES_DIR = os.path.join(BASE_DIR, 'templates')

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv('SECRET_KEY', 'django-insecure-cambiar-en-el-archivo-env')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DEBUG', 'True') == 'True'

# En EC2 agregar la IP pública o el dominio en el .env, separados por coma
ALLOWED_HOSTS = [h.strip() for h in os.getenv('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',') if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.getenv('CSRF_TRUSTED_ORIGINS', '').split(',') if o.strip()]


# Application definition
# NOTA: django.contrib.admin se mantiene instalado, pero NO tiene URL:
# toda la gestión se hace desde nuestras propias páginas (requisito de la evaluación).

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',
    # Evaluación Sumativa 4: API RESTful (Django REST Framework + JWT + Swagger/OpenAPI)
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',  # permite revocar (cerrar sesión de) refresh tokens
    'drf_spectacular',
    'usuarios',
    'organizacionApp',
    'atencionApp',
    'api',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [TEMPLATES_DIR],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'usuarios.context_processors.perfil',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# Database
# DB_ENGINE=django.db.backends.mysql  -> MySQL (WAMP en tu PC o MySQL instalado en la EC2)
# Si DB_ENGINE no está definido se usa SQLite (solo para probar rápido / correr las pruebas).

if os.getenv('DB_ENGINE'):
    DATABASES = {
        'default': {
            'ENGINE': os.getenv('DB_ENGINE'),
            'NAME': os.getenv('DB_NAME'),
            'USER': os.getenv('DB_USER'),
            'PASSWORD': os.getenv('DB_PASSWORD', ''),
            'HOST': os.getenv('DB_HOST', '127.0.0.1'),
            'PORT': os.getenv('DB_PORT', '3306'),
            'OPTIONS': {
                'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
                'charset': 'utf8mb4',
            },
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }


# Password validation

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Autenticación: a dónde va el usuario al entrar / salir / si no tiene sesión
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'dashboard'
LOGOUT_REDIRECT_URL = 'login'

# El enlace de recuperación de contraseña vence en 1 hora (en segundos)
PASSWORD_RESET_TIMEOUT = 60 * 60


# Internationalization

LANGUAGE_CODE = 'es-cl'

TIME_ZONE = 'America/Santiago'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)

STATIC_URL = 'static/'
STATICFILES_DIRS = [os.path.join(BASE_DIR, 'static')]
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')  # python manage.py collectstatic (EC2)

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# Email (recuperación de contraseña)
# Sin EMAIL_HOST el correo se imprime en la consola (útil para probar).
# Con Gmail: EMAIL_HOST=smtp.gmail.com, EMAIL_PORT=587, EMAIL_USE_TLS=True y una "contraseña de aplicación".

if os.getenv('EMAIL_HOST'):
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST = os.getenv('EMAIL_HOST')
    EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
    # Puerto 587 -> TLS. Puerto 465 -> SSL (útil si la red bloquea el 587). No se pueden usar ambos a la vez.
    EMAIL_USE_SSL = os.getenv('EMAIL_USE_SSL', 'False') == 'True'
    EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS', 'True') == 'True' and not EMAIL_USE_SSL
    EMAIL_TIMEOUT = 20  # si el servidor de correo no responde, se avisa en vez de quedar colgado
    EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '')
    EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
else:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'SGR La Serena <no-reply@sgr.local>')


# Seguridad extra
SESSION_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = 'DENY'
if not DEBUG:
    SESSION_COOKIE_SECURE = os.getenv('HTTPS', 'False') == 'True'
    CSRF_COOKIE_SECURE = os.getenv('HTTPS', 'False') == 'True'
    # Recomendación de seguridad (Eva 4): en producción la clave que firma sesiones y tokens JWT
    # no puede ser la de ejemplo. Si alguien la conociera podría fabricar tokens válidos.
    if SECRET_KEY.startswith('django-insecure') or SECRET_KEY == 'cambia-esta-clave':
        from django.core.exceptions import ImproperlyConfigured
        raise ImproperlyConfigured(
            "Con DEBUG=False debes definir en el .env un SECRET_KEY propio y largo "
            "(python -c \"import secrets; print(secrets.token_urlsafe(50))\").")
    if os.getenv('HTTPS', 'False') == 'True':
        SECURE_SSL_REDIRECT = True
        SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
        SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')


# ---------------------------------------------------------------------------
# Evaluación Sumativa 4 - API RESTful (DRF + JWT + Swagger)
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    # Todo endpoint exige un access token JWT válido, salvo los que se declaren públicos expresamente
    'DEFAULT_AUTHENTICATION_CLASSES': ['rest_framework_simplejwt.authentication.JWTAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
    # Solo JSON (sin la "browsable API" HTML): toda respuesta es consumible por terceros
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_PARSER_CLASSES': ['rest_framework.parsers.JSONParser', 'rest_framework.parsers.MultiPartParser'],
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 10,
    'DEFAULT_FILTER_BACKENDS': ['rest_framework.filters.SearchFilter', 'rest_framework.filters.OrderingFilter'],
    # Límite de peticiones: frena la fuerza bruta contra /api/token/ y el abuso de la API
    'DEFAULT_THROTTLE_CLASSES': ['rest_framework.throttling.AnonRateThrottle',
                                 'rest_framework.throttling.UserRateThrottle'],
    'DEFAULT_THROTTLE_RATES': {
        'anon': os.getenv('API_RATE_ANON', '60/min'),
        'user': os.getenv('API_RATE_USER', '300/min'),
        'token': os.getenv('API_RATE_TOKEN', '10/min'),
    },
    # Detrás de Nginx (EC2) poner NUM_PROXIES=1 para que el límite use la IP real del cliente.
    'NUM_PROXIES': int(os.getenv('NUM_PROXIES', '0')),
    # Errores siempre en JSON y con un mismo formato (ver api/excepciones.py)
    'EXCEPTION_HANDLER': 'api.excepciones.manejador_excepciones',
}

# JWT (SimpleJWT)
from datetime import timedelta  # noqa: E402

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=int(os.getenv('JWT_ACCESS_MINUTOS', '30'))),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=int(os.getenv('JWT_REFRESH_DIAS', '1'))),
    'ROTATE_REFRESH_TOKENS': True,        # cada renovación entrega un refresh nuevo...
    'BLACKLIST_AFTER_ROTATION': True,     # ...y el anterior deja de servir (no se puede reutilizar)
    'UPDATE_LAST_LOGIN': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'AUTH_HEADER_TYPES': ('Bearer',),
}

# Swagger / OpenAPI (drf-spectacular)
SPECTACULAR_SETTINGS = {
    'TITLE': 'SGR La Serena - API RESTful',
    'DESCRIPTION': (
        'API del Sistema de Gestión de Resultados de las delegaciones municipales de La Serena '
        '(Evaluación Sumativa 4 · Programación Back End).\n\n'
        '**Cómo probarla:** 1) en `POST /api/token/` ingresa usuario y contraseña; '
        '2) copia el valor de `access`; 3) pulsa **Authorize** (arriba a la derecha), pega el token y confirma; '
        '4) ya puedes ejecutar los endpoints protegidos con **Try it out**.\n\n'
        '**Perfiles:** el *Administrador* recibe todos los campos; *Supervisor* y *Administrativo* reciben solo los '
        'campos públicos (sin RUN, correos ni teléfonos) y solo ven lo que su perfil permite.'),
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'ENUM_NAME_OVERRIDES': {'EstadoAtencionEnum': 'atencionApp.choices.estados'},
    'COMPONENT_SPLIT_REQUEST': True,
    'SWAGGER_UI_DIST': 'https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.14',
    'REDOC_DIST': 'https://cdn.jsdelivr.net/npm/redoc@2.1.5',
    'SWAGGER_UI_SETTINGS': {'persistAuthorization': True, 'displayRequestDuration': True},
    # Botón "Authorize": esquema Bearer JWT aplicado a todos los endpoints
    'APPEND_COMPONENTS': {
        'securitySchemes': {
            'jwtAuth': {'type': 'http', 'scheme': 'bearer', 'bearerFormat': 'JWT',
                        'description': 'Pega solo el access token (sin la palabra Bearer).'},
        }
    },
    'TAGS': [
        {'name': 'Autenticación', 'description': 'Obtención, renovación, verificación y revocación de tokens JWT.'},
        {'name': 'Delegaciones', 'description': 'Mantenedor de delegaciones municipales.'},
        {'name': 'Cargos', 'description': 'Mantenedor de cargos de los funcionarios.'},
        {'name': 'Servicios', 'description': 'Mantenedor del catálogo de servicios.'},
        {'name': 'Funcionarios', 'description': 'Mantenedor de funcionarios (RUN, correo y teléfono son datos sensibles).'},
        {'name': 'Atenciones', 'description': 'Transacción: registro y seguimiento de atenciones ciudadanas.'},
    ],
}
