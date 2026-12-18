"""Configuración de la API en Vercel."""

import os

from django.conf.global_settings import STORAGES

from .prod import *  # noqa: F403
from .prod import ALLOWED_HOSTS, BASE_DIR, DATABASES, Q_CLUSTER, env

DATABASES["default"]["CONN_MAX_AGE"] = 0
Q_CLUSTER = {**Q_CLUSTER, "sync": True}
STORAGES = {
    **STORAGES,
    "default": {"BACKEND": "apps.conocimiento.almacenamiento.AlmacenamientoPostgres"},
}
os.environ.setdefault("TESSDATA_PREFIX", str(BASE_DIR / "ocr"))
ALLOWED_HOSTS += [host for host in (env("VERCEL_URL"), env("VERCEL_PROJECT_PRODUCTION_URL")) if host]
