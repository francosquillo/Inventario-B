"""Migracion unica de datos SQLite -> Supabase (C-07b, D1/D4): `python -m inventario.herramientas.migrar_a_supabase`.

Herramienta de mantenimiento que el dueño corre una vez (no es una CLI de operacion del inventario).
Nunca imprime la clave, hashes ni salts.
"""
from inventario.herramientas import origen_sqlite as o


class ErrorDestino(Exception):
    """El destino no admite la copia; el mensaje no contiene secretos."""


def importar(cliente, datos):
    """Copia todo en una transaccion (RPC `importar_datos`). Devuelve el resumen del destino."""
    from postgrest.exceptions import APIError

    try:
        return cliente.rpc("importar_datos", {"p_datos": o.a_payload(datos)}).execute().data
    except APIError as exc:
        if "destino_no_vacio" in (exc.message or ""):
            raise ErrorDestino("El destino no está vacío: usá un proyecto recién creado.") from None
        raise ErrorDestino(f"La base rechazó la copia (código {exc.code}); no se escribió nada.") from None


def resumen_destino(cliente):
    return cliente.rpc("resumen_datos").execute().data


def verificar(cliente, datos):
    """Compara destino y origen (filas, stock, cantidades, max id). Devuelve las diferencias."""
    esperado = o.resumir(datos)
    real = resumen_destino(cliente)
    diferencias = []
    for tabla, n in esperado["filas"].items():
        if real["filas"][tabla] != n:
            diferencias.append(f"{tabla}: origen {n} filas, destino {real['filas'][tabla]}")
    for clave, nombre in (
        ("stock_total", "stock total"),
        ("items_cantidad", "suma de cantidades de órdenes"),
        ("movimientos_cantidad", "suma de cantidades de movimientos"),
    ):
        if real[clave] != esperado[clave]:
            diferencias.append(f"{nombre}: origen {esperado[clave]}, destino {real[clave]}")
    for tabla, maximo in esperado["max_id"].items():
        if real["max_id"][tabla] != maximo:
            diferencias.append(f"{tabla}: id máximo origen {maximo}, destino {real['max_id'][tabla]}")
    return diferencias


# --- CLI de operador (D4/D5) -----------------------------------------------------------------------

def _argumentos(argv):
    import argparse

    parser = argparse.ArgumentParser(
        prog="python -m inventario.herramientas.migrar_a_supabase",
        description="Copia única de una base SQLite a un proyecto Supabase vacío (todo o nada).",
    )
    parser.add_argument("--origen", required=True, help="archivo SQLite de origen (se abre en solo lectura)")
    parser.add_argument("--simular", action="store_true", help="informa conteos, tamaño y problemas sin escribir")
    parser.add_argument("--tope-mb", type=float, default=o.TOPE_MB_DEFECTO, help="tamaño máximo de la copia")
    return parser.parse_args(argv)


def _identificador(url):
    from urllib.parse import urlparse

    return (urlparse(url).hostname or "").split(".")[0]


def _leer_origen(ruta):
    conn = o.abrir_solo_lectura(ruta)
    try:
        o.verificar_esquema(conn)
        return o.leer(conn)
    finally:
        conn.close()


def main(argv=None, *, cliente=None, url=None, entrada=input, cliente_verificacion=None):
    """Devuelve el codigo de salida: 0 ok, 1 rechazo o diferencias, 2 sin conexion/entorno (nada
    copiado salvo que el mensaje diga lo contrario) y 3 copia hecha pero verificacion no ejecutada.

    `cliente`/`url` se inyectan en los tests (proyecto de prueba); `cliente_verificacion` permite
    verificar con otro cliente (por defecto el mismo que copia)."""
    import sys

    args = _argumentos(argv)
    try:
        datos = _leer_origen(args.origen)
        problemas = o.validar(datos)
        if problemas:
            print(f"El origen tiene {len(problemas)} problema(s); no se escribió nada:", file=sys.stderr)
            print(o.formatear_problemas(problemas), file=sys.stderr)
            return 1
        tamano = o.verificar_tope(datos, int(args.tope_mb * 1024 * 1024))
    except o.ErrorOrigen as exc:
        print(str(exc), file=sys.stderr)
        return 1

    cerrar = False
    if cliente is None:
        from inventario import config
        from inventario.repositories.supabase_repo import crear_cliente

        url, clave = config.supabase_url(), config.supabase_key()
        if not url or not clave:
            print(f"Faltan {config.ENV_SUPABASE_URL} y/o {config.ENV_SUPABASE_KEY} en el entorno.", file=sys.stderr)
            return 2
        cliente, cerrar = crear_cliente(url, clave), True
    try:
        return _migrar(args, datos, tamano, cliente, url, entrada, cliente_verificacion or cliente)
    finally:
        if cerrar:
            from inventario.repositories.supabase_repo import cerrar_cliente

            cerrar_cliente(cliente)


def _migrar(args, datos, tamano, cliente, url, entrada, cliente_verificacion):
    import sys

    try:
        if not resumen_destino(cliente)["destino_vacio"]:
            print("El destino no está vacío: usá un proyecto recién creado. No se escribió nada.", file=sys.stderr)
            return 1
    except Exception as exc:  # noqa: BLE001 - solo el tipo, sin detalles que puedan traer la URL o la clave
        print(f"No se pudo consultar el destino ({type(exc).__name__}). No se escribió nada.", file=sys.stderr)
        return 2

    proyecto = _identificador(url)
    print(f"Proyecto destino: {proyecto}")
    print("Filas a copiar:")
    print(o.formatear_resumen(o.resumir(datos)))
    print(f"Tamaño de la copia: {tamano} bytes (tope {int(args.tope_mb * 1024 * 1024)} bytes)")
    if args.simular:
        print("Simulación: no se escribió nada.")
        return 0

    respuesta = entrada(f"Confirmación: escribí el identificador del proyecto ({proyecto}) para migrar: ")
    if respuesta.strip() != proyecto:
        print("El identificador no coincide. No se escribió nada.", file=sys.stderr)
        return 1
    try:
        importar(cliente, datos)
    except ErrorDestino as exc:
        print(f"{exc} No se escribió nada.", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 - red/TLS: solo el tipo, nunca URL ni clave
        print(f"Falló la copia ({type(exc).__name__}); verificá el destino antes de reintentar.", file=sys.stderr)
        return 2
    try:
        diferencias = verificar(cliente_verificacion, datos)
    except Exception as exc:  # noqa: BLE001 - solo el tipo, nunca URL ni clave
        print(
            f"La copia SÍ se hizo, pero la verificación posterior no pudo ejecutarse ({type(exc).__name__}). "
            "No reintentes la migración: verificá a mano con `select public.resumen_datos();` "
            "y comparalo con los conteos de arriba.",
            file=sys.stderr,
        )
        return 3
    if diferencias:
        print("La verificación posterior encontró diferencias:", file=sys.stderr)
        print("\n".join(f"- {d}" for d in diferencias), file=sys.stderr)
        return 1
    print("Migración completa: todas las tablas coinciden en cantidad de filas y el stock total coincide.")
    return 0


if __name__ == "__main__":
    import sys

    from dotenv import load_dotenv

    load_dotenv()  # no pisa variables ya definidas en el entorno
    sys.exit(main())
