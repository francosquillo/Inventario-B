"""Dependencias de FastAPI: conexion por request, services y usuario actual (D8/D9)."""
import sqlite3

from fastapi import Depends, HTTPException, Request

from inventario.domain.entities import UsuarioAutenticado
from inventario.repositories.fabrica import repositorios_sqlite
from inventario.services.auth_service import AuthService
from inventario.services.categoria_service import CategoriaService
from inventario.services.inventario_service import InventarioService
from inventario.services.movimientos_service import MovimientosService
from inventario.services.orden_service import OrdenService
from inventario.services.proceso_service import ProcesoService
from inventario.services.reporte_service import ReporteService
from inventario.services.servicio_general_service import ServicioGeneralService
from inventario.services.producto_service import ProductoService
from inventario.services.stock_service import StockService

SESSION_USUARIO_ID = "usuario_id"
SESSION_USERNAME = "username"
MENSAJE_NO_AUTENTICADO = "No autenticado."


def _abrir_conexion(ruta):
    # FastAPI corre las dependencias y endpoints sincronicos en hilos del pool, y la conexion
    # de un request puede crearse en un hilo y usarse en otro. Se usa de a una por vez dentro
    # de un unico request, asi que desactivar el chequeo de hilo es seguro; mismos row_factory y PRAGMA que `conectar`.
    conn = sqlite3.connect(ruta, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_conexion(request: Request):
    conn = _abrir_conexion(request.app.state.ruta_db)
    try:
        yield conn
    finally:
        conn.close()


def get_repositorios(request: Request):
    """Bundle de repositorios del backend activo.

    SQLite: una conexion por request (como siempre). Supabase: el bundle del proceso (un cliente).
    """
    estado = request.app.state
    if getattr(estado, "backend", "sqlite") == "supabase":
        yield estado.repositorios
        return
    conn = _abrir_conexion(estado.ruta_db)
    try:
        yield repositorios_sqlite(conn)
    finally:
        conn.close()


def get_auth_service(repos=Depends(get_repositorios)):
    return AuthService(repos.usuarios)


def get_inventario_service(repos=Depends(get_repositorios)):
    return InventarioService(repos.productos)


def get_stock_service(repos=Depends(get_repositorios)):
    return StockService(repos.stock, repos.categorias)


def get_categoria_service(repos=Depends(get_repositorios)):
    return CategoriaService(repos.categorias)


def get_movimientos_service(repos=Depends(get_repositorios)):
    return MovimientosService(repos.movimientos)


def get_orden_service(repos=Depends(get_repositorios)):
    return OrdenService(repos.ordenes, repos.procesos, repos.servicios)


def get_proceso_service(repos=Depends(get_repositorios)):
    return ProcesoService(repos.procesos)


def get_servicio_general_service(repos=Depends(get_repositorios)):
    return ServicioGeneralService(repos.servicios)


def get_reporte_service(repos=Depends(get_repositorios)):
    return ReporteService(repos.ordenes)


def get_producto_service(repos=Depends(get_repositorios)):
    return ProductoService(repos.productos)


def usuario_de_sesion(request: Request, usuarios):
    """Usuario de la sesion, o None sin sesion o si ya no existe (limpia la sesion)."""
    usuario_id = request.session.get(SESSION_USUARIO_ID)
    username = request.session.get(SESSION_USERNAME)
    if usuario_id is None or username is None:
        return None
    # La cookie esta firmada pero puede sobrevivir al usuario (base reseteada o
    # usuario borrado): se confirma contra `usuarios` antes de operar.
    usuario = usuarios.obtener_por_id(usuario_id)
    if usuario is None:
        request.session.clear()
        return None
    return UsuarioAutenticado(id=usuario.id, username=usuario.username)


def get_current_user(request: Request, repos=Depends(get_repositorios)) -> UsuarioAutenticado:
    usuario = usuario_de_sesion(request, repos.usuarios)
    if usuario is None:
        raise HTTPException(status_code=401, detail=MENSAJE_NO_AUTENTICADO)
    return usuario
