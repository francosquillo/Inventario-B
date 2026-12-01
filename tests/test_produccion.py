"""Fabrica de produccion (C-08, D2/D3): solo Supabase, variables obligatorias y cookie Secure."""
import logging
import os
import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from inventario.api.produccion import crear_app_produccion
from inventario.repositories.fabrica import repositorios_supabase
from inventario.services.inicializacion_service import sembrar_admin
from tests import supabase_prueba as sp
from tests.helpers import PASSWORD_ADMIN_TEST

# Valores ficticios (no son secretos reales): solo sirven para comprobar que no se filtran.
SECRETO_SESION = "sesion-ficticia-solo-para-tests-0123456789"
URL_FICTICIA = "https://ficticia.example.invalid"
CLAVE_FICTICIA = "clave-ficticia-solo-para-tests-9876543210"


def entorno(**cambios):
    base = {
        "INVENTARIO_BACKEND": "supabase",
        "SECRET_KEY": SECRETO_SESION,
        "SUPABASE_URL": URL_FICTICIA,
        "SUPABASE_KEY": CLAVE_FICTICIA,
    }
    base.update(cambios)
    return {k: v for k, v in base.items() if v is not None}


class BackendDeProduccionTest(unittest.TestCase):
    def test_backend_ausente_o_vacio_se_rechaza_sin_crear_sqlite(self):
        for backend in (None, "", "  "):
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as tmp:
                ruta = Path(tmp) / "no-debe-existir.db"
                env = entorno(INVENTARIO_BACKEND=backend, INVENTARIO_DB_PATH=str(ruta))
                with self.assertRaises(RuntimeError) as ctx:
                    crear_app_produccion(env)
                self.assertIn("INVENTARIO_BACKEND", str(ctx.exception))
                self.assertIn("supabase", str(ctx.exception))
                self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_backend_sqlite_explicito_se_rechaza(self):
        for backend in ("sqlite", "SQLite"):
            with self.subTest(backend=backend):
                with self.assertRaises(RuntimeError) as ctx:
                    crear_app_produccion(entorno(INVENTARIO_BACKEND=backend))
                self.assertIn("INVENTARIO_BACKEND", str(ctx.exception))
                self.assertIn("supabase", str(ctx.exception))

    def test_backend_invalido_da_el_error_de_valor_invalido(self):
        with self.assertRaises(RuntimeError) as ctx:
            crear_app_produccion(entorno(INVENTARIO_BACKEND="mysql"))
        self.assertIn("INVENTARIO_BACKEND", str(ctx.exception))

    def test_supabase_en_cualquier_mayuscula_devuelve_la_app_sin_conectarse(self):
        for backend in ("supabase", "SUPABASE", " Supabase "):
            with self.subTest(backend=backend):
                app = crear_app_produccion(entorno(INVENTARIO_BACKEND=backend))
                self.assertIsInstance(app, FastAPI)  # sin entrar al lifespan no hay red

    def test_no_exige_admin_ni_ruta_sqlite_ni_toca_os_environ(self):
        antes = dict(os.environ)
        app = crear_app_produccion(entorno())
        self.assertIsInstance(app, FastAPI)
        self.assertEqual(dict(os.environ), antes)


class VariablesObligatoriasTest(unittest.TestCase):
    def test_cada_faltante_se_nombra(self):
        for faltante in ("SECRET_KEY", "SUPABASE_URL", "SUPABASE_KEY"):
            for valor in (None, "", "   "):
                with self.subTest(faltante=faltante, valor=valor):
                    with self.assertRaises(RuntimeError) as ctx:
                        crear_app_produccion(entorno(**{faltante: valor}))
                    self.assertIn(faltante, str(ctx.exception))

    def test_un_solo_error_nombra_todas_las_faltantes(self):
        with self.assertRaises(RuntimeError) as ctx:
            crear_app_produccion(entorno(SUPABASE_URL=None, SUPABASE_KEY=""))
        mensaje = str(ctx.exception)
        self.assertIn("SUPABASE_URL", mensaje)
        self.assertIn("SUPABASE_KEY", mensaje)
        self.assertNotIn("SECRET_KEY", mensaje)

    def test_el_error_no_filtra_valores(self):
        with self.assertRaises(RuntimeError) as ctx:
            crear_app_produccion(entorno(SUPABASE_URL=""))
        mensaje = str(ctx.exception)
        for valor in (SECRETO_SESION, CLAVE_FICTICIA):
            self.assertNotIn(valor, mensaje)


@sp.requiere_supabase
class ProduccionContraProyectoDePruebaTest(unittest.TestCase):
    def _entorno(self, **cambios):
        reales = {"SUPABASE_URL": sp.url_de_prueba(), "SUPABASE_KEY": sp.key_de_prueba()}
        return entorno(**reales, **cambios)

    def test_la_cookie_de_sesion_es_secure_httponly_y_lax(self):
        repos = repositorios_supabase(sp.cliente_reiniciado())
        sembrar_admin(repos.usuarios, PASSWORD_ADMIN_TEST)
        for extra in ({}, {"SESSION_HTTPS_ONLY": "false"}):
            with self.subTest(extra=extra):
                app = crear_app_produccion(self._entorno(**extra))
                with TestClient(app, base_url="https://testserver") as client:
                    r = client.post(
                        "/api/login", json={"username": "admin", "password": PASSWORD_ADMIN_TEST}
                    )
                    self.assertEqual(r.status_code, 200)
                    cookie = r.headers["set-cookie"].lower()
                    self.assertIn("inventario_session=", cookie)
                    self.assertIn("secure", cookie)
                    self.assertIn("httponly", cookie)
                    self.assertIn("samesite=lax", cookie)

    def test_arranca_sin_admin_ni_contrasenas_en_el_log(self):
        repos = repositorios_supabase(sp.cliente_reiniciado())
        textos = []

        class Recolector(logging.Handler):
            def emit(self, record):
                textos.append(record.getMessage())

        recolector = Recolector(level=logging.DEBUG)
        raiz = logging.getLogger()
        raiz.addHandler(recolector)
        self.addCleanup(raiz.removeHandler, recolector)
        app = crear_app_produccion(self._entorno())
        with TestClient(app, base_url="https://testserver") as client:
            self.assertEqual(client.get("/api/me").status_code, 401)
        self.assertIsNone(repos.usuarios.obtener_por_username("admin"))
        for texto in textos:
            self.assertNotIn("contrasena", texto.lower())
            self.assertNotIn(sp.key_de_prueba(), texto)


if __name__ == "__main__":
    unittest.main()
