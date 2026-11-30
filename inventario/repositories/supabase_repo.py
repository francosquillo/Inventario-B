"""Implementacion Supabase (API de tablas + funciones RPC) de los repositorios (C-07a, D2/D3/D5).

Unico modulo que importa `supabase`/`postgrest`. Sin FastAPI. Las operaciones multi-tabla son
funciones RPC todo-o-nada (`supabase/schema.sql`); las de una fila usan la API de tablas. Nunca se
loguean URLs, claves ni cuerpos de request.
"""
import json
import logging
from datetime import date, datetime, timedelta

from postgrest.exceptions import APIError

from inventario.domain.chequeo_final import CLAVES_CHEQUEO_FINAL, NOMBRES_CHEQUEO_FINAL
from inventario.domain.entities import (
    AjusteStock,
    Categoria,
    ChequeoFinal,
    DatosOrden,
    Faltante,
    ItemOrden,
    Movimiento,
    Orden,
    Proceso,
    ProcesoOrden,
    Producto,
    ProductoEnOrdenes,
    ProductoUsado,
    Reintegro,
    ResultadoBorradoOrden,
    ResultadoEdicionOrden,
    ResultadoIngreso,
    ResultadoModificacion,
    ServicioGeneral,
    ServicioOrden,
    Usuario,
)
from inventario.domain.errors import (
    CategoriaDuplicada,
    CategoriaEnUso,
    CategoriaNoEncontrada,
    DatosInvalidos,
    NombreRequerido,
    OrdenDuplicada,
    OrdenNoEncontrada,
    ProcesoDuplicado,
    ProcesoNoEncontrado,
    ProductoDuplicado,
    ProductoNoEncontrado,
    ProductosInexistentes,
    ProductosNoEncontrados,
    ServicioGeneralDuplicado,
    ServicioGeneralNoEncontrado,
    StockInsuficiente,
    StockInsuficienteOrden,
)
from inventario.domain.tiempo import ZONA_AR
from inventario.repositories.base import (
    CategoriaRepository,
    MovimientoRepository,
    OrdenRepository,
    ProcesoRepository,
    ProductoRepository,
    ServicioGeneralRepository,
    StockRepository,
    UsuarioRepository,
)
from inventario.repositories.fabrica import Repositorios

UNIQUE_VIOLATION = "23505"
FOREIGN_KEY_VIOLATION = "23503"
ERROR_DE_NEGOCIO = "P0001"  # errcode de `raise exception` en las funciones (protocolo D2)
_PAGINA = 1000  # filas por pagina de PostgREST (el tope por defecto del servidor)
_POSICION_CHEQUEO = {clave: i for i, clave in enumerate(CLAVES_CHEQUEO_FINAL)}
_MINUSCULAS_ASCII = {c: c + 32 for c in range(ord("A"), ord("Z") + 1)}


ESQUEMA_VERSION = 1
FUNCION_VERSION = "esquema_version"
MENSAJE_ESQUEMA_FALTANTE = (
    "Falta aplicar supabase/schema.sql en la base de Supabase "
    "(la función de verificación del esquema no existe)."
)


def crear_cliente(url, key):
    """Cliente sincrono del proyecto. `key` es la clave secreta: solo vive en el backend."""
    from supabase import create_client

    # httpx loguea la URL de cada request en INFO: no se deja salir la del proyecto a los logs.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    return create_client(url, key)


def cerrar_cliente(cliente):
    """Cierra la sesion HTTP (conexiones TLS) del cliente."""
    cliente.postgrest.aclose()


def verificar_esquema(cliente, funcion=FUNCION_VERSION):
    """Falla con un mensaje SIN secretos si la base no responde o no tiene el esquema esperado."""
    try:
        version = cliente.rpc(funcion).execute().data
    except APIError as exc:
        if exc.code in ("PGRST202", "42883"):  # la funcion no existe: falta aplicar el esquema
            raise RuntimeError(MENSAJE_ESQUEMA_FALTANTE) from None
        raise RuntimeError(
            f"No se pudo verificar el esquema de Supabase (código {exc.code})."
        ) from None
    except Exception as exc:  # noqa: BLE001 - red/DNS/TLS: solo se informa el tipo, sin detalles
        raise RuntimeError(
            f"No se pudo conectar con Supabase ({type(exc).__name__})."
        ) from None
    if version != ESQUEMA_VERSION:
        raise RuntimeError(
            f"La versión del esquema de Supabase no es la esperada ({ESQUEMA_VERSION}): "
            "volvé a aplicar supabase/schema.sql."
        )


# --- Traduccion de errores RPC -> dominio (un solo lugar) ---
def _detalle(exc):
    try:
        detalle = json.loads(exc.details) if isinstance(exc.details, str) else exc.details
    except ValueError:
        detalle = None
    return detalle if isinstance(detalle, dict) else {}


def _a_error_de_dominio(exc):
    """Excepcion de dominio equivalente a un error de negocio de las RPC, o None si no lo es."""
    if exc.code != ERROR_DE_NEGOCIO:
        return None
    d = _detalle(exc)
    codigo = exc.message
    if codigo == "orden_duplicada":
        return OrdenDuplicada(d["numero"])
    if codigo == "orden_no_encontrada":
        return OrdenNoEncontrada(d["numero"])
    if codigo == "productos_no_encontrados":
        return ProductosNoEncontrados(d["codigos"])
    if codigo == "productos_inexistentes":
        return ProductosInexistentes(d["codigos"])
    if codigo == "stock_insuficiente":
        return StockInsuficiente(d["codigo"], d["disponible"], d["solicitado"])
    if codigo == "stock_insuficiente_orden":
        return StockInsuficienteOrden(
            [Faltante(f["codigo"], f["disponible"], f["solicitado"]) for f in d["faltantes"]]
        )
    if codigo == "nombre_requerido":
        return NombreRequerido(d["codigo"])
    if codigo == "producto_duplicado":
        return ProductoDuplicado(d["codigo"])
    if codigo == "producto_no_encontrado":
        return ProductoNoEncontrado(d["codigo"])
    if codigo == "servicio_sin_conservar":
        return DatosInvalidos("La orden no tiene un servicio general para conservar.")
    if codigo == "servicio_duplicado":
        return ServicioGeneralDuplicado(d["campo"], d["valor"])
    if codigo == "servicio_no_encontrado":
        return ServicioGeneralNoEncontrado(d["clave"])
    return None


def _rpc(cliente, nombre, parametros=None):
    try:
        return cliente.rpc(nombre, parametros or {}).execute().data
    except APIError as exc:
        error = _a_error_de_dominio(exc)
        if error is None:
            raise
        raise error from None


def _fecha_a_texto(fecha):
    """ISO 8601 con segundos y offset -03:00 (mismo formato que SQLite)."""
    if fecha.tzinfo is None:
        raise ValueError("La fecha del movimiento debe tener zona horaria.")
    return fecha.astimezone(ZONA_AR).isoformat(timespec="seconds")


def _leer_todo(cliente, tabla, columnas, filtrar=None):
    """Todas las filas de una consulta, pagina por pagina (PostgREST corta en 1000)."""
    filas, inicio = [], 0
    while True:
        consulta = cliente.table(tabla).select(columnas)
        if filtrar is not None:
            consulta = filtrar(consulta)
        pagina = consulta.order("id").range(inicio, inicio + _PAGINA - 1).execute().data
        filas.extend(pagina)
        if len(pagina) < _PAGINA:
            return filas
        inicio += _PAGINA


def _orden_nocase(nombre, clave):
    """Orden de `ORDER BY nombre, clave` en SQLite: la columna es COLLATE NOCASE (solo pliega A-Z)."""
    return (nombre.translate(_MINUSCULAS_ASCII), clave)


# --- Conversion de filas / JSON a entidades ---
def _a_producto(fila):
    return Producto(
        id=fila["id"],
        codigo=fila["codigo"],
        nombre=fila["nombre"],
        stock=fila["stock"],
        activo=fila["activo"],
        categoria=fila["categoria"],
    )


_COLUMNAS_PRODUCTO = "id,codigo,nombre,stock,activo,categorias(clave)"


def _a_producto_de_tabla(fila):
    categoria = fila["categorias"]
    return Producto(
        id=fila["id"],
        codigo=fila["codigo"],
        nombre=fila["nombre"],
        stock=fila["stock"],
        activo=fila["activo"],
        categoria=categoria["clave"] if categoria else None,
    )


def _fecha_o_none(texto):
    return date.fromisoformat(texto) if texto is not None else None


def _a_orden(j):
    datos = j["datos"]
    servicio = j["servicio"]
    chequeo = sorted(j["chequeo_final"], key=lambda c: _POSICION_CHEQUEO[c["clave"]])
    return Orden(
        id=j["id"],
        numero=j["numero"],
        fecha=date.fromisoformat(j["fecha"]),
        usuario=j["usuario"],
        items=tuple(
            ItemOrden(i["codigo"], i["nombre"], i["cantidad"], i["precio"]) for i in j["items"]
        ),
        procesos=tuple(
            ProcesoOrden(p["nombre"], p["personalizado"], p["precio"]) for p in j["procesos"]
        ),
        servicio=(
            ServicioOrden(servicio["nombre"], tuple(servicio["chequeos"]), servicio["precio"])
            if servicio is not None
            else None
        ),
        datos=DatosOrden(
            cliente=datos["cliente"],
            celular=datos["celular"],
            casco=datos["casco"],
            motor=datos["motor"],
            trailer=datos["trailer"],
            fecha_ingreso=_fecha_o_none(datos["fecha_ingreso"]),
            fecha_egreso=_fecha_o_none(datos["fecha_egreso"]),
        ),
        chequeo_final=tuple(
            ChequeoFinal(c["clave"], NOMBRES_CHEQUEO_FINAL[c["clave"]], c["precio"]) for c in chequeo
        ),
    )


# --- Usuarios ---
def _a_usuario(fila):
    return Usuario(
        id=fila["id"], username=fila["username"], password_hash=fila["password_hash"], salt=fila["salt"]
    )


class SupabaseUsuarioRepository(UsuarioRepository):
    _COLUMNAS = "id,username,password_hash,salt"

    def __init__(self, cliente):
        self._cliente = cliente

    def _uno(self, columna, valor):
        filas = (
            self._cliente.table("usuarios").select(self._COLUMNAS).eq(columna, valor).limit(1)
            .execute().data
        )
        return _a_usuario(filas[0]) if filas else None

    def obtener_por_username(self, username):
        return self._uno("username", username)

    def obtener_por_id(self, usuario_id):
        return self._uno("id", usuario_id)

    def crear(self, username, password_hash, salt):
        fila = (
            self._cliente.table("usuarios")
            .insert({"username": username, "password_hash": password_hash, "salt": salt})
            .execute().data[0]
        )
        return _a_usuario(fila)


# --- Catalogos de clave + nombre (categorias y procesos) ---
def _contar(cliente, tabla, columna, valor):
    return (
        cliente.table(tabla).select("id", count="exact").eq(columna, valor).limit(1).execute().count
    )


class SupabaseCategoriaRepository(CategoriaRepository):
    def __init__(self, cliente):
        self._cliente = cliente

    def _fila(self, clave):
        filas = (
            self._cliente.table("categorias").select("id,clave,nombre").eq("clave", clave).limit(1)
            .execute().data
        )
        return filas[0] if filas else None

    def listar(self):
        filas = _leer_todo(self._cliente, "categorias", "clave,nombre")
        filas.sort(key=lambda f: _orden_nocase(f["nombre"], f["clave"]))
        return [Categoria(f["clave"], f["nombre"]) for f in filas]

    def obtener(self, clave):
        fila = self._fila(clave)
        return Categoria(fila["clave"], fila["nombre"]) if fila else None

    def crear(self, clave, nombre):
        try:
            self._cliente.table("categorias").insert({"clave": clave, "nombre": nombre}).execute()
        except APIError as exc:
            if exc.code != UNIQUE_VIOLATION:
                raise
            if self._fila(clave) is not None:
                raise CategoriaDuplicada("clave", clave) from None
            raise CategoriaDuplicada("nombre", nombre) from None
        return Categoria(clave, nombre)

    def renombrar(self, clave, nombre):
        if self._fila(clave) is None:
            raise CategoriaNoEncontrada(clave)
        try:
            self._cliente.table("categorias").update({"nombre": nombre}).eq("clave", clave).execute()
        except APIError as exc:
            if exc.code != UNIQUE_VIOLATION:
                raise
            raise CategoriaDuplicada("nombre", nombre) from None
        return Categoria(clave, nombre)

    def borrar(self, clave):
        fila = self._fila(clave)
        if fila is None:
            raise CategoriaNoEncontrada(clave)
        usados = _contar(self._cliente, "productos", "categoria_id", fila["id"])
        if usados:
            raise CategoriaEnUso(clave, usados)
        try:
            self._cliente.table("categorias").delete().eq("id", fila["id"]).execute()
        except APIError as exc:
            if exc.code != FOREIGN_KEY_VIOLATION:  # carrera: se le asigno un producto en el medio
                raise
            raise CategoriaEnUso(
                clave, _contar(self._cliente, "productos", "categoria_id", fila["id"])
            ) from None
        return Categoria(fila["clave"], fila["nombre"])


class SupabaseProcesoRepository(ProcesoRepository):
    def __init__(self, cliente):
        self._cliente = cliente

    def _fila(self, clave):
        filas = (
            self._cliente.table("procesos").select("id,clave,nombre").eq("clave", clave).limit(1)
            .execute().data
        )
        return filas[0] if filas else None

    def listar(self):
        filas = _leer_todo(self._cliente, "procesos", "clave,nombre")
        filas.sort(key=lambda f: _orden_nocase(f["nombre"], f["clave"]))
        return [Proceso(f["clave"], f["nombre"]) for f in filas]

    def obtener(self, clave):
        fila = self._fila(clave)
        return Proceso(fila["clave"], fila["nombre"]) if fila else None

    def crear(self, clave, nombre):
        try:
            self._cliente.table("procesos").insert({"clave": clave, "nombre": nombre}).execute()
        except APIError as exc:
            if exc.code != UNIQUE_VIOLATION:
                raise
            if self._fila(clave) is not None:
                raise ProcesoDuplicado("clave", clave) from None
            raise ProcesoDuplicado("nombre", nombre) from None
        return Proceso(clave, nombre)

    def renombrar(self, clave, nombre):
        if self._fila(clave) is None:
            raise ProcesoNoEncontrado(clave)
        try:
            self._cliente.table("procesos").update({"nombre": nombre}).eq("clave", clave).execute()
        except APIError as exc:
            if exc.code != UNIQUE_VIOLATION:
                raise
            raise ProcesoDuplicado("nombre", nombre) from None
        return Proceso(clave, nombre)

    def borrar(self, clave):
        fila = self._fila(clave)
        if fila is None:
            raise ProcesoNoEncontrado(clave)
        self._cliente.table("procesos").delete().eq("id", fila["id"]).execute()
        return Proceso(fila["clave"], fila["nombre"])


# --- Servicios generales ---
_COLUMNAS_SERVICIO = "clave,nombre,servicio_chequeos(posicion,nombre)"


def _a_servicio(fila):
    chequeos = sorted(fila["servicio_chequeos"], key=lambda c: c["posicion"])
    return ServicioGeneral(fila["clave"], fila["nombre"], tuple(c["nombre"] for c in chequeos))


class SupabaseServicioGeneralRepository(ServicioGeneralRepository):
    def __init__(self, cliente):
        self._cliente = cliente

    def listar(self):
        filas = _leer_todo(self._cliente, "servicios_generales", _COLUMNAS_SERVICIO)
        filas.sort(key=lambda f: _orden_nocase(f["nombre"], f["clave"]))
        return [_a_servicio(f) for f in filas]

    def obtener(self, clave):
        filas = (
            self._cliente.table("servicios_generales").select(_COLUMNAS_SERVICIO).eq("clave", clave)
            .limit(1).execute().data
        )
        return _a_servicio(filas[0]) if filas else None

    def crear(self, clave, nombre, chequeos):
        j = _rpc(
            self._cliente,
            "guardar_servicio_general",
            {"p_clave": clave, "p_nombre": nombre, "p_chequeos": list(chequeos), "p_crear": True},
        )
        return ServicioGeneral(j["clave"], j["nombre"], tuple(j["chequeos"]))

    def modificar(self, clave, nombre=None, chequeos=None):
        j = _rpc(
            self._cliente,
            "guardar_servicio_general",
            {
                "p_clave": clave,
                "p_nombre": nombre,
                "p_chequeos": list(chequeos) if chequeos is not None else None,
                "p_crear": False,
            },
        )
        return ServicioGeneral(j["clave"], j["nombre"], tuple(j["chequeos"]))

    def borrar(self, clave):
        servicio = self.obtener(clave)
        if servicio is None:
            raise ServicioGeneralNoEncontrado(clave)
        self._cliente.table("servicios_generales").delete().eq("clave", clave).execute()
        return servicio


# --- Productos ---
class SupabaseProductoRepository(ProductoRepository):
    def __init__(self, cliente):
        self._cliente = cliente

    def listar_activos(self):
        filas = _leer_todo(
            self._cliente, "productos", _COLUMNAS_PRODUCTO, lambda q: q.eq("activo", True)
        )
        return [_a_producto_de_tabla(f) for f in filas]

    def listar_inactivos(self):
        filas = _leer_todo(
            self._cliente, "productos", _COLUMNAS_PRODUCTO, lambda q: q.eq("activo", False)
        )
        filas.sort(key=lambda f: f["codigo"])  # orden binario por codigo, como SQLite
        return [_a_producto_de_tabla(f) for f in filas]

    def dar_de_baja(self, codigo):
        actualizadas = (
            self._cliente.table("productos").update({"activo": False}).eq("codigo", codigo)
            .eq("activo", True).execute().data
        )
        if not actualizadas:  # inexistente o ya inactivo
            raise ProductoNoEncontrado(codigo)
        fila = (
            self._cliente.table("productos").select(_COLUMNAS_PRODUCTO).eq("codigo", codigo)
            .limit(1).execute().data[0]
        )
        return _a_producto_de_tabla(fila)


# --- Stock ---
class SupabaseStockRepository(StockRepository):
    def __init__(self, cliente):
        self._cliente = cliente

    def registrar_ingreso(self, codigo, cantidad, nombre, usuario_id, fecha):
        j = _rpc(
            self._cliente,
            "ingresar_stock",
            {
                "p_codigo": codigo,
                "p_cantidad": cantidad,
                "p_nombre": nombre,
                "p_usuario_id": usuario_id,
                "p_fecha": _fecha_a_texto(fecha),
            },
        )
        return ResultadoIngreso(_a_producto(j["producto"]), j["creado"], j["reactivado"])

    def registrar_egreso(self, codigo, cantidad, usuario_id, fecha):
        j = _rpc(
            self._cliente,
            "egresar_stock",
            {
                "p_codigo": codigo,
                "p_cantidad": cantidad,
                "p_usuario_id": usuario_id,
                "p_fecha": _fecha_a_texto(fecha),
            },
        )
        return _a_producto(j)

    def dar_de_alta(self, codigo, nombre, stock, usuario_id, fecha, categoria=None):
        j = _rpc(
            self._cliente,
            "alta_producto",
            {
                "p_codigo": codigo,
                "p_nombre": nombre,
                "p_stock": stock,
                "p_usuario_id": usuario_id,
                "p_fecha": _fecha_a_texto(fecha),
                "p_categoria": categoria,
            },
        )
        return ResultadoIngreso(_a_producto(j["producto"]), j["creado"], j["reactivado"])

    def modificar(self, lineas, usuario_id, fecha):
        j = _rpc(
            self._cliente,
            "modificar_stock",
            {
                "p_lineas": [
                    {
                        "codigo": l.codigo,
                        "modo": l.modo,
                        "valor": l.valor,
                        "nombre": l.nombre,
                        "cambia_categoria": l.cambia_categoria,
                        "categoria": l.categoria,
                    }
                    for l in lineas
                ],
                "p_usuario_id": usuario_id,
                "p_fecha": _fecha_a_texto(fecha),
            },
        )
        return [
            ResultadoModificacion(
                codigo=r["codigo"],
                nombre=r["nombre"],
                stock=r["stock"],
                modo=r["modo"],
                stock_anterior=r["stock_anterior"],
                nombre_anterior=r["nombre_anterior"],
                reactivado=r["reactivado"],
                categoria=r["categoria"],
                categoria_anterior=r["categoria_anterior"],
            )
            for r in j
        ]


# --- Movimientos ---
def _inicio_de_dia(dia):
    return f"{dia.isoformat()}T00:00:00-03:00"


class SupabaseMovimientoRepository(MovimientoRepository):
    def __init__(self, cliente):
        self._cliente = cliente

    def listar(self, codigo, desde, hasta):
        """Mas nuevo primero. `desde`/`hasta` son dias completos en hora argentina (inclusivos)."""
        j = _rpc(
            self._cliente,
            "listar_movimientos",
            {
                "p_codigo": codigo,
                "p_desde": _inicio_de_dia(desde) if desde is not None else None,
                "p_hasta": _inicio_de_dia(hasta + timedelta(days=1)) if hasta is not None else None,
            },
        )
        return [
            Movimiento(
                fecha=datetime.fromisoformat(m["fecha"]).astimezone(ZONA_AR),
                codigo=m["codigo"],
                nombre=m["nombre"],
                tipo=m["tipo"],
                cantidad=m["cantidad"],
                usuario=m["username"],
                stock_anterior=m["stock_anterior"],
                stock_nuevo=m["stock_nuevo"],
            )
            for m in j
        ]


# --- Ordenes ---
def _items_a_json(items):
    # `items`: (codigo, cantidad, precio); (codigo, cantidad) se toma como sin precio.
    return [
        {"codigo": i[0], "cantidad": i[1], "precio": i[2] if len(i) > 2 else None} for i in items
    ]


def _procesos_a_json(procesos):
    return [
        {"nombre": p.nombre, "personalizado": p.personalizado, "precio": p.precio} for p in procesos
    ]


def _servicio_a_json(servicio):
    if servicio is None:
        return None
    return {"nombre": servicio.nombre, "chequeos": list(servicio.chequeos), "precio": servicio.precio}


def _fecha_a_iso(fecha):
    return fecha.isoformat() if fecha is not None else None


def _datos_a_json(datos):
    return {
        "cliente": datos.cliente,
        "celular": datos.celular,
        "casco": datos.casco,
        "motor": datos.motor,
        "trailer": datos.trailer,
        "fecha_ingreso": _fecha_a_iso(datos.fecha_ingreso),
        "fecha_egreso": _fecha_a_iso(datos.fecha_egreso),
    }


def _chequeo_a_json(chequeo_final):
    return [{"clave": c.clave, "precio": c.precio} for c in chequeo_final]


class SupabaseOrdenRepository(OrdenRepository):
    def __init__(self, cliente):
        self._cliente = cliente

    def crear(
        self, numero, fecha, items, usuario_id, creada_en, procesos=(), servicio=None,
        datos=DatosOrden(), chequeo_final=(),
    ):
        j = _rpc(
            self._cliente,
            "crear_orden",
            {
                "p_numero": numero,
                "p_fecha": fecha.isoformat(),
                "p_items": _items_a_json(items),
                "p_usuario_id": usuario_id,
                "p_creada_en": _fecha_a_texto(creada_en),
                "p_procesos": _procesos_a_json(procesos),
                "p_servicio": _servicio_a_json(servicio),
                "p_datos": _datos_a_json(datos),
                "p_chequeo_final": _chequeo_a_json(chequeo_final),
            },
        )
        return _a_orden(j)

    def listar(self, numero, desde, hasta):
        j = _rpc(
            self._cliente,
            "listar_ordenes",
            {
                "p_numero": numero,
                "p_desde": _fecha_a_iso(desde),
                "p_hasta": _fecha_a_iso(hasta),
            },
        )
        return [_a_orden(o) for o in j]

    def productos_en_ordenes(self, desde, hasta, codigo):
        j = _rpc(
            self._cliente,
            "productos_en_ordenes",
            {"p_desde": desde.isoformat(), "p_hasta": hasta.isoformat(), "p_codigo": codigo},
        )
        return [
            ProductoEnOrdenes(
                p["codigo"], p["nombre"], p["activo"], p["cantidad"], p["ordenes"], p["categoria"]
            )
            for p in j
        ]

    def productos_usados(self):
        return [
            ProductoUsado(p["codigo"], p["nombre"], p["activo"])
            for p in _rpc(self._cliente, "productos_usados")
        ]

    def existe_numero(self, numero):
        filas = (
            self._cliente.table("ordenes").select("id").eq("numero", numero).limit(1).execute().data
        )
        return bool(filas)

    def editar(
        self, numero, fecha, items, procesos, servicio, datos, chequeo_final, conservar_servicio
    ):
        j = _rpc(
            self._cliente,
            "editar_orden",
            {
                "p_numero": numero,
                "p_fecha": fecha.isoformat(),
                "p_items": _items_a_json(items),
                "p_procesos": _procesos_a_json(procesos),
                "p_servicio": _servicio_a_json(servicio),
                "p_datos": _datos_a_json(datos),
                "p_chequeo_final": _chequeo_a_json(chequeo_final),
                "p_conservar_servicio": conservar_servicio,
            },
        )
        return ResultadoEdicionOrden(
            orden=_a_orden(j["orden"]),
            ajustes=tuple(
                AjusteStock(
                    a["codigo"], a["nombre"], a["cantidad_anterior"], a["cantidad_nueva"],
                    a["stock"], a["reactivado"],
                )
                for a in j["ajustes"]
            ),
        )

    def borrar(self, numero, reintegrar):
        j = _rpc(
            self._cliente, "borrar_orden", {"p_numero": numero, "p_reintegrar": reintegrar}
        )
        return ResultadoBorradoOrden(
            orden=_a_orden(j["orden"]),
            reintegrado=j["reintegrado"],
            reintegros=tuple(
                Reintegro(r["codigo"], r["nombre"], r["cantidad"], r["stock"], r["reactivado"])
                for r in j["reintegros"]
            ),
        )


def repositorios_supabase(cliente):
    return Repositorios(
        usuarios=SupabaseUsuarioRepository(cliente),
        productos=SupabaseProductoRepository(cliente),
        categorias=SupabaseCategoriaRepository(cliente),
        procesos=SupabaseProcesoRepository(cliente),
        servicios=SupabaseServicioGeneralRepository(cliente),
        stock=SupabaseStockRepository(cliente),
        movimientos=SupabaseMovimientoRepository(cliente),
        ordenes=SupabaseOrdenRepository(cliente),
    )
