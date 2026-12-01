"""Arranque de produccion (Vercel): solo backend Supabase y cookie de sesion siempre Secure.

`index.py` (raiz del repo) es el entrypoint que Vercel detecta; la diferencia entre local y produccion
vive aca y no en `crear_app` (C-08, D2/D3). Nunca se incluyen valores de variables en los errores.
"""
import os

from inventario import config
from inventario.api.app import crear_app

VARIABLES_OBLIGATORIAS = (config.ENV_SECRET_KEY, config.ENV_SUPABASE_URL, config.ENV_SUPABASE_KEY)


def _valor(entorno, nombre):
    valor = entorno.get(nombre)
    return valor.strip() if valor and valor.strip() else None


def crear_app_produccion(entorno=None):
    """Crea la app de produccion a partir de `entorno` (mapeo; por defecto `os.environ`)."""
    entorno = os.environ if entorno is None else entorno
    if config.normalizar_backend(entorno.get(config.ENV_BACKEND)) != "supabase":
        raise RuntimeError(
            f"En produccion {config.ENV_BACKEND} debe ser 'supabase' "
            "(SQLite no es persistente en Vercel)."
        )
    faltantes = [n for n in VARIABLES_OBLIGATORIAS if _valor(entorno, n) is None]
    if faltantes:
        raise RuntimeError(
            "Faltan variables de entorno obligatorias en produccion: " + ", ".join(faltantes)
        )
    return crear_app(
        backend="supabase",
        secret_key=_valor(entorno, config.ENV_SECRET_KEY),
        supabase_url=_valor(entorno, config.ENV_SUPABASE_URL),
        supabase_key=_valor(entorno, config.ENV_SUPABASE_KEY),
        https_only=True,  # Vercel solo sirve HTTPS; SESSION_HTTPS_ONLY se ignora a proposito
        password_admin=None,
    )
