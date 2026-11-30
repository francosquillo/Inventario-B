"""Soporte de los tests contra el proyecto Supabase DE PRUEBA (C-07a, D7/S7).

Las credenciales (`SUPABASE_TEST_URL`, `SUPABASE_TEST_KEY`, opcional `SUPABASE_TEST_ANON_KEY`) salen
del entorno o del `.env` local, SIN cargar el resto del `.env` en el entorno del proceso. Nunca se
imprime ni se loguea ningun valor. Sin credenciales los tests se omiten con un motivo explicito
(en verify un skip es bloqueante). Lo reutiliza C-07b para los tests de migracion.
"""
import atexit
import os
import unittest
from pathlib import Path

from dotenv import dotenv_values

RAIZ = Path(__file__).resolve().parent.parent
ENV_URL = "SUPABASE_TEST_URL"
ENV_KEY = "SUPABASE_TEST_KEY"
ENV_ANON = "SUPABASE_TEST_ANON_KEY"
ENV_URL_PRODUCCION = "SUPABASE_URL"
_cache = {}


def _valor(nombre):
    """Valor de una variable del entorno o, si falta, del `.env` (None si no esta o esta vacia)."""
    valor = os.environ.get(nombre)
    if not (valor or "").strip():
        if "dotenv" not in _cache:
            _cache["dotenv"] = dotenv_values(RAIZ / ".env")
        valor = _cache["dotenv"].get(nombre)
    return valor.strip() if valor and valor.strip() else None


def url_de_prueba():
    return _valor(ENV_URL)


def key_de_prueba():
    return _valor(ENV_KEY)


def anon_key_de_prueba():
    return _valor(ENV_ANON)


def disponible():
    return url_de_prueba() is not None and key_de_prueba() is not None


MOTIVO_OMITIDO = (
    f"Sin proyecto Supabase de prueba: definir {ENV_URL} y {ENV_KEY} en .env "
    "(estos tests se omiten; en verify un skip es bloqueante)."
)
requiere_supabase = unittest.skipUnless(disponible(), MOTIVO_OMITIDO)
requiere_anon = unittest.skipUnless(
    disponible() and anon_key_de_prueba() is not None,
    f"Sin clave publica de prueba: definir {ENV_ANON} en .env.",
)


def verificar_no_es_produccion(url_prueba, url_produccion):
    """Se niega a seguir si el proyecto de prueba es el de produccion (S7)."""
    if url_produccion and url_prueba and url_prueba.strip() == url_produccion.strip():
        raise RuntimeError(
            f"{ENV_URL} es igual a {ENV_URL_PRODUCCION}: los tests borran datos y nunca deben "
            "apuntar al proyecto real."
        )


def cliente_de_prueba(clave=None):
    """Cliente del proyecto de prueba (con la clave secreta, o con `clave` si se indica)."""
    from inventario.repositories.supabase_repo import crear_cliente

    verificar_no_es_produccion(url_de_prueba(), _valor(ENV_URL_PRODUCCION))
    return crear_cliente(url_de_prueba(), clave or key_de_prueba())


def cliente_reiniciado():
    """Cliente compartido por proceso con las 13 tablas vacias y los catalogos iniciales."""
    if "cliente" not in _cache:
        _cache["cliente"] = cliente_de_prueba()
        atexit.register(_cache["cliente"].postgrest.aclose)  # sin sockets TLS colgados al salir
    _cache["cliente"].rpc("_test_reiniciar").execute()
    return _cache["cliente"]
