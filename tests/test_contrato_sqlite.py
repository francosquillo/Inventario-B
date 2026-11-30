"""Corre el contrato compartido de repositorios contra SQLite `:memory:` (C-07a, D7)."""
import unittest

from inventario.repositories.fabrica import repositorios_sqlite
from tests import contrato_repositorios as contrato
from tests.helpers import conexion_inicializada


class SqliteFabrica:
    def crear_repositorios(self):
        conn = conexion_inicializada()
        self.addCleanup(conn.close)
        return repositorios_sqlite(conn)


class UsuarioSqlite(SqliteFabrica, contrato.UsuarioContrato, unittest.TestCase):
    pass


class CategoriaSqlite(SqliteFabrica, contrato.CategoriaContrato, unittest.TestCase):
    pass


class ProcesoSqlite(SqliteFabrica, contrato.ProcesoContrato, unittest.TestCase):
    pass


class ServicioGeneralSqlite(SqliteFabrica, contrato.ServicioGeneralContrato, unittest.TestCase):
    pass


class ProductoSqlite(SqliteFabrica, contrato.ProductoContrato, unittest.TestCase):
    pass


class StockSqlite(SqliteFabrica, contrato.StockContrato, unittest.TestCase):
    pass


class MovimientoSqlite(SqliteFabrica, contrato.MovimientoContrato, unittest.TestCase):
    pass


class OrdenSqlite(SqliteFabrica, contrato.OrdenContrato, unittest.TestCase):
    pass


class PreciosYChequeoFinalSqlite(
    SqliteFabrica, contrato.PreciosYChequeoFinalContrato, unittest.TestCase
):
    pass


class CoberturaDelContratoTest(unittest.TestCase):
    def test_todos_los_mixins_del_contrato_estan_corridos_contra_sqlite(self):
        corridos = {
            base for cls in globals().values() if isinstance(cls, type) and issubclass(cls, unittest.TestCase)
            for base in cls.__mro__
        }
        faltan = [m.__name__ for m in contrato.TODOS if m not in corridos]
        self.assertEqual(faltan, [])


if __name__ == "__main__":
    unittest.main()
