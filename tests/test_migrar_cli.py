"""CLI de operador de la migracion de datos (C-07b, grupo 4). Nunca usa dev-local.db ni produccion."""
import contextlib
import io
import unittest
from urllib.parse import urlparse

from inventario.herramientas import migrar_a_supabase as m
from tests import supabase_prueba as sp
from tests.test_migracion_origen import HASH_SECRETO, SALT_SECRETO, crear_origen, poblar_completo


def ejecutar(argv, **kw):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            codigo = m.main(argv, **kw)
        except SystemExit as exc:
            codigo = exc.code
    return codigo, out.getvalue(), err.getvalue()


def _origen(testcase, poblar=True):
    ruta, conn = crear_origen(testcase)
    if poblar:
        poblar_completo(conn)
    conn.close()
    return ruta


def _proyecto():
    return urlparse(sp.url_de_prueba()).hostname.split(".")[0]


class ArgumentosYTopeTest(unittest.TestCase):
    def test_origen_es_obligatorio_y_no_tiene_valor_por_defecto(self):
        codigo, _, err = ejecutar([])
        self.assertEqual(codigo, 2)
        self.assertIn("--origen", err)

    def test_no_existe_opcion_para_reemplazar_el_destino(self):
        ruta = _origen(self)
        for opcion in ("--reemplazar-destino", "--forzar"):
            with self.subTest(opcion=opcion):
                codigo, _, _ = ejecutar(["--origen", ruta, opcion])
                self.assertEqual(codigo, 2)

    def test_origen_inexistente_da_error_sin_conectar(self):
        codigo, _, err = ejecutar(["--origen", "no-existe-nunca.db", "--simular"])
        self.assertNotEqual(codigo, 0)
        self.assertIn("no-existe-nunca.db", err)

    def test_origen_que_no_es_sqlite_da_error_limpio_sin_conectar(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "texto.db")
            with open(ruta, "w") as f:
                f.write("no soy una base de datos " * 20)
            for extra in (["--simular"], []):
                with self.subTest(extra=extra):
                    codigo, out, err = ejecutar(["--origen", ruta, *extra])
                    self.assertEqual(codigo, 1)
                    self.assertIn(ruta, err)
                    self.assertIn("no es una base SQLite", err)
                    self.assertNotIn("Traceback", err)
                    self.assertNotIn("Proyecto destino", out)

    def test_origen_con_problemas_se_lista_y_aborta(self):
        ruta, conn = crear_origen(self)
        poblar_completo(conn)
        conn.execute("INSERT INTO categorias (id, clave, nombre) VALUES (20, 'a', 'Ñandú')")
        conn.execute("INSERT INTO categorias (id, clave, nombre) VALUES (21, 'b', 'ñandú')")
        conn.commit()
        conn.close()
        codigo, _, err = ejecutar(["--origen", ruta, "--simular"])
        self.assertEqual(codigo, 1)
        self.assertIn("categorias", err)
        self.assertNotIn(HASH_SECRETO, err)

    def test_sobre_el_tope_aborta_con_tamano_y_tope_sin_conectar(self):
        ruta = _origen(self)
        codigo, out, err = ejecutar(["--origen", ruta, "--simular", "--tope-mb", "0.0001"])
        self.assertEqual(codigo, 1)
        self.assertIn("tope", err)
        self.assertNotIn("Confirmación", out)


@sp.requiere_supabase
class FlujoContraDestinoDePruebaTest(unittest.TestCase):
    def setUp(self):
        self.cliente = sp.cliente_reiniciado()
        self.ruta = _origen(self)

    def correr(self, extra=(), entrada=lambda _: "", **kw):
        return ejecutar(
            ["--origen", self.ruta, *extra], cliente=self.cliente, url=sp.url_de_prueba(), entrada=entrada, **kw
        )

    def filas(self, tabla):
        return self.cliente.rpc("resumen_datos").execute().data["filas"][tabla]

    def test_simular_informa_conteos_y_tamano_y_no_escribe(self):
        codigo, out, _ = self.correr(["--simular"])
        self.assertEqual(codigo, 0)
        self.assertIn("productos: 2", out)
        self.assertIn("bytes", out)
        self.assertIn(_proyecto(), out)
        self.assertEqual(self.filas("productos"), 0)
        self.assertTrue(self.cliente.rpc("resumen_datos").execute().data["destino_vacio"])

    def test_sin_escribir_el_identificador_correcto_no_escribe(self):
        codigo, out, err = self.correr(entrada=lambda _: "otro-proyecto")
        self.assertNotEqual(codigo, 0)
        self.assertEqual(self.filas("productos"), 0)
        self.assertIn("No se escribió", out + err)

    def test_con_la_confirmacion_correcta_migra_y_verifica(self):
        codigo, out, _ = self.correr(entrada=lambda _: _proyecto())
        self.assertEqual(codigo, 0, out)
        self.assertEqual(self.filas("productos"), 2)
        self.assertIn("coinciden", out)

    def test_si_la_verificacion_posterior_falla_avisa_que_se_copio_y_sale_con_3(self):
        # Cliente real hacia un puerto cerrado solo para la verificacion: la copia ya se hizo.
        from inventario.repositories.supabase_repo import cerrar_cliente, crear_cliente

        inalcanzable = crear_cliente("http://127.0.0.1:9", sp.key_de_prueba())
        self.addCleanup(cerrar_cliente, inalcanzable)
        codigo, out, err = self.correr(
            entrada=lambda _: _proyecto(), cliente_verificacion=inalcanzable
        )
        self.assertEqual(codigo, 3)
        self.assertEqual(self.filas("productos"), 2)  # la copia SI quedo escrita
        texto = out + err
        self.assertIn("se hizo", texto)
        self.assertIn("resumen_datos", texto)
        self.assertIn("no reintentes", texto.lower())
        self.assertNotIn("Traceback", texto)
        for secreto in (sp.key_de_prueba(), sp.url_de_prueba(), HASH_SECRETO, SALT_SECRETO, "127.0.0.1"):
            self.assertNotIn(secreto, texto)

    def test_destino_con_datos_se_niega_incluso_simulando(self):
        self.cliente.table("productos").insert({"codigo": "X-1", "nombre": "Previo", "stock": 1}).execute()
        codigo, _, err = self.correr(["--simular"])
        self.assertEqual(codigo, 1)
        self.assertIn("no está vacío", err)

    def test_toda_la_salida_esta_libre_de_secretos(self):
        con_datos = []
        for extra, entrada in (
            (["--simular"], lambda _: ""),
            ((), lambda _: "otro"),
            ((), lambda _: _proyecto()),
            ((), lambda _: _proyecto()),  # segunda ejecucion: error del destino
        ):
            _, out, err = self.correr(extra, entrada=entrada)
            con_datos.append(out + err)
        for texto in con_datos:
            for secreto in (sp.key_de_prueba(), sp.url_de_prueba(), HASH_SECRETO, SALT_SECRETO):
                self.assertNotIn(secreto, texto)


if __name__ == "__main__":
    unittest.main()
