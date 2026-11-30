"""Comando explicito que crea el `admin` en Supabase (C-07a, D6). La logica corre aqui sobre un
repositorio SQLite real (sin red); contra el proyecto Supabase de prueba, mas abajo."""
import io
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from inventario.herramientas.sembrar_admin import main
from inventario.repositories.sqlite_repo import SqliteUsuarioRepository
from inventario.security import verificar_password
from tests import supabase_prueba as sp
from tests.helpers import conexion_inicializada

PASSWORD = "Clave-Admin-Unica-1"
ENTORNO_OK = {
    "INVENTARIO_BACKEND": "supabase",
    "SUPABASE_URL": "https://proyecto-falso.invalid",
    "SUPABASE_KEY": "valor-secreto-que-nunca-debe-verse",
    "ADMIN_DEFAULT_PASSWORD": PASSWORD,
}


def ejecutar(entorno, usuarios=None):
    salida, error = io.StringIO(), io.StringIO()
    with mock.patch.dict(os.environ, entorno, clear=True):
        with redirect_stdout(salida), redirect_stderr(error):
            codigo = main([], usuarios=usuarios)
    return codigo, salida.getvalue() + error.getvalue()


class SembrarAdminTest(unittest.TestCase):
    def setUp(self):
        conn = conexion_inicializada()
        self.addCleanup(conn.close)
        self.usuarios = SqliteUsuarioRepository(conn)

    def test_sin_password_falla_y_no_crea_usuarios(self):
        entorno = {k: v for k, v in ENTORNO_OK.items() if k != "ADMIN_DEFAULT_PASSWORD"}
        codigo, texto = ejecutar(entorno, self.usuarios)
        self.assertNotEqual(codigo, 0)
        self.assertIn("ADMIN_DEFAULT_PASSWORD", texto)
        self.assertIsNone(self.usuarios.obtener_por_username("admin"))

    def test_password_vacia_cuenta_como_faltante(self):
        codigo, texto = ejecutar({**ENTORNO_OK, "ADMIN_DEFAULT_PASSWORD": "   "}, self.usuarios)
        self.assertNotEqual(codigo, 0)
        self.assertIn("ADMIN_DEFAULT_PASSWORD", texto)
        self.assertIsNone(self.usuarios.obtener_por_username("admin"))

    def test_crea_el_admin_con_hash_pbkdf2_y_no_imprime_secretos(self):
        codigo, texto = ejecutar(ENTORNO_OK, self.usuarios)
        self.assertEqual(codigo, 0)
        admin = self.usuarios.obtener_por_username("admin")
        self.assertIsNotNone(admin)
        self.assertNotEqual(admin.password_hash, PASSWORD)
        self.assertTrue(verificar_password(PASSWORD, admin.password_hash, admin.salt))
        for secreto in (PASSWORD, ENTORNO_OK["SUPABASE_KEY"], ENTORNO_OK["SUPABASE_URL"]):
            self.assertNotIn(secreto, texto)

    def test_repetido_informa_que_existe_y_no_cambia_la_contrasena(self):
        ejecutar(ENTORNO_OK, self.usuarios)
        antes = self.usuarios.obtener_por_username("admin")
        codigo, texto = ejecutar({**ENTORNO_OK, "ADMIN_DEFAULT_PASSWORD": "Otra-Clave-9"}, self.usuarios)
        self.assertEqual(codigo, 0)
        self.assertIn("ya existe", texto)
        self.assertEqual(self.usuarios.obtener_por_username("admin"), antes)
        self.assertTrue(verificar_password(PASSWORD, antes.password_hash, antes.salt))

    def test_exige_backend_supabase(self):
        for backend in ("sqlite", ""):
            with self.subTest(backend=backend):
                codigo, texto = ejecutar({**ENTORNO_OK, "INVENTARIO_BACKEND": backend}, self.usuarios)
                self.assertNotEqual(codigo, 0)
                self.assertIn("INVENTARIO_BACKEND", texto)
        self.assertIsNone(self.usuarios.obtener_por_username("admin"))

    def test_exige_url_y_clave_nombrando_la_que_falta(self):
        for faltante in ("SUPABASE_URL", "SUPABASE_KEY"):
            with self.subTest(faltante=faltante):
                entorno = {k: v for k, v in ENTORNO_OK.items() if k != faltante}
                codigo, texto = ejecutar(entorno, self.usuarios)
                self.assertNotEqual(codigo, 0)
                self.assertIn(faltante, texto)
                self.assertNotIn(ENTORNO_OK["SUPABASE_KEY"], texto)


@sp.requiere_supabase
class SembrarAdminSupabaseTest(unittest.TestCase):
    """Contra el proyecto de prueba, con la clave del entorno de pruebas (nunca la de produccion)."""

    def entorno(self, **extra):
        return {
            "INVENTARIO_BACKEND": "supabase",
            "SUPABASE_URL": sp.url_de_prueba(),
            "SUPABASE_KEY": sp.key_de_prueba(),
            "ADMIN_DEFAULT_PASSWORD": PASSWORD,
            **extra,
        }

    def test_crea_el_admin_una_sola_vez(self):
        from inventario.repositories.fabrica import repositorios_supabase

        repos = repositorios_supabase(sp.cliente_reiniciado())
        codigo, texto = ejecutar(self.entorno())  # repositorio real de Supabase
        self.assertEqual(codigo, 0, texto)
        admin = repos.usuarios.obtener_por_username("admin")
        self.assertTrue(verificar_password(PASSWORD, admin.password_hash, admin.salt))
        codigo, texto = ejecutar(self.entorno(ADMIN_DEFAULT_PASSWORD="Otra-Clave-9"))
        self.assertEqual(codigo, 0, texto)
        self.assertIn("ya existe", texto)
        self.assertEqual(repos.usuarios.obtener_por_username("admin"), admin)
        for secreto in (PASSWORD, sp.key_de_prueba(), sp.url_de_prueba()):
            self.assertNotIn(secreto, texto)


if __name__ == "__main__":
    unittest.main()
