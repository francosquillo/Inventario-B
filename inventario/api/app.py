"""App factory y composition root. Unico modulo (junto al resto de api/) que conoce FastAPI."""
import logging
import sqlite3
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.sessions import SessionMiddleware
from starlette.staticfiles import StaticFiles

from inventario import config
from inventario.api.errores_validacion import mensaje_validacion
from inventario.api.routers.paginas import STATIC_DIR
from inventario.api.routers import (
    auth,
    categorias,
    inventario,
    movimientos,
    ordenes,
    paginas,
    procesos,
    productos,
    reportes,
    servicios_generales,
    stock,
)
from inventario.domain.errors import (
    CategoriaDuplicada,
    CategoriaEnUso,
    CategoriaNoEncontrada,
    CredencialesInvalidas,
    DatosInvalidos,
    MENSAJE_CREDENCIALES_INVALIDAS,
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
from inventario.repositories.fabrica import repositorios_supabase
from inventario.repositories.sqlite_repo import (
    SqliteUsuarioRepository,
    conectar,
    inicializar_esquema,
)
from inventario.services.inicializacion_service import sembrar_admin

log = logging.getLogger("inventario")

SESSION_COOKIE = "inventario_session"
SESSION_MAX_AGE = 12 * 60 * 60  # vigencia de la sesion: 12 h (C-06, D2)
_SIN_VALOR = object()


def inicializar_base(ruta_db, password_admin, repo_cls=SqliteUsuarioRepository):
    """Crea esquema y admin (idempotente). Devuelve la contrasena solo si fue generada."""
    conn = conectar(ruta_db)
    try:
        inicializar_esquema(conn)
        try:
            return sembrar_admin(repo_cls(conn), password_admin)
        except sqlite3.IntegrityError as exc:
            # Otro proceso creo el admin entre la consulta y el insert (D6).
            log.warning("Seed del admin omitido por IntegrityError: %s", exc)
            return None
    finally:
        conn.close()


def _configuracion_supabase(supabase_url, supabase_key):
    """(url, clave) con los de entorno como respaldo; falla nombrando lo que falte, sin valores."""
    url = supabase_url if supabase_url is not None else config.supabase_url()
    key = supabase_key if supabase_key is not None else config.supabase_key()
    faltantes = [
        nombre
        for nombre, valor in ((config.ENV_SUPABASE_URL, url), (config.ENV_SUPABASE_KEY, key))
        if not valor or not valor.strip()
    ]
    if faltantes:
        raise RuntimeError(
            "Con INVENTARIO_BACKEND=supabase faltan variables de entorno: " + ", ".join(faltantes) + "."
        )
    return url, key


def crear_app(
    *, ruta_db=None, secret_key=None, password_admin=_SIN_VALOR, https_only=None,
    backend=None, supabase_url=None, supabase_key=None, funcion_version=None,
):
    """`funcion_version` es un parametro interno (tests): nombre de la funcion que verifica el esquema."""
    ruta_db = ruta_db or config.ruta_db()
    if secret_key is None:
        secret_key = config.secret_key()
    if not secret_key or not secret_key.strip():
        raise RuntimeError(
            f"Falta la variable de entorno {config.ENV_SECRET_KEY}. Generala con: "
            'python -c "import secrets; print(secrets.token_urlsafe(32))"'
        )
    backend = config.normalizar_backend(backend) if backend is not None else config.backend()
    if backend == "supabase":
        supabase_url, supabase_key = _configuracion_supabase(supabase_url, supabase_key)
    if https_only is None:
        https_only = config.session_https_only()
    if password_admin is _SIN_VALOR:
        password_admin = config.password_admin()

    @asynccontextmanager
    async def lifespan(app):
        app.state.backend = backend
        if backend == "supabase":
            # Sin tablas ni usuarios nuevos: solo se verifica que la base responde y tiene el esquema.
            # Import diferido: con backend sqlite el paquete `supabase` no hace falta.
            from inventario.repositories.supabase_repo import (
                FUNCION_VERSION,
                cerrar_cliente,
                crear_cliente,
                verificar_esquema,
            )

            cliente = crear_cliente(supabase_url, supabase_key)
            try:
                verificar_esquema(cliente, funcion_version or FUNCION_VERSION)
                app.state.cliente_supabase = cliente
                app.state.repositorios = repositorios_supabase(cliente)
                yield
            finally:
                cerrar_cliente(cliente)  # cierra la sesion HTTP (sin sockets TLS colgados)
            return
        generada = inicializar_base(ruta_db, password_admin)
        if generada is not None:
            log.warning(
                "Se creo el usuario 'admin' con la contrasena generada: %s "
                "(anotala, no se volvera a mostrar)",
                generada,
            )
        app.state.ruta_db = ruta_db
        yield

    app = FastAPI(title="Inventario-B API", lifespan=lifespan)
    app.add_middleware(
        SessionMiddleware,
        secret_key=secret_key,
        session_cookie=SESSION_COOKIE,
        max_age=SESSION_MAX_AGE,
        same_site="lax",
        https_only=https_only,
    )
    app.include_router(auth.router)
    app.include_router(inventario.router)
    app.include_router(categorias.router)
    app.include_router(procesos.router)
    app.include_router(servicios_generales.router)
    app.include_router(stock.router)
    app.include_router(movimientos.router)
    app.include_router(ordenes.router)
    app.include_router(productos.router)
    app.include_router(reportes.router)
    app.include_router(paginas.router)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.exception_handler(CredencialesInvalidas)
    async def credenciales_invalidas(request: Request, exc: CredencialesInvalidas):
        return JSONResponse(status_code=401, content={"detail": MENSAJE_CREDENCIALES_INVALIDAS})

    def _responder(status):
        async def handler(request: Request, exc):
            return JSONResponse(status_code=status, content={"detail": str(exc)})

        return handler

    for tipo, status in (
        (DatosInvalidos, 422),
        (NombreRequerido, 422),
        (ProductoNoEncontrado, 404),
        (StockInsuficiente, 409),
        (OrdenDuplicada, 409),
        (OrdenNoEncontrada, 404),
        (ProductosNoEncontrados, 404),
        (ProductoDuplicado, 409),
        (CategoriaDuplicada, 409),
        (CategoriaNoEncontrada, 404),
        (CategoriaEnUso, 409),
        (ProcesoDuplicado, 409),
        (ProcesoNoEncontrado, 404),
        (ServicioGeneralDuplicado, 409),
        (ServicioGeneralNoEncontrado, 404),
    ):
        app.add_exception_handler(tipo, _responder(status))

    @app.exception_handler(ProductosInexistentes)
    async def productos_inexistentes(request: Request, exc: ProductosInexistentes):
        return JSONResponse(
            status_code=404, content={"detail": str(exc), "codigos": list(exc.codigos)}
        )

    @app.exception_handler(StockInsuficienteOrden)
    async def stock_insuficiente_orden(request: Request, exc: StockInsuficienteOrden):
        faltantes = [
            {"codigo": f.codigo, "disponible": f.disponible, "solicitado": f.solicitado}
            for f in exc.faltantes
        ]
        return JSONResponse(
            status_code=409, content={"detail": str(exc), "faltantes": faltantes}
        )

    @app.exception_handler(RequestValidationError)
    async def validacion_en_espanol(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422, content={"detail": mensaje_validacion(exc.errors())}
        )

    return app
