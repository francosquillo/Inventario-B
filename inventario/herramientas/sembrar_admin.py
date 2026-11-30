"""Crea el usuario `admin` en Supabase: `python -m inventario.herramientas.sembrar_admin` (C-07a, D6).

Herramienta de operador de un solo uso (no es una CLI de operacion del inventario). Exige
INVENTARIO_BACKEND=supabase, SUPABASE_URL, SUPABASE_KEY y ADMIN_DEFAULT_PASSWORD no vacia; guarda
solo el hash PBKDF2 con salt y no hace nada si `admin` ya existe. Nunca imprime la contrasena,
la clave ni la URL. No usar si los datos se van a migrar (el `admin` viene del origen, C-07b).
"""
import sys

from inventario import config
from inventario.services.inicializacion_service import ADMIN_USERNAME, sembrar_admin


def _faltantes(nombres_y_valores):
    return [nombre for nombre, valor in nombres_y_valores if not valor]


def main(argv=None, usuarios=None):
    """Devuelve el codigo de salida. `usuarios` (repositorio) se inyecta en los tests."""
    try:
        backend = config.backend()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if backend != "supabase":
        print(
            f"Este comando es solo para Supabase: definí {config.ENV_BACKEND}=supabase.",
            file=sys.stderr,
        )
        return 2
    faltan = _faltantes(
        (
            (config.ENV_SUPABASE_URL, config.supabase_url()),
            (config.ENV_SUPABASE_KEY, config.supabase_key()),
            (config.ENV_ADMIN_PASSWORD, config.password_admin()),
        )
    )
    if faltan:
        print("Faltan variables de entorno: " + ", ".join(faltan) + ".", file=sys.stderr)
        return 2

    if usuarios is None:
        from inventario.repositories.supabase_repo import (
            SupabaseUsuarioRepository,
            cerrar_cliente,
            crear_cliente,
            verificar_esquema,
        )

        cliente = crear_cliente(config.supabase_url(), config.supabase_key())
        try:
            try:
                verificar_esquema(cliente)
            except RuntimeError as exc:
                print(str(exc), file=sys.stderr)
                return 2
            return _sembrar(SupabaseUsuarioRepository(cliente))
        finally:
            cerrar_cliente(cliente)
    return _sembrar(usuarios)


def _sembrar(usuarios):
    if usuarios.obtener_por_username(ADMIN_USERNAME) is not None:
        print(f"El usuario '{ADMIN_USERNAME}' ya existe: no se cambió nada.")
        return 0
    sembrar_admin(usuarios, config.password_admin())
    print(f"Usuario '{ADMIN_USERNAME}' creado.")
    return 0


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()  # no pisa variables ya definidas en el entorno
    sys.exit(main())
