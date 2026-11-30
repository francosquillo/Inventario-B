"""La API con backend `supabase` contra el proyecto Supabase DE PRUEBA (C-07a, 8.3)."""
import logging
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from inventario.api.app import crear_app
from inventario.repositories.fabrica import repositorios_supabase
from inventario.services.inicializacion_service import sembrar_admin
from tests import supabase_prueba as sp
from tests.helpers import PASSWORD_ADMIN_TEST

SECRET_KEY_SESION = "clave-de-sesion-solo-para-tests-0123456789"


class _Recolector(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.DEBUG)
        self.textos = []

    def emit(self, record):
        self.textos.append(record.getMessage())


def _crear_app(**extra):
    return crear_app(
        backend="supabase",
        supabase_url=sp.url_de_prueba(),
        supabase_key=sp.key_de_prueba(),
        secret_key=SECRET_KEY_SESION,
        password_admin=None,
        **extra,
    )


@sp.requiere_supabase
class ArranqueSupabaseTest(unittest.TestCase):
    def test_sin_el_esquema_no_arranca_y_el_error_no_muestra_secretos(self):
        app = _crear_app(funcion_version="esquema_que_no_existe")
        with self.assertRaises(RuntimeError) as ctx:
            with TestClient(app):
                pass
        mensaje = str(ctx.exception)
        self.assertIn("schema.sql", mensaje)
        for secreto in (sp.key_de_prueba(), sp.url_de_prueba()):
            self.assertNotIn(secreto, mensaje)

    def test_arranca_sin_crear_usuarios(self):
        repos = repositorios_supabase(sp.cliente_reiniciado())
        with TestClient(_crear_app()) as client:
            self.assertEqual(client.get("/api/me").status_code, 401)
        self.assertIsNone(repos.usuarios.obtener_por_username("admin"))


@sp.requiere_supabase
class RecorridoSupabaseTest(unittest.TestCase):
    def setUp(self):
        repos = repositorios_supabase(sp.cliente_reiniciado())
        sembrar_admin(repos.usuarios, PASSWORD_ADMIN_TEST)
        self.recolector = _Recolector()
        raiz = logging.getLogger()
        raiz.addHandler(self.recolector)
        self.addCleanup(raiz.removeHandler, self.recolector)
        self.client = TestClient(_crear_app())
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def test_recorrido_login_ingreso_orden_edicion_borrado_y_movimientos(self):
        c = self.client
        self.assertEqual(c.get("/api/me").status_code, 401)
        r = c.post("/api/login", json={"username": "admin", "password": PASSWORD_ADMIN_TEST})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(c.get("/api/me").json()["username"], "admin")

        r = c.post("/api/stock/ingreso", json={"codigo": "P-1", "cantidad": 10, "nombre": "Pieza"})
        self.assertEqual(r.status_code, 200, r.text)

        orden = {"numero": "ot-1", "fecha": "2026-11-30", "componentes": [{"codigo": "P-1", "cantidad": 3}]}
        r = c.post("/api/ordenes", json=orden)
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(r.json()["numero"], "OT-1")
        self.assertEqual(self.stock(), 7)

        r = c.post("/api/ordenes", json=orden)  # mismo numero
        self.assertEqual(r.status_code, 409)
        r = c.post("/api/ordenes", json={**orden, "numero": "ot-2", "componentes": [{"codigo": "P-1", "cantidad": 99}]})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["faltantes"], [{"codigo": "P-1", "disponible": 7, "solicitado": 99}])

        r = c.put("/api/ordenes/OT-1", json={"fecha": "2026-11-30", "componentes": [{"codigo": "P-1", "cantidad": 5}]})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.stock(), 5)

        r = c.get("/api/ordenes")
        self.assertEqual([o["numero"] for o in r.json()], ["OT-1"])

        r = c.delete("/api/ordenes/OT-1", params={"reintegrar": "true"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.stock(), 10)

        r = c.get("/api/movimientos", params={"codigo": "P-1"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual([m["tipo"] for m in r.json()], ["ingreso"])  # las ordenes no escriben movimientos

        self.assertEqual(c.post("/api/logout").status_code, 204)
        self.assertEqual(c.get("/api/ordenes").status_code, 401)

        for texto in self.recolector.textos:  # ningun log contiene la clave ni la URL del proyecto
            self.assertNotIn(sp.key_de_prueba(), texto)
            self.assertNotIn(sp.url_de_prueba(), texto)

    def stock(self):
        productos = self.client.get("/api/inventario").json()
        return {p["codigo"]: p["stock"] for p in productos}["P-1"]

    def test_las_respuestas_de_error_no_incluyen_la_clave(self):
        c = self.client
        c.post("/api/login", json={"username": "admin", "password": PASSWORD_ADMIN_TEST})
        for r in (
            c.post("/api/stock/egreso", json={"codigo": "NO-EXISTE", "cantidad": 1}),
            c.post("/api/ordenes", json={"numero": "x", "fecha": "2026-11-30", "componentes": [{"codigo": "NO", "cantidad": 1}]}),
            c.delete("/api/ordenes/OT-99", params={"reintegrar": "false"}),
        ):
            self.assertIn(r.status_code, (404, 409, 422))
            self.assertNotIn(sp.key_de_prueba(), r.text)
            self.assertNotIn(sp.url_de_prueba(), r.text)

    def test_no_crea_ni_abre_el_archivo_sqlite(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "no-debe-existir.db"
            app = _crear_app(ruta_db=str(ruta))
            with TestClient(app) as client:
                r = client.post("/api/login", json={"username": "admin", "password": PASSWORD_ADMIN_TEST})
                self.assertEqual(r.status_code, 200)
                self.assertEqual(client.get("/api/inventario").status_code, 200)
            self.assertFalse(ruta.exists())
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_al_apagar_la_app_se_cierra_la_sesion_http_del_cliente(self):
        app = _crear_app()
        with TestClient(app):
            cliente = app.state.cliente_supabase
            self.assertFalse(cliente.postgrest.session.is_closed)
        self.assertTrue(cliente.postgrest.session.is_closed)

    def test_el_login_con_clave_incorrecta_es_401(self):
        r = self.client.post("/api/login", json={"username": "admin", "password": "otra"})
        self.assertEqual(r.status_code, 401)


if __name__ == "__main__":
    unittest.main()
