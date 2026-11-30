"""Lectura de configuración desde variables de entorno."""
import os

ENV_DB_PATH = "INVENTARIO_DB_PATH"
ENV_ADMIN_PASSWORD = "ADMIN_DEFAULT_PASSWORD"
DB_PATH_POR_DEFECTO = "inventario.db"


def _variable_no_vacia(nombre):
    valor = os.environ.get(nombre)
    if valor is None or not valor.strip():
        return None
    return valor


def ruta_db():
    return os.environ.get(ENV_DB_PATH) or DB_PATH_POR_DEFECTO


def password_admin():
    return _variable_no_vacia(ENV_ADMIN_PASSWORD)


ENV_SECRET_KEY = "SECRET_KEY"
ENV_SESSION_HTTPS_ONLY = "SESSION_HTTPS_ONLY"
_VALORES_VERDADEROS = frozenset({"1", "true"})


def secret_key():
    return _variable_no_vacia(ENV_SECRET_KEY)


def session_https_only():
    valor = os.environ.get(ENV_SESSION_HTTPS_ONLY, "")
    return valor.strip().lower() in _VALORES_VERDADEROS


ENV_BACKEND = "INVENTARIO_BACKEND"
ENV_SUPABASE_URL = "SUPABASE_URL"
ENV_SUPABASE_KEY = "SUPABASE_KEY"
BACKENDS_VALIDOS = ("sqlite", "supabase")


def normalizar_backend(valor):
    """`sqlite` si `valor` es None o vacio; se normaliza a minusculas y se valida."""
    valor = (valor or "").strip().lower()
    if not valor:
        return "sqlite"
    if valor not in BACKENDS_VALIDOS:
        raise RuntimeError(
            f"Valor inválido en {ENV_BACKEND}. Valores válidos: "
            + ", ".join(BACKENDS_VALIDOS)
            + "."
        )
    return valor


def backend():
    """Backend de datos: `sqlite` por defecto; el valor se normaliza a minusculas."""
    return normalizar_backend(os.environ.get(ENV_BACKEND))


def supabase_url():
    return _variable_no_vacia(ENV_SUPABASE_URL)


def supabase_key():
    return _variable_no_vacia(ENV_SUPABASE_KEY)
