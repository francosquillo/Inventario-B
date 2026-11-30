"""Bundle de repositorios por backend (C-07a, D4). Sin FastAPI.

`supabase` se importa solo dentro de `supabase_repo.py` y este modulo solo se importa al armar el
bundle de Supabase: con backend `sqlite` el paquete no hace falta.
"""
from dataclasses import dataclass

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
from inventario.repositories.sqlite_repo import (
    SqliteCategoriaRepository,
    SqliteMovimientoRepository,
    SqliteOrdenRepository,
    SqliteProcesoRepository,
    SqliteProductoRepository,
    SqliteServicioGeneralRepository,
    SqliteStockRepository,
    SqliteUsuarioRepository,
)


@dataclass(frozen=True)
class Repositorios:
    usuarios: UsuarioRepository
    productos: ProductoRepository
    categorias: CategoriaRepository
    procesos: ProcesoRepository
    servicios: ServicioGeneralRepository
    stock: StockRepository
    movimientos: MovimientoRepository
    ordenes: OrdenRepository


def repositorios_sqlite(conn):
    return Repositorios(
        usuarios=SqliteUsuarioRepository(conn),
        productos=SqliteProductoRepository(conn),
        categorias=SqliteCategoriaRepository(conn),
        procesos=SqliteProcesoRepository(conn),
        servicios=SqliteServicioGeneralRepository(conn),
        stock=SqliteStockRepository(conn),
        movimientos=SqliteMovimientoRepository(conn),
        ordenes=SqliteOrdenRepository(conn),
    )


def repositorios_supabase(cliente):
    from inventario.repositories.supabase_repo import repositorios_supabase as armar

    return armar(cliente)
