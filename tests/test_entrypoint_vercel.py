"""`index.py` de la raiz: el entrypoint que Vercel detecta (C-08, D1/D4)."""
import importlib.util
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests import supabase_prueba as sp

RAIZ = Path(__file__).resolve().parent.parent
INDEX = RAIZ / "index.py"
SECRETO_SESION = "sesion-ficticia-solo-para-tests-0123456789"


def cargar_index(variables):
    """Importa `index.py` con SOLO `variables` en el entorno (clear=True); no toca ninguna base."""
    spec = importlib.util.spec_from_file_location("index_vercel_bajo_test", INDEX)
    modulo = importlib.util.module_from_spec(spec)
    with mock.patch.dict(os.environ, variables, clear=True):
        spec.loader.exec_module(modulo)
    return modulo


def variables(**cambios):
    base = {
        "INVENTARIO_BACKEND": "supabase",
        "SECRET_KEY": SECRETO_SESION,
        "SUPABASE_URL": "https://ficticia.example.invalid",
        "SUPABASE_KEY": "clave-ficticia-solo-para-tests-9876543210",
    }
    base.update(cambios)
    return base


class IndexTest(unittest.TestCase):
    def test_expone_app_con_las_rutas_de_la_aplicacion(self):
        modulo = cargar_index(variables())
        self.assertIsInstance(modulo.app, FastAPI)
        # Los routers van incluidos de forma diferida: la API se lee del esquema OpenAPI.
        paths_api = set(modulo.app.openapi()["paths"])
        for ruta in ("/api/login", "/api/inventario", "/api/ordenes"):
            with self.subTest(ruta=ruta):
                self.assertIn(ruta, paths_api)
        montajes = {getattr(r, "path", None) for r in modulo.app.routes}
        for ruta in ("/static", "/docs"):
            with self.subTest(ruta=ruta):
                self.assertIn(ruta, montajes)

    def test_la_cookie_se_construye_secure_aunque_https_only_diga_false(self):
        modulo = cargar_index(variables(SESSION_HTTPS_ONLY="false"))
        capa = [m for m in modulo.app.user_middleware if m.cls.__name__ == "SessionMiddleware"][0]
        self.assertTrue(capa.kwargs["https_only"])

    def test_con_backend_sqlite_o_ausente_la_carga_falla(self):
        for backend in ("sqlite", None):
            with self.subTest(backend=backend):
                env = variables()
                if backend is None:
                    del env["INVENTARIO_BACKEND"]
                else:
                    env["INVENTARIO_BACKEND"] = backend
                with self.assertRaises(RuntimeError) as ctx:
                    cargar_index(env)
                self.assertIn("INVENTARIO_BACKEND", str(ctx.exception))

    def test_no_lee_dotenv_ni_se_importa_como_modulo_de_test(self):
        texto = INDEX.read_text(encoding="utf-8")
        self.assertNotIn("load_dotenv", texto)
        self.assertNotIn("index_vercel_bajo_test", sys.modules)


@sp.requiere_supabase
class IndexContraProyectoDePruebaTest(unittest.TestCase):
    def setUp(self):
        sp.cliente_reiniciado()
        modulo = cargar_index(
            variables(SUPABASE_URL=sp.url_de_prueba(), SUPABASE_KEY=sp.key_de_prueba())
        )
        self.client = TestClient(modulo.app, base_url="https://testserver", follow_redirects=False)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def test_login_y_estaticos(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["x-frame-options"], "DENY")
        self.assertIn("text/html", r.headers["content-type"])
        r = self.client.get("/static/js/login.js")
        self.assertEqual(r.status_code, 200)
        self.assertIn("javascript", r.headers["content-type"])

    def test_paginas_protegidas_redirigen_y_docs_responde(self):
        for ruta in ("/inventario", "/ordenes", "/reportes"):
            with self.subTest(ruta=ruta):
                r = self.client.get(ruta)
                self.assertEqual(r.status_code, 303)
                self.assertEqual(r.headers["location"], "/")
        self.assertEqual(self.client.get("/docs").status_code, 200)


if __name__ == "__main__":
    unittest.main()
