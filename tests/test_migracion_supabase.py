"""Importacion de datos al proyecto Supabase DE PRUEBA (C-07b, grupo 3).

Requiere `supabase/importacion.sql` aplicado en el proyecto de prueba (despues de schema.sql y
test_reset.sql). Se omite sin `SUPABASE_TEST_*`; en verify un skip es bloqueante. Nunca usa
SUPABASE_URL/SUPABASE_KEY ni `dev-local.db`: el origen es un SQLite temporal creado por el test.
"""
import unittest
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from inventario.api.app import crear_app
from inventario.herramientas import origen_sqlite as o
from inventario.security import hashear_password
from tests import supabase_prueba as sp
from tests.test_migracion_origen import (
    HASH_SECRETO,
    SALT_SECRETO,
    crear_origen,
    leer_origen,
    poblar_completo,
)

MENOS_3 = timezone(timedelta(hours=-3))


def _importar(cliente, datos):
    from inventario.herramientas import migrar_a_supabase

    return migrar_a_supabase.importar(cliente, datos)


@sp.requiere_supabase
class ImportacionCompletaTest(unittest.TestCase):
    def setUp(self):
        self.cliente = sp.cliente_reiniciado()
        ruta, self.conn = crear_origen(self)
        poblar_completo(self.conn)
        self.datos = leer_origen(self, ruta)
        self.assertEqual(o.validar(self.datos), [])

    def fila(self, tabla, **filtros):
        consulta = self.cliente.table(tabla).select("*")
        for columna, valor in filtros.items():
            consulta = consulta.eq(columna, valor)
        filas = consulta.execute().data
        self.assertEqual(len(filas), 1, f"{tabla} {filtros}")
        return filas[0]

    def test_importa_el_origen_completo_y_las_cifras_coinciden(self):
        _importar(self.cliente, self.datos)
        esperado = o.resumir(self.datos)
        real = self.cliente.rpc("resumen_datos").execute().data
        self.assertEqual(real["filas"], esperado["filas"])
        self.assertEqual(real["stock_total"], esperado["stock_total"])
        self.assertEqual(real["items_cantidad"], esperado["items_cantidad"])
        self.assertEqual(real["movimientos_cantidad"], esperado["movimientos_cantidad"])
        self.assertEqual(real["max_id"], esperado["max_id"])

    def test_conserva_ids_hashes_salts_y_fechas(self):
        _importar(self.cliente, self.datos)
        usuario = self.fila("usuarios", id=7)
        self.assertEqual((usuario["password_hash"], usuario["salt"]), (HASH_SECRETO, SALT_SECRETO))
        self.assertEqual(datetime.fromisoformat(usuario["created_at"]), datetime(2026, 11, 19, 12, 0, tzinfo=MENOS_3))
        orden = self.fila("ordenes", id=45)
        self.assertEqual((orden["numero"], orden["fecha"], orden["cliente"]), ("OT-45", "2026-11-20", "Ana"))
        self.assertEqual((orden["fecha_ingreso"], orden["fecha_egreso"]), ("2026-11-18", "2026-11-20"))
        self.assertEqual(self.fila("orden_items", orden_id=45, producto_id=1)["precio_centavos"], 1500)
        self.assertEqual(self.fila("orden_servicio", orden_id=45)["precio_centavos"], 900)
        self.assertEqual(self.fila("orden_chequeo_final", orden_id=45, clave="entrega")["precio_centavos"], 50)
        ajuste = self.fila("movimientos", id=4)
        self.assertEqual((ajuste["tipo"], ajuste["stock_anterior"], ajuste["stock_nuevo"]), ("ajuste", 2, 4))
        self.assertEqual(
            datetime.fromisoformat(ajuste["fecha"]), datetime(2026, 11, 19, 13, 0, tzinfo=MENOS_3)
        )
        self.assertIs(self.fila("productos", id=2)["activo"], False)


def _resumen(cliente):
    return cliente.rpc("resumen_datos").execute().data


@sp.requiere_supabase
class DestinoYAtomicidadTest(unittest.TestCase):
    def setUp(self):
        self.cliente = sp.cliente_reiniciado()
        ruta, self.conn = crear_origen(self)
        poblar_completo(self.conn)
        self.datos = leer_origen(self, ruta)

    def test_destino_con_un_producto_se_niega_sin_escribir(self):
        from inventario.herramientas.migrar_a_supabase import ErrorDestino

        self.cliente.table("productos").insert({"codigo": "X-1", "nombre": "Previo", "stock": 1}).execute()
        antes = _resumen(self.cliente)
        with self.assertRaises(ErrorDestino) as ctx:
            _importar(self.cliente, self.datos)
        self.assertIn("no está vacío", str(ctx.exception))
        self.assertEqual(_resumen(self.cliente), antes)

    def test_los_catalogos_sembrados_se_reemplazan_por_los_del_origen(self):
        self.conn.execute("INSERT INTO categorias (id, clave, nombre) VALUES (30, 'casco', 'Casco')")
        self.conn.commit()
        ruta = self.conn.execute("PRAGMA database_list").fetchone()["file"]
        datos = leer_origen(self, ruta)
        _importar(self.cliente, datos)
        claves = {f["clave"] for f in self.cliente.table("categorias").select("clave").execute().data}
        self.assertEqual(claves, {"motor", "aceite", "filtro", "casco"})
        self.assertEqual(_resumen(self.cliente)["filas"]["categorias"], 4)

    def test_segunda_ejecucion_se_niega_y_no_duplica(self):
        from inventario.herramientas.migrar_a_supabase import ErrorDestino

        _importar(self.cliente, self.datos)
        despues_de_la_primera = _resumen(self.cliente)
        with self.assertRaises(ErrorDestino):
            _importar(self.cliente, self.datos)
        self.assertEqual(_resumen(self.cliente), despues_de_la_primera)

    def test_ultima_fila_de_orden_items_invalida_deja_el_destino_sin_cambios(self):
        from inventario.herramientas.migrar_a_supabase import ErrorDestino

        antes = _resumen(self.cliente)
        self.assertTrue(antes["destino_vacio"])
        self.datos.tablas["orden_items"].append(
            {"orden_id": 45, "producto_id": 2, "cantidad": 0, "precio_centavos": None}
        )
        with self.assertRaises(ErrorDestino):
            _importar(self.cliente, self.datos)
        self.assertEqual(_resumen(self.cliente), antes)

    def test_los_mensajes_de_error_no_incluyen_hashes_ni_salts(self):
        from inventario.herramientas.migrar_a_supabase import ErrorDestino

        self.datos.tablas["orden_items"].append(
            {"orden_id": 45, "producto_id": 2, "cantidad": 0, "precio_centavos": None}
        )
        with self.assertRaises(ErrorDestino) as ctx:
            _importar(self.cliente, self.datos)
        for secreto in (HASH_SECRETO, SALT_SECRETO, sp.key_de_prueba()):
            self.assertNotIn(secreto, str(ctx.exception))


PASSWORD_ORIGEN = "Clave-Del-Origen-1"


@sp.requiere_supabase
class ApiSobreLoImportadoTest(unittest.TestCase):
    def setUp(self):
        self.cliente = sp.cliente_reiniciado()
        self.ruta, self.conn = crear_origen(self)
        poblar_completo(self.conn)
        hash_hex, salt_hex = hashear_password(PASSWORD_ORIGEN)
        self.conn.execute("UPDATE usuarios SET username = 'admin', password_hash = ?, salt = ? WHERE id = 7", (hash_hex, salt_hex))
        self.conn.commit()
        _importar(self.cliente, leer_origen(self, self.ruta))

    def _cliente_api(self, **kw):
        app = crear_app(secret_key="clave-de-sesion-solo-para-tests-0123456789", password_admin=None, **kw)
        client = TestClient(app)
        client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)
        r = client.post("/api/login", json={"username": "admin", "password": PASSWORD_ORIGEN})
        self.assertEqual(r.status_code, 200)
        return client

    def _api_supabase(self):
        return self._cliente_api(backend="supabase", supabase_url=sp.url_de_prueba(), supabase_key=sp.key_de_prueba())

    def test_login_con_la_contrasena_del_origen(self):
        self.assertEqual(self._api_supabase().get("/api/me").json()["username"], "admin")

    def test_la_orden_nueva_tiene_id_mayor_al_maximo_copiado(self):
        c = self._api_supabase()
        r = c.post("/api/ordenes", json={"numero": "ot-46", "fecha": "2026-11-30", "componentes": [{"codigo": "P-1", "cantidad": 1}]})
        self.assertEqual(r.status_code, 201, r.text)
        self.assertGreater(r.json()["id"], 45)

    def test_ingreso_nuevo_crea_movimiento_con_id_mayor(self):
        c = self._api_supabase()
        self.assertEqual(c.post("/api/stock/ingreso", json={"codigo": "P-1", "cantidad": 1}).status_code, 200)
        self.assertGreater(_resumen(self.cliente)["max_id"]["movimientos"], 4)
        self.assertEqual(_resumen(self.cliente)["filas"]["movimientos"], 3)

    def test_la_orden_importada_es_identica_a_la_de_sqlite_sobre_el_origen(self):
        self.conn.close()
        en_supabase = self._api_supabase().get("/api/ordenes").json()
        en_sqlite = self._cliente_api(backend="sqlite", ruta_db=self.ruta).get("/api/ordenes").json()
        self.assertEqual([o_["numero"] for o_ in en_supabase], ["OT-45"])
        self.assertEqual(en_supabase, en_sqlite)


@sp.requiere_supabase
class VerificacionPosteriorTest(unittest.TestCase):
    def setUp(self):
        self.cliente = sp.cliente_reiniciado()
        ruta, self.conn = crear_origen(self)
        poblar_completo(self.conn)
        self.datos = leer_origen(self, ruta)

    def _verificar(self):
        from inventario.herramientas import migrar_a_supabase

        return migrar_a_supabase.verificar(self.cliente, self.datos)

    def test_copia_correcta_no_tiene_diferencias(self):
        _importar(self.cliente, self.datos)
        self.assertEqual(self._verificar(), [])

    def test_reporta_diferencia_de_filas_y_de_stock(self):
        _importar(self.cliente, self.datos)
        self.cliente.table("productos").update({"stock": 99}).eq("id", 1).execute()
        self.cliente.table("movimientos").delete().eq("id", 3).execute()
        diferencias = "\n".join(self._verificar())
        self.assertIn("stock", diferencias)
        self.assertIn("movimientos", diferencias)

    def test_reporta_max_id_distinto(self):
        _importar(self.cliente, self.datos)
        self.datos.tablas["ordenes"][0]["id"] = 46
        self.assertTrue(any("ordenes" in d for d in self._verificar()))
