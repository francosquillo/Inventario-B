"""Corre el contrato compartido de repositorios contra el proyecto Supabase DE PRUEBA (C-07a, D7)
y verifica lo propio de Supabase: restricciones de la base, ids que no se reutilizan, concurrencia
y acceso denegado a las claves publicas. Se omite sin credenciales (en verify un skip es bloqueante).
"""
import threading
import unittest
from datetime import date, datetime

from postgrest.exceptions import APIError

from inventario.domain.errors import StockInsuficiente
from inventario.domain.tiempo import ZONA_AR
from inventario.repositories.fabrica import repositorios_supabase
from tests import contrato_repositorios as contrato
from tests import supabase_prueba as sp

AHORA = datetime(2026, 11, 30, 10, 0, 0, tzinfo=ZONA_AR)


class SupabaseFabrica:
    def crear_repositorios(self):
        self.cliente = sp.cliente_reiniciado()
        return repositorios_supabase(self.cliente)


@sp.requiere_supabase
class UsuarioSupabase(SupabaseFabrica, contrato.UsuarioContrato, unittest.TestCase):
    pass


@sp.requiere_supabase
class CategoriaSupabase(SupabaseFabrica, contrato.CategoriaContrato, unittest.TestCase):
    pass


@sp.requiere_supabase
class ProcesoSupabase(SupabaseFabrica, contrato.ProcesoContrato, unittest.TestCase):
    pass


@sp.requiere_supabase
class ServicioGeneralSupabase(SupabaseFabrica, contrato.ServicioGeneralContrato, unittest.TestCase):
    pass


@sp.requiere_supabase
class ProductoSupabase(SupabaseFabrica, contrato.ProductoContrato, unittest.TestCase):
    pass


@sp.requiere_supabase
class StockSupabase(SupabaseFabrica, contrato.StockContrato, unittest.TestCase):
    pass


@sp.requiere_supabase
class MovimientoSupabase(SupabaseFabrica, contrato.MovimientoContrato, unittest.TestCase):
    pass


@sp.requiere_supabase
class OrdenSupabase(SupabaseFabrica, contrato.OrdenContrato, unittest.TestCase):
    pass


@sp.requiere_supabase
class PreciosYChequeoFinalSupabase(
    SupabaseFabrica, contrato.PreciosYChequeoFinalContrato, unittest.TestCase
):
    pass


class CoberturaDelContratoTest(unittest.TestCase):
    def test_todos_los_mixins_del_contrato_estan_corridos_contra_supabase(self):
        corridos = {
            base for cls in globals().values() if isinstance(cls, type) and issubclass(cls, unittest.TestCase)
            for base in cls.__mro__
        }
        faltan = [m.__name__ for m in contrato.TODOS if m not in corridos]
        self.assertEqual(faltan, [])


def _rpc_crear_orden(cliente, **cambios):
    """Llama a `crear_orden` directo (sin el repositorio) para probar lo que rechaza la base."""
    params = {
        "p_numero": "OT-1", "p_fecha": "2026-11-30",
        "p_items": [{"codigo": "P-1", "cantidad": 1, "precio": None}],
        "p_usuario_id": 1, "p_creada_en": AHORA.isoformat(),
        "p_procesos": [], "p_servicio": None, "p_datos": {}, "p_chequeo_final": [],
    }
    params.update(cambios)
    return cliente.rpc("crear_orden", params).execute()


@sp.requiere_supabase
class EsquemaSupabaseTest(unittest.TestCase):
    def setUp(self):
        self.cliente = sp.cliente_reiniciado()
        self.repos = repositorios_supabase(self.cliente)
        self.usuario = self.repos.usuarios.crear("operario", "h", "s")
        self.repos.stock.dar_de_alta("P-1", "Pieza", 5, self.usuario.id, AHORA)

    def assertCodigo(self, codigo, funcion):
        with self.assertRaises(APIError) as ctx:
            funcion()
        self.assertEqual(ctx.exception.code, codigo)

    def test_version_del_esquema(self):
        self.assertEqual(self.cliente.rpc("esquema_version").execute().data, 1)

    def test_catalogos_sembrados(self):
        self.assertEqual([c.clave for c in self.repos.categorias.listar()], ["aceite", "filtro", "motor"])
        self.assertEqual(
            sorted(p.clave for p in self.repos.procesos.listar()),
            ["cambio-filtro", "cambio-motor", "limpieza"],
        )
        self.assertEqual(self.repos.servicios.obtener("servicio-20-hs").nombre, "Servicio 20 hs")

    def test_la_base_rechaza_stock_negativo_y_codigos_duplicados(self):
        self.assertCodigo("23514", lambda: self.cliente.table("productos").insert(
            {"codigo": "X-1", "nombre": "X", "stock": -1}).execute())
        self.assertCodigo("23505", lambda: self.cliente.table("productos").insert(
            {"codigo": "P-1", "nombre": "Otro", "stock": 1}).execute())

    def test_la_base_rechaza_categoria_repetida_con_otra_capitalizacion_y_clave_invalida(self):
        self.assertCodigo("23505", lambda: self.cliente.table("categorias").insert(
            {"clave": "otra", "nombre": "MOTOR"}).execute())
        self.assertCodigo("23514", lambda: self.cliente.table("categorias").insert(
            {"clave": "Motor", "nombre": "Distinto"}).execute())
        self.assertCodigo("23514", lambda: self.cliente.table("categorias").insert(
            {"clave": "a--b", "nombre": "Doble guion"}).execute())

    def test_la_base_rechaza_precio_fuera_de_rango_y_chequeo_final_desconocido(self):
        self.assertCodigo("23514", lambda: _rpc_crear_orden(
            self.cliente, p_items=[{"codigo": "P-1", "cantidad": 1, "precio": 100000000000}],
            p_usuario_id=self.usuario.id))
        self.assertCodigo("23514", lambda: _rpc_crear_orden(
            self.cliente, p_chequeo_final=[{"clave": "lavado", "precio": None}],
            p_usuario_id=self.usuario.id))
        self.assertCodigo("23514", lambda: _rpc_crear_orden(
            self.cliente, p_chequeo_final=[{"clave": "Motor", "precio": None}],
            p_usuario_id=self.usuario.id))
        # Un rechazo no deja nada: ni orden ni stock descontado.
        self.assertEqual(self.repos.ordenes.listar(None, None, None), [])
        self.assertEqual(self.repos.productos.listar_activos()[0].stock, 5)

    def test_fecha_de_egreso_anterior_al_ingreso_se_rechaza(self):
        self.assertCodigo("23514", lambda: _rpc_crear_orden(
            self.cliente, p_usuario_id=self.usuario.id,
            p_datos={"fecha_ingreso": "2026-11-20", "fecha_egreso": "2026-11-10"}))

    def test_los_enteros_llegan_estrictos_en_jsonb(self):
        # "10" (texto) y 2.5 (decimal) se rechazan igual que el SQLite estricto, sin cambios parciales.
        self.assertCodigo("22023", lambda: self.cliente.rpc("modificar_stock", {
            "p_lineas": [{"codigo": "P-1", "modo": "fijar", "valor": "10"}],
            "p_usuario_id": self.usuario.id, "p_fecha": AHORA.isoformat()}).execute())
        self.assertCodigo("22023", lambda: _rpc_crear_orden(
            self.cliente, p_usuario_id=self.usuario.id,
            p_items=[{"codigo": "P-1", "cantidad": "2", "precio": None}]))
        self.assertCodigo("22023", lambda: _rpc_crear_orden(
            self.cliente, p_usuario_id=self.usuario.id,
            p_items=[{"codigo": "P-1", "cantidad": 1, "precio": 2.5}]))
        self.assertEqual(self.repos.productos.listar_activos()[0].stock, 5)
        self.assertEqual(self.repos.ordenes.listar(None, None, None), [])

    def test_los_identificadores_no_se_reutilizan(self):
        crear = lambda numero: self.repos.ordenes.crear(  # noqa: E731
            numero, date(2026, 11, 30), [("P-1", 1, None)], self.usuario.id, AHORA)
        a = crear("OT-1")
        b = crear("OT-2")
        self.repos.ordenes.borrar("OT-2", True)
        c = crear("OT-3")
        self.assertLess(a.id, b.id)
        self.assertGreater(c.id, b.id)

    def test_dos_egresos_concurrentes_solo_confirma_uno(self):
        self.repos.stock.registrar_egreso("P-1", 2, self.usuario.id, AHORA)  # stock 5 -> 3
        barrera = threading.Barrier(2)
        resultados = []

        def egresar():
            barrera.wait()
            try:
                self.repos.stock.registrar_egreso("P-1", 2, self.usuario.id, AHORA)
                resultados.append("ok")
            except StockInsuficiente as exc:
                resultados.append(f"insuficiente(disponible={exc.disponible})")

        hilos = [threading.Thread(target=egresar) for _ in range(2)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        self.assertEqual(sorted(resultados), ["insuficiente(disponible=1)", "ok"])
        self.assertEqual(self.repos.productos.listar_activos()[0].stock, 1)

    def test_dos_ordenes_concurrentes_sobre_el_mismo_stock_solo_confirma_una(self):
        barrera = threading.Barrier(2)
        resultados = []

        def crear(numero):
            barrera.wait()
            try:
                self.repos.ordenes.crear(
                    numero, date(2026, 11, 30), [("P-1", 4, None)], self.usuario.id, AHORA)
                resultados.append("ok")
            except Exception as exc:  # noqa: BLE001 - se clasifica por tipo abajo
                resultados.append(type(exc).__name__)

        hilos = [threading.Thread(target=crear, args=(f"OT-{i}",)) for i in (1, 2)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        self.assertEqual(sorted(resultados), ["StockInsuficienteOrden", "ok"])
        self.assertEqual(self.repos.productos.listar_activos()[0].stock, 1)
        self.assertEqual(len(self.repos.ordenes.listar(None, None, None)), 1)


@sp.requiere_anon
class AccesoConClavePublicaTest(unittest.TestCase):
    """La clave publica (anon/publishable) no puede leer tablas ni ejecutar funciones (S2/S3)."""

    def setUp(self):
        self.cliente = sp.cliente_reiniciado()
        self.repos = repositorios_supabase(self.cliente)
        self.usuario = self.repos.usuarios.crear("operario", "hash-secreto", "salt-secreto")
        self.repos.stock.dar_de_alta("P-1", "Pieza", 5, self.usuario.id, AHORA)
        self.publico = sp.cliente_de_prueba(sp.anon_key_de_prueba())
        self.addCleanup(self.publico.postgrest.aclose)

    def test_no_lee_ninguna_tabla(self):
        for tabla in ("usuarios", "productos", "ordenes", "movimientos", "categorias"):
            with self.subTest(tabla=tabla):
                try:
                    filas = self.publico.table(tabla).select("*").execute().data
                except APIError:
                    continue  # permiso denegado: tampoco obtiene filas
                self.assertEqual(filas, [])

    def test_no_escribe_en_las_tablas(self):
        with self.assertRaises(APIError):
            self.publico.table("categorias").insert({"clave": "hack", "nombre": "Hack"}).execute()
        self.assertIsNone(self.repos.categorias.obtener("hack"))

    def test_no_ejecuta_funciones(self):
        for nombre, params in (
            ("esquema_version", {}),
            ("egresar_stock", {"p_codigo": "P-1", "p_cantidad": 1, "p_usuario_id": self.usuario.id,
                               "p_fecha": AHORA.isoformat()}),
            ("_test_reiniciar", {}),
        ):
            with self.subTest(funcion=nombre):
                with self.assertRaises(APIError):
                    self.publico.rpc(nombre, params).execute()
        self.assertEqual(self.repos.productos.listar_activos()[0].stock, 5)
        self.assertIsNotNone(self.repos.usuarios.obtener_por_username("operario"))

    def test_no_crea_ordenes(self):
        with self.assertRaises(APIError):
            _rpc_crear_orden(self.publico, p_usuario_id=self.usuario.id)
        self.assertEqual(self.repos.ordenes.listar(None, None, None), [])


if __name__ == "__main__":
    unittest.main()
