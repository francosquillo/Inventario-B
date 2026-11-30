"""Lectura, validacion y resumen del origen SQLite de la migracion de datos (C-07b, D1-D3).

Puro y sin red. El origen se abre SIEMPRE en solo lectura y nunca se llama a `inicializar_esquema`
sobre el (esa funcion migra la base al abrirla). Los informes identifican filas por tabla+id y
nunca incluyen hashes, salts ni contrasenas.
"""
import json
import re
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

TABLAS = (
    "usuarios", "categorias", "productos", "procesos", "servicios_generales", "servicio_chequeos",
    "ordenes", "orden_items", "orden_procesos", "orden_servicio", "orden_servicio_chequeos",
    "orden_chequeo_final", "movimientos",
)  # orden de insercion respetando claves foraneas (D4)

COLUMNAS = {
    "usuarios": ("id", "username", "password_hash", "salt", "created_at"),
    "categorias": ("id", "clave", "nombre"),
    "productos": ("id", "codigo", "nombre", "stock", "activo", "categoria_id"),
    "procesos": ("id", "clave", "nombre"),
    "servicios_generales": ("id", "clave", "nombre"),
    "servicio_chequeos": ("servicio_id", "posicion", "nombre"),
    "ordenes": (
        "id", "numero", "fecha", "usuario_id", "created_at", "cliente", "celular", "casco", "motor",
        "trailer", "fecha_ingreso", "fecha_egreso",
    ),
    "orden_items": ("orden_id", "producto_id", "cantidad", "precio_centavos"),
    "orden_procesos": ("orden_id", "posicion", "nombre", "personalizado", "precio_centavos"),
    "orden_servicio": ("orden_id", "nombre", "precio_centavos"),
    "orden_servicio_chequeos": ("orden_id", "posicion", "nombre"),
    "orden_chequeo_final": ("orden_id", "clave", "precio_centavos"),
    "movimientos": (
        "id", "fecha", "producto_id", "tipo", "cantidad", "usuario_id", "stock_anterior",
        "stock_nuevo",
    ),
}


class ErrorOrigen(Exception):
    """El origen no se puede usar; el mensaje no contiene secretos."""


def abrir_solo_lectura(ruta):
    """Abre el archivo en solo lectura. Si no existe, error que nombra la ruta (no lo crea)."""
    archivo = Path(ruta)
    if not archivo.is_file():
        raise ErrorOrigen(f"No existe el archivo de origen: {ruta}")
    try:
        conn = sqlite3.connect(f"{archivo.resolve().as_uri()}?mode=ro", uri=True)
    except sqlite3.Error as exc:
        raise ErrorOrigen(f"No se pudo abrir el origen {ruta} ({type(exc).__name__}).") from None
    try:
        conn.execute("PRAGMA schema_version").fetchone()  # un archivo que no es SQLite recien falla al leer
    except sqlite3.DatabaseError:
        conn.close()
        raise ErrorOrigen(f"El origen {ruta} no es una base SQLite válida. No se escribió nada.") from None
    conn.row_factory = sqlite3.Row
    return conn


def verificar_esquema(conn):
    """El origen debe tener las 13 tablas y sus columnas; si falta algo, error que lo nombra."""
    faltan = []
    for tabla in TABLAS:
        columnas = {f["name"] for f in conn.execute(f"PRAGMA table_info({tabla})")}
        if not columnas:
            faltan.append(tabla)
            continue
        faltan.extend(f"{tabla}.{c}" for c in COLUMNAS[tabla] if c not in columnas)
    if faltan:
        raise ErrorOrigen(
            "El origen no tiene el esquema vigente; falta: " + ", ".join(faltan) + ". "
            "Arrancá la app local sobre esa base para actualizarla y reintentá."
        )


# --- Lectura y conversion (D2) -------------------------------------------------------------------

ZONA_LOCAL = timezone(timedelta(hours=-3))
_BOOLEANOS = {"productos": ("activo",), "orden_procesos": ("personalizado",)}
_FECHAS = {"ordenes": ("fecha", "fecha_ingreso", "fecha_egreso")}
_INSTANTES = {"usuarios": ("created_at",), "ordenes": ("created_at",), "movimientos": ("fecha",)}
_RE_FECHA = re.compile(r"\d{4}-\d{2}-\d{2}")
_RE_CON_OFFSET = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}")
_RE_SIN_OFFSET = re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}")


@dataclass
class DatosOrigen:
    """Contenido del origen ya convertido a tipos de Postgres, por tabla y en orden de insercion."""

    tablas: dict


def _a_bool(valor):
    return {0: False, 1: True}.get(valor, valor) if isinstance(valor, int) else valor


def _a_fecha(valor):
    if isinstance(valor, str) and _RE_FECHA.fullmatch(valor):
        try:
            return date.fromisoformat(valor)
        except ValueError:
            pass
    return valor  # no interpretable (o NULL): `validar` lo reporta


def _a_instante(valor):
    """Con offset se respeta; sin offset es UTC (CURRENT_TIMESTAMP) y se expresa en -03:00."""
    if not isinstance(valor, str):
        return valor
    try:
        if _RE_CON_OFFSET.fullmatch(valor):
            return datetime.fromisoformat(valor)
        if _RE_SIN_OFFSET.fullmatch(valor):
            return datetime.fromisoformat(valor).replace(tzinfo=timezone.utc).astimezone(ZONA_LOCAL)
    except ValueError:
        pass
    return valor


def _convertir(tabla, fila):
    for col in _BOOLEANOS.get(tabla, ()):
        fila[col] = _a_bool(fila[col])
    for col in _FECHAS.get(tabla, ()):
        if fila[col] is not None:
            fila[col] = _a_fecha(fila[col])
    for col in _INSTANTES.get(tabla, ()):
        fila[col] = _a_instante(fila[col])
    return fila


def leer(conn):
    """Lee las 13 tablas (en orden de insercion) y convierte tipos. No valida: ver `validar`."""
    tablas = {}
    for tabla in TABLAS:
        columnas = ", ".join(COLUMNAS[tabla])
        filas = conn.execute(f"SELECT {columnas} FROM {tabla} ORDER BY rowid").fetchall()
        tablas[tabla] = [_convertir(tabla, dict(f)) for f in filas]
    return DatosOrigen(tablas)


# --- Validacion previa contra las restricciones de Postgres (D3) -----------------------------------

@dataclass(frozen=True)
class Problema:
    tabla: str
    id: object
    motivo: str


_RE_CLAVE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
PRECIO_MAX = 99_999_999_999
# Largo (de `btrim`) permitido del nombre por tabla, igual que schema.sql.
_NOMBRE_LARGO = {
    "categorias": (1, 40), "procesos": (1, 60), "servicios_generales": (1, 60),
    "servicio_chequeos": (1, 60), "orden_procesos": (1, 60), "orden_servicio": (1, 60),
    "orden_servicio_chequeos": (1, 60),
}
_CLAVE_CON_REGEX = ("categorias", "procesos", "servicios_generales")
# Tabla -> columnas que identifican la fila en los informes (sin valores sensibles).
_ID = {
    "servicio_chequeos": ("servicio_id", "posicion"), "orden_items": ("orden_id", "producto_id"),
    "orden_procesos": ("orden_id", "posicion"), "orden_servicio": ("orden_id",),
    "orden_servicio_chequeos": ("orden_id", "posicion"), "orden_chequeo_final": ("orden_id", "clave"),
}
# (tabla, columna, tabla referenciada).
_FKS = (
    ("productos", "categoria_id", "categorias"), ("servicio_chequeos", "servicio_id", "servicios_generales"),
    ("ordenes", "usuario_id", "usuarios"), ("orden_items", "orden_id", "ordenes"),
    ("orden_items", "producto_id", "productos"), ("orden_procesos", "orden_id", "ordenes"),
    ("orden_servicio", "orden_id", "ordenes"), ("orden_servicio_chequeos", "orden_id", "orden_servicio"),
    ("orden_chequeo_final", "orden_id", "ordenes"), ("movimientos", "producto_id", "productos"),
    ("movimientos", "usuario_id", "usuarios"),
)
# Unicidad sin distinguir mayusculas (`lower()` de Postgres): tabla -> (columnas de grupo, columna).
_UNICOS_LOWER = {
    "categorias": ((), "nombre"), "procesos": ((), "nombre"), "servicios_generales": ((), "nombre"),
    "servicio_chequeos": (("servicio_id",), "nombre"), "orden_procesos": (("orden_id",), "nombre"),
    "orden_servicio_chequeos": (("orden_id",), "nombre"),
}
# Unicidad exacta de columnas simples.
_UNICOS = {
    "usuarios": ("username",), "categorias": ("clave",), "productos": ("codigo",),
    "procesos": ("clave",), "servicios_generales": ("clave",), "ordenes": ("numero",),
}


def _id_de(tabla, fila):
    columnas = _ID.get(tabla, ("id",))
    return ",".join(f"{c}={fila[c]}" for c in columnas) if len(columnas) > 1 else fila[columnas[0]]


def _es_entero(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _largo_ok(texto, minimo, maximo):
    return isinstance(texto, str) and minimo <= len(texto.strip()) <= maximo


def _chequear_fila(tabla, f, aviso):
    """Restricciones de columna de una fila (tipos y CHECK de schema.sql)."""
    for col in _FECHAS.get(tabla, ()):
        if f[col] is not None and not isinstance(f[col], date):
            aviso("fecha no interpretable" if col == "fecha" else f"{col} no interpretable")
    for col in _INSTANTES.get(tabla, ()):
        if not isinstance(f[col], datetime):
            aviso("fecha no interpretable" if col == "fecha" else f"{col} no interpretable")
    for col in _BOOLEANOS.get(tabla, ()):
        if not isinstance(f[col], bool):
            aviso(f"{col} no es booleano")
    if tabla in _NOMBRE_LARGO and not _largo_ok(f["nombre"], *_NOMBRE_LARGO[tabla]):
        minimo, maximo = _NOMBRE_LARGO[tabla]
        aviso(f"nombre fuera de rango ({minimo}-{maximo} caracteres)")
    if tabla in _CLAVE_CON_REGEX and not (
        isinstance(f["clave"], str) and 1 <= len(f["clave"]) <= 30 and _RE_CLAVE.fullmatch(f["clave"])
    ):
        aviso("clave invalida")
    if f.get("precio_centavos") is not None and not (
        _es_entero(f["precio_centavos"]) and 0 <= f["precio_centavos"] <= PRECIO_MAX
    ):
        aviso("precio_centavos fuera de rango")
    if "posicion" in f and not (_es_entero(f["posicion"]) and f["posicion"] >= 1):
        aviso("posicion invalida")
    if tabla == "productos":
        if not (isinstance(f["nombre"], str) and f["nombre"].strip()):
            aviso("nombre vacio")
        if not (_es_entero(f["stock"]) and f["stock"] >= 0):
            aviso("stock invalido")
    elif tabla == "ordenes":
        _chequear_orden(f, aviso)
    elif tabla == "orden_items" and not (_es_entero(f["cantidad"]) and f["cantidad"] > 0):
        aviso("cantidad invalida")
    elif tabla == "orden_chequeo_final":
        from inventario.domain.chequeo_final import CLAVES_CHEQUEO_FINAL

        if f["clave"] not in CLAVES_CHEQUEO_FINAL:
            aviso("clave de chequeo final invalida")
    elif tabla == "movimientos":
        _chequear_movimiento(f, aviso)


def _chequear_orden(f, aviso):
    for col, maximo in (("cliente", 80), ("casco", 60), ("motor", 60), ("trailer", 60)):
        if f[col] is not None and not _largo_ok(f[col], 1, maximo):
            aviso(f"{col} fuera de rango")
    if f["celular"] is not None and not (isinstance(f["celular"], str) and 6 <= len(f["celular"]) <= 20):
        aviso("celular fuera de rango")
    ingreso, egreso = f["fecha_ingreso"], f["fecha_egreso"]
    if isinstance(ingreso, date) and isinstance(egreso, date) and egreso < ingreso:
        aviso("fecha_egreso anterior a fecha_ingreso")


def _chequear_movimiento(f, aviso):
    tipo, anterior, nuevo = f["tipo"], f["stock_anterior"], f["stock_nuevo"]
    if tipo not in ("ingreso", "egreso", "ajuste"):
        aviso("tipo invalido")
    if not (_es_entero(f["cantidad"]) and f["cantidad"] > 0):
        aviso("cantidad invalida")
    for col, v in (("stock_anterior", anterior), ("stock_nuevo", nuevo)):
        if v is not None and not (_es_entero(v) and v >= 0):
            aviso(f"{col} invalido")
    if (tipo == "ajuste") != (anterior is not None) or (tipo == "ajuste") != (nuevo is not None):
        aviso("stock_anterior/stock_nuevo incoherentes con el tipo")
    elif tipo == "ajuste" and _es_entero(anterior) and _es_entero(nuevo) and _es_entero(f["cantidad"]):
        if nuevo == anterior or f["cantidad"] != abs(nuevo - anterior):
            aviso("ajuste incoherente con stock_anterior/stock_nuevo")


def validar(datos):
    """Todos los problemas del origen frente a Postgres, con tabla + id + motivo (nunca valores)."""
    problemas = []
    t = datos.tablas
    for tabla in TABLAS:
        for f in t[tabla]:
            def aviso(motivo, _tabla=tabla, _f=f):
                problemas.append(Problema(_tabla, _id_de(_tabla, _f), motivo))

            for columna, valor in f.items():
                if isinstance(valor, str) and "\x00" in valor:
                    aviso(f"{columna} contiene un caracter nulo")
            _chequear_fila(tabla, f, aviso)

    for tabla, columnas in _UNICOS.items():
        for col in columnas:
            _duplicados(problemas, tabla, t[tabla], (), col, lambda v: v)
    for tabla, (grupo, col) in _UNICOS_LOWER.items():
        _duplicados(problemas, tabla, t[tabla], grupo, col, str.lower)

    ids = {tabla: {f[_ID.get(tabla, ("id",))[0]] for f in t[tabla]} for tabla in TABLAS}
    for tabla, col, destino in _FKS:
        for f in t[tabla]:
            if f[col] is not None and f[col] not in ids[destino]:
                problemas.append(
                    Problema(tabla, _id_de(tabla, f), f"{col} referencia una fila inexistente de {destino}")
                )
    return problemas


def _duplicados(problemas, tabla, filas, grupo, col, normalizar):
    vistos = {}
    for f in filas:
        if not isinstance(f[col], str):
            continue
        clave = (tuple(f[g] for g in grupo), normalizar(f[col]))
        vistos.setdefault(clave, []).append(f)
    for repetidas in vistos.values():
        if len(repetidas) > 1:
            for f in repetidas:
                problemas.append(Problema(tabla, _id_de(tabla, f), f"{col} duplicado"))


def formatear_problemas(problemas):
    return "\n".join(f"- {p.tabla} [{p.id}]: {p.motivo}" for p in problemas)


# --- Resumen, payload y tope de tamano (D4) --------------------------------------------------------

TABLAS_CON_ID = ("usuarios", "categorias", "productos", "procesos", "servicios_generales", "ordenes", "movimientos")
TOPE_MB_DEFECTO = 5


def resumir(datos):
    """Cifras de control: filas por tabla, sumas de cantidades y max id (se compara con el destino)."""
    t = datos.tablas
    return {
        "filas": {tabla: len(t[tabla]) for tabla in TABLAS},
        "stock_total": sum(f["stock"] for f in t["productos"]),
        "items_cantidad": sum(f["cantidad"] for f in t["orden_items"]),
        "movimientos_cantidad": sum(f["cantidad"] for f in t["movimientos"]),
        "max_id": {tabla: max((f["id"] for f in t[tabla]), default=None) for tabla in TABLAS_CON_ID},
    }


def formatear_resumen(resumen):
    lineas = [f"- {tabla}: {n}" for tabla, n in resumen["filas"].items()]
    lineas.append(f"- stock total: {resumen['stock_total']}")
    lineas.append(f"- suma de cantidades en órdenes: {resumen['items_cantidad']}")
    lineas.append(f"- suma de cantidades en movimientos: {resumen['movimientos_cantidad']}")
    return "\n".join(lineas)


def _a_json(valor):
    return valor.isoformat() if isinstance(valor, (date, datetime)) else valor


def a_payload(datos):
    """Datos como estructura JSON (fechas ISO), el argumento `p_datos` de `importar_datos`."""
    return {tabla: [{c: _a_json(v) for c, v in f.items()} for f in filas] for tabla, filas in datos.tablas.items()}


def tamano_payload(datos):
    """Bytes del JSON que se enviaria a la base."""
    return len(json.dumps(a_payload(datos), ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def verificar_tope(datos, tope_bytes=TOPE_MB_DEFECTO * 1024 * 1024):
    """Error con tamano y tope si la copia no entra (nunca se divide, Q4)."""
    tamano = tamano_payload(datos)
    if tamano > tope_bytes:
        raise ErrorOrigen(
            f"Los datos a copiar ocupan {tamano} bytes y el tope es {tope_bytes} bytes; "
            "no se divide la copia. No se escribió nada."
        )
    return tamano
