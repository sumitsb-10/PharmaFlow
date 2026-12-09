"""
Django settings for PharmaFlow project.

Configured with environment variable support for production deployment
alongside safe defaults for local development.
"""

import os
from pathlib import Path

import dj_database_url

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/6.1/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'django-insecure-yb+p56xv$59%svc37-4uq92ywhsw&sa8n-yo112as9xc0m@k8v'
)

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.environ.get('DJANGO_DEBUG', 'True').lower() in ('true', '1', 'yes')

# Allowed hosts configuration
hosts_env = os.environ.get('DJANGO_ALLOWED_HOSTS')
if hosts_env:
    ALLOWED_HOSTS = [h.strip() for h in hosts_env.split(',') if h.strip()]
else:
    ALLOWED_HOSTS = ['127.0.0.1', 'localhost', 'testserver', '[::1]']

# Render serves the app on *.onrender.com; allow any subdomain so the
# generated service URL works without extra configuration.
if '.onrender.com' not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append('.onrender.com')

# CSRF trusted origins (HTTPS). Django supports wildcard subdomains.
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',')
    if origin.strip()
]
if 'https://*.onrender.com' not in CSRF_TRUSTED_ORIGINS:
    CSRF_TRUSTED_ORIGINS.append('https://*.onrender.com')


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',
    # Project apps
    'inventory',
    'suppliers',
    'sales',
    'prescriptions',
    'dashboard',
    'reports',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    # WhiteNoise serves collected static files in production.
    'whitenoise.middleware.WhiteNoiseMiddleware',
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
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'dashboard.context_processors.pharmacy_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# Database Configuration
# Supports DATABASE_URL (e.g. postgresql://user:password@host:port/dbname)
# Falls back to local SQLite if DATABASE_URL is not set.

DATABASE_URL = (os.environ.get('DATABASE_URL') or '').strip()

# Tolerate common copy/paste mistakes from hosting dashboards: surrounding
# quotes, a trailing slash-less scheme ("postgresql//..."), or a pasted
# "DATABASE_URL=" prefix. Anything still malformed fails with a clear message
# instead of dj-database-url's cryptic "Scheme '://' is unknown".
DATABASE_URL = DATABASE_URL.strip('"\'').strip()
if DATABASE_URL.upper().startswith('DATABASE_URL='):
    DATABASE_URL = DATABASE_URL.split('=', 1)[1].strip().strip('"\'').strip()

if DATABASE_URL:
    if '://' not in DATABASE_URL and '//' in DATABASE_URL:
        # "postgresql//user:pass@host/db" -> "postgresql://user:pass@host/db"
        scheme, rest = DATABASE_URL.split('//', 1)
        DATABASE_URL = f'{scheme.rstrip(":")}://{rest}'

    _db_scheme = (
        DATABASE_URL.split('://', 1)[0].lower() if '://' in DATABASE_URL else ''
    )
    if _db_scheme not in {'postgres', 'postgresql', 'pgsql', 'postgis', 'sqlite'}:
        from django.core.exceptions import ImproperlyConfigured

        raise ImproperlyConfigured(
            'DATABASE_URL is malformed. Expected a URL such as '
            "'postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require', but the "
            f'value starts with {DATABASE_URL[:20]!r} (scheme {_db_scheme!r}). '
            'Check the hosting dashboard for surrounding quotes, a pasted '
            '"DATABASE_URL=" prefix, or a missing "://".'
        )

    # dj-database-url understands postgres:// URLs, query-string options such
    # as ?sslmode=require (needed by Neon), and connection reuse settings.
    DATABASES = {
        'default': dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=int(os.environ.get('DB_CONN_MAX_AGE', '0')),
            conn_health_checks=True,
        )
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }


# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators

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
# https://docs.djangoproject.com/en/6.1/topics/i18n/

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'Asia/Kolkata'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.1/howto/static-files/

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Media files (uploaded prescription images, invoices, etc.)
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# --- Object storage (S3-compatible: Backblaze B2, R2, S3) ----------------
# When AWS_STORAGE_BUCKET_NAME is set, uploaded prescription images live in a
# private bucket and are served through short-lived signed URLs. Without it the
# project falls back to local disk (development).
# Backblaze B2 is the default recommendation: 10 GB free, no credit card, and
# private buckets need no payment history.


def _storage_env(name, default=None):
    """Read a storage setting and strip paste artifacts.

    Dashboards frequently store a trailing newline (or quotes) in secret
    values. A newline in an access key produces an invalid SigV4 Authorization
    header, which surfaces as "Invalid header value" and a failed upload.
    """
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().strip('"\'').strip()


USE_S3_MEDIA = bool(_storage_env('AWS_STORAGE_BUCKET_NAME'))

if USE_S3_MEDIA:
    STORAGES = {
        'default': {
            'BACKEND': 'storages.backends.s3.S3Storage',
            'OPTIONS': {
                'bucket_name': _storage_env('AWS_STORAGE_BUCKET_NAME'),
                'endpoint_url': _storage_env('AWS_S3_ENDPOINT_URL'),
                'access_key': _storage_env('AWS_ACCESS_KEY_ID'),
                'secret_key': _storage_env('AWS_SECRET_ACCESS_KEY'),
                # Backblaze B2 requires its bucket region (e.g. us-west-004).
                # Cloudflare R2 uses 'auto'. Set AWS_S3_REGION_NAME accordingly.
                'region_name': _storage_env('AWS_S3_REGION_NAME', 'us-east-1'),
                # S3-compatible providers such as B2/R2 do not use object ACLs;
                # the bucket's own access policy controls privacy.
                'default_acl': None,
                # Generate time-limited signed URLs for private objects.
                'querystring_auth': True,
                'querystring_expire': int(
                    _storage_env('AWS_QUERYSTRING_EXPIRE', '3600')
                ),
                'file_overwrite': False,
                'signature_version': 's3v4',
            },
        },
        'staticfiles': {
            'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
        },
    }
else:
    STORAGES = {
        'default': {
            'BACKEND': 'django.core.files.storage.FileSystemStorage',
        },
        'staticfiles': {
            'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
        },
    }


# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# Login/Logout redirects
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'dashboard:home'
LOGOUT_REDIRECT_URL = 'login'


# Production Security Headers & Cookie Flags
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'

# Render (and most PaaS proxies) terminate TLS and forward this header.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

if not DEBUG:
    # Enabled when running in production mode. Render terminates TLS and
    # forwards X-Forwarded-Proto, so force HTTPS. The health probe is exempt
    # so the platform's check never receives a redirect.
    SECURE_SSL_REDIRECT = os.environ.get('DJANGO_SECURE_SSL_REDIRECT', 'True').lower() in ('true', '1')
    SECURE_REDIRECT_EXEMPT = [r'^health/$']
    SESSION_COOKIE_SECURE = os.environ.get('DJANGO_SESSION_COOKIE_SECURE', 'True').lower() in ('true', '1')
    CSRF_COOKIE_SECURE = os.environ.get('DJANGO_CSRF_COOKIE_SECURE', 'True').lower() in ('true', '1')
    SECURE_HSTS_SECONDS = int(os.environ.get('DJANGO_HSTS_SECONDS', '31536000'))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True


# Logging configuration for audit and operational diagnostics
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '[{asctime}] {levelname} {name}: {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': os.environ.get('DJANGO_LOG_LEVEL', 'INFO'),
            'propagate': True,
        },
        'pharmaflow': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': True,
        },
    },
}
