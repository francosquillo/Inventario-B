"""Selector de backend y configuracion de Supabase al crear la app (sin red) (C-07a, D4)."""
import os
import unittest
from unittest import mock

from inventario.api.app import crear_app
from tests.helpers import cliente_de_test

CLAVE_SECRETA = "valor-secreto-que-nunca-debe-verse"
URL_FALSA = "https://proyecto-falso.invalid"


def _crear(**kwargs):
    return crear_app(secret_key="clave-de-sesion-de-test", password_admin="Clave-Test-1", **kwargs)


class SelectorDeBackendTest(unittest.TestCase):
    def test_backend_invalido_nombra_los_valores_admitidos(self):
        with self.assertRaises(RuntimeError) as ctx:
            _crear(backend="postgres")
        mensaje = str(ctx.exception)
        self.assertIn("sqlite", mensaje)
        self.assertIn("supabase", mensaje)

    def test_el_backend_se_toma_del_entorno_si_no_se_pasa(self):
        with mock.patch.dict(os.environ, {"INVENTARIO_BACKEND": "postgres"}):
            with self.assertRaises(RuntimeError) as ctx:
                _crear()
        self.assertIn("INVENTARIO_BACKEND", str(ctx.exception))

    def test_sqlite_es_el_backend_por_defecto(self):
        with mock.patch.dict(os.environ, {"INVENTARIO_BACKEND": ""}):
            client, _ = cliente_de_test(self.addCleanup)
        self.assertEqual(client.app.state.backend, "sqlite")
        self.assertEqual(client.get("/api/me").status_code, 401)


class ConfiguracionDeSupabaseTest(unittest.TestCase):
    def assertFalla(self, nombre_faltante, **kwargs):
        with mock.patch.dict(os.environ, clear=True):
            with self.assertRaises(RuntimeError) as ctx:
                _crear(backend="supabase", **kwargs)
        mensaje = str(ctx.exception)
        self.assertIn(nombre_faltante, mensaje)
        for valor in (CLAVE_SECRETA, URL_FALSA):
            self.assertNotIn(valor, mensaje)

    def test_falta_la_clave(self):
        self.assertFalla("SUPABASE_KEY", supabase_url=URL_FALSA, supabase_key=None)

    def test_falta_la_url(self):
        self.assertFalla("SUPABASE_URL", supabase_url=None, supabase_key=CLAVE_SECRETA)

    def test_vacias_cuentan_como_faltantes(self):
        self.assertFalla("SUPABASE_KEY", supabase_url=URL_FALSA, supabase_key="   ")
        self.assertFalla("SUPABASE_URL", supabase_url="", supabase_key=CLAVE_SECRETA)

    def test_las_variables_de_entorno_se_usan_si_no_se_pasan(self):
        entorno = {"SUPABASE_URL": URL_FALSA}
        with mock.patch.dict(os.environ, entorno, clear=True):
            with self.assertRaises(RuntimeError) as ctx:
                _crear(backend="supabase")
        self.assertIn("SUPABASE_KEY", str(ctx.exception))
        self.assertNotIn(URL_FALSA, str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
