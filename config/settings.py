"""Configuração do portal. Segredos e endereços vêm de variáveis de ambiente."""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def obrigatoria(nome):
    valor = os.environ.get(nome, "")
    if not valor:
        raise ImproperlyConfigured(f"Defina a variável de ambiente {nome}.")
    return valor


def lista(nome):
    return [
        item.strip() for item in os.environ.get(nome, "").split(",") if item.strip()
    ]


SECRET_KEY = obrigatoria("DJANGO_SECRET_KEY")
DEBUG = os.environ.get("DJANGO_DEBUG") == "1"
ALLOWED_HOSTS = lista("DJANGO_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = lista("DJANGO_CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "contas",
    "aprovacao",
    "paginas",
    "registro",
    "catalogo",
    "modelos3d",
    "turismo",
    "acoes",
    "dinotour",
    "exemplos",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    # Antes do CSRF, que lê o corpo inteiro do envio.
    "contas.acesso.EnvioSoComLogin",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "contas.acesso.TrocaDeSenhaObrigatoria",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# O portal de teste do Render (render.yaml), que não tem Nginx, mas tem HTTPS.
RENDER = os.environ.get("PORTAL_RENDER") == "1"
if RENDER:
    MIDDLEWARE[1:1] = [
        "config.render.SemNginx",
        "whitenoise.middleware.WhiteNoiseMiddleware",
    ]
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = RENDER

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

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
                "contas.context_processors.atalhos",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": obrigatoria("POSTGRES_DB"),
        "USER": obrigatoria("POSTGRES_USER"),
        "PASSWORD": obrigatoria("POSTGRES_PASSWORD"),
        "HOST": os.environ.get("POSTGRES_HOST") or "banco",
        "PORT": os.environ.get("POSTGRES_PORT") or "5432",
        # Em segundos: sem isso, um banco travado prende o processo.
        "OPTIONS": {"connect_timeout": 3},
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "contas.Usuario"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{nome}"}
    for nome in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]

LOGIN_URL = "contas:entrar"
LOGIN_REDIRECT_URL = "contas:painel"
LOGOUT_REDIRECT_URL = "contas:entrar"

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Fortaleza"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Saída de `npm run build` em frontend/. Pode não existir (testes, por exemplo).
_FRONT = BASE_DIR / "frontend" / "dist"
STATICFILES_DIRS = [_FRONT] if _FRONT.is_dir() else []

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
# No servidor, o Django confere e o Nginx entrega os STL (docker/nginx.conf).
NGINX_ENTREGA = os.environ.get("PORTAL_NGINX_ENTREGA") == "1"

# Desenho do mapa do Dinotour: o único arquivo que vem de outro site. O crédito é
# HTML escrito por quem configura o servidor.
MAPA_URL = os.environ.get("PORTAL_MAPA_URL") or (
    "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png"
)
MAPA_CREDITO = os.environ.get("PORTAL_MAPA_CREDITO") or (
    "Dados do mapa: © colaboradores do "
    '<a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>, '
    '<a href="http://viewfinderpanoramas.org">SRTM</a> | Desenho: © '
    '<a href="https://opentopomap.org">OpenTopoMap</a> '
    '(<a href="https://creativecommons.org/licenses/by-sa/3.0/">CC-BY-SA</a>)'
)

# Deixa `carregar_exemplos` rodar. Só em portal de teste.
EXEMPLOS = os.environ.get("PORTAL_EXEMPLOS") == "1"
# Deixa `recomecar_do_zero` apagar o banco inteiro. Só no portal de teste do Render.
DESCARTAVEL = os.environ.get("PORTAL_DESCARTAVEL") == "1"
# Criada e esvaziada por docker/entrada.sh. Sem ela, vale a pasta do sistema.
_TEMPORARIOS = MEDIA_ROOT / "temporarios"
FILE_UPLOAD_TEMP_DIR = _TEMPORARIOS if _TEMPORARIOS.is_dir() else None

# Não há redirecionamento para HTTPS, HSTS nem, fora do Render, cookies só de
# HTTPS: o portal ainda é servido por HTTP. Isso entra junto com a mudança do HTTPS.
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
