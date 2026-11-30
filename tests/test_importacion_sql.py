"""Chequeos estaticos (sin red) de supabase/importacion.sql (C-07b, D1/D7: S3, S4, S6)."""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RUTA = RAIZ / "supabase" / "importacion.sql"
TABLAS = (
    "usuarios", "categorias", "productos", "ordenes", "orden_items", "movimientos",
    "procesos", "orden_procesos", "servicios_generales", "servicio_chequeos",
    "orden_servicio", "orden_servicio_chequeos", "orden_chequeo_final",
)
TABLAS_CON_IDENTITY = (
    "usuarios", "categorias", "productos", "procesos", "servicios_generales", "ordenes", "movimientos",
)


def _sin_comentarios(sql):
    return re.sub(r"--[^\n]*", "", sql)


def _funciones(sql):
    partes = re.split(r"(?=\bcreate (?:or replace )?function\b)", _sin_comentarios(sql), flags=re.I)
    return [p for p in partes if re.match(r"create (?:or replace )?function\b", p, re.I)]


class ImportacionSqlTest(unittest.TestCase):
    def setUp(self):
        self.sql = RUTA.read_text(encoding="utf-8")
        self.codigo = _sin_comentarios(self.sql)

    def test_declara_importar_datos_y_resumen_datos(self):
        nombres = [re.match(r"create (?:or replace )?function public\.(\w+)", f, re.I).group(1) for f in _funciones(self.sql)]
        self.assertEqual(sorted(nombres), ["importar_datos", "resumen_datos"])

    def test_ninguna_funcion_es_security_definer(self):
        self.assertNotRegex(self.codigo, re.compile(r"security\s+definer", re.I))

    def test_todas_las_funciones_tienen_search_path_vacio(self):
        for f in _funciones(self.sql):
            with self.subTest(funcion=f[:60]):
                self.assertRegex(f, re.compile(r"set\s+search_path\s*=\s*''", re.I))

    def test_revoca_a_anon_authenticated_y_public_y_concede_solo_a_service_role(self):
        for firma in (r"resumen_datos\(\)", r"importar_datos\(jsonb\)"):
            with self.subTest(funcion=firma):
                self.assertRegex(
                    self.codigo,
                    re.compile(rf"revoke\s+all\s+on\s+function\s+public\.{firma}\s+from\s+anon,\s*authenticated,\s*public", re.I),
                )
                self.assertRegex(
                    self.codigo,
                    re.compile(rf"grant\s+execute\s+on\s+function\s+public\.{firma}\s+to\s+service_role\s*;", re.I),
                )
        for rol in ("anon", "authenticated", "public"):
            self.assertNotRegex(self.codigo, re.compile(rf"grant\s+[^;]*\bto\s+[^;]*\b{rol}\b", re.I))

    def test_usa_una_sola_transaccion_y_bloquea_las_13_tablas(self):
        bloqueo = re.search(r"lock table(.*?)in exclusive mode", self.codigo, re.S | re.I)
        self.assertIsNotNone(bloqueo)
        for tabla in TABLAS:
            self.assertIn(f"public.{tabla}", bloqueo.group(1))

    def test_inserta_con_ids_del_origen_y_ajusta_cada_secuencia(self):
        for tabla in TABLAS_CON_IDENTITY:
            with self.subTest(tabla=tabla):
                self.assertRegex(self.codigo, re.compile(rf"insert into public\.{tabla}\s+overriding system value", re.I))
                self.assertIn(f"public.{tabla}_id_seq", self.codigo)
        self.assertIn("setval(", self.codigo)

    def test_se_niega_si_el_destino_no_esta_vacio(self):
        self.assertIn("destino_no_vacio", self.codigo)

    def test_no_contiene_claves_ni_urls(self):
        self.assertNotRegex(self.sql, re.compile(r"sb_secret_|sb_publishable_|eyJ[A-Za-z0-9_-]{20,}|https?://", re.I))


if __name__ == "__main__":
    unittest.main()
