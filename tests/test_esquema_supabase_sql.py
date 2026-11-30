"""Chequeos estaticos (sin red) de supabase/schema.sql y supabase/test_reset.sql (C-07a, D1/D9)."""
import re
import unittest
from pathlib import Path

from inventario.domain.chequeo_final import CLAVES_CHEQUEO_FINAL

RAIZ = Path(__file__).resolve().parent.parent
SCHEMA = (RAIZ / "supabase" / "schema.sql").read_text(encoding="utf-8")
RESET = (RAIZ / "supabase" / "test_reset.sql").read_text(encoding="utf-8")

TABLAS = (
    "usuarios", "categorias", "productos", "ordenes", "orden_items", "movimientos",
    "procesos", "orden_procesos", "servicios_generales", "servicio_chequeos",
    "orden_servicio", "orden_servicio_chequeos", "orden_chequeo_final",
)


def _sin_comentarios(sql):
    return re.sub(r"--[^\n]*", "", sql)


def _funciones(sql):
    """Cuerpos completos (desde `create function` hasta el siguiente) de cada funcion."""
    sql = _sin_comentarios(sql)
    partes = re.split(r"(?=\bcreate (?:or replace )?function\b)", sql, flags=re.I)
    return [p for p in partes if re.match(r"create (?:or replace )?function\b", p, re.I)]


def _tabla(sql, nombre):
    """Texto de `create table public.<nombre> (...)` hasta el `;` que lo cierra."""
    m = re.search(rf"create table public\.{nombre}\s*\((.*?)\n\);", _sin_comentarios(sql), re.S | re.I)
    assert m, f"no se encontro la tabla {nombre}"
    return m.group(1)


class TablasYSeguridadTest(unittest.TestCase):
    def test_declara_las_13_tablas(self):
        declaradas = re.findall(r"create table public\.(\w+)", _sin_comentarios(SCHEMA), re.I)
        self.assertEqual(sorted(declaradas), sorted(TABLAS))

    def test_rls_habilitado_en_las_13(self):
        habilitadas = re.findall(
            r"alter table public\.(\w+) enable row level security", _sin_comentarios(SCHEMA), re.I
        )
        self.assertEqual(sorted(habilitadas), sorted(TABLAS))

    def test_sin_politicas_rls(self):
        # S2: RLS sin politicas; solo la clave secreta (que saltea RLS) opera.
        self.assertNotRegex(_sin_comentarios(SCHEMA), re.compile(r"create policy", re.I))

    def test_revoca_privilegios_a_roles_publicos(self):
        sql = _sin_comentarios(SCHEMA).lower()
        for objeto in ("tables", "sequences", "functions"):
            with self.subTest(objeto=objeto):
                self.assertIn(
                    f"revoke all on all {objeto} in schema public from anon, authenticated, public",
                    sql,
                )
                self.assertIn(
                    f"alter default privileges in schema public revoke all on {objeto} "
                    "from anon, authenticated, public",
                    sql,
                )

    def test_ninguna_funcion_security_definer(self):
        self.assertNotRegex(_sin_comentarios(SCHEMA), re.compile(r"security\s+definer", re.I))
        self.assertNotRegex(_sin_comentarios(RESET), re.compile(r"security\s+definer", re.I))


class FuncionesTest(unittest.TestCase):
    def test_hay_funciones(self):
        self.assertGreaterEqual(len(_funciones(SCHEMA)), 1)

    def test_cada_funcion_fija_search_path_vacio(self):
        for cuerpo in _funciones(SCHEMA):
            nombre = re.match(r"create (?:or replace )?function\s+(\S+?)\(", cuerpo, re.I).group(1)
            with self.subTest(funcion=nombre):
                self.assertRegex(cuerpo, re.compile(r"set search_path = ''", re.I))

    def test_cada_funcion_se_concede_solo_a_service_role(self):
        sql = _sin_comentarios(SCHEMA)
        for cuerpo in _funciones(SCHEMA):
            nombre = re.match(r"create (?:or replace )?function\s+public\.(\w+)\(", cuerpo, re.I).group(1)
            with self.subTest(funcion=nombre):
                self.assertRegex(
                    sql,
                    re.compile(rf"grant execute on function public\.{nombre}\([^)]*\) to service_role", re.I),
                )
        self.assertNotRegex(sql, re.compile(r"grant [^;]*\bto\b[^;]*\b(anon|authenticated|public)\b", re.I))

    def test_funciones_sin_parametros_no_son_immutable(self):
        # Una funcion immutable sin argumentos se precalcula al planificar: el plan generico que
        # PostgREST cachea por conexion ya no la invoca y el permiso EXECUTE no se vuelve a
        # chequear, asi anon la "ejecuta" tras un llamado de service_role (C-07b, 4.4).
        for cuerpo in _funciones(SCHEMA):
            m = re.match(r"create (?:or replace )?function\s+public\.(\w+)\(\s*\)", cuerpo, re.I)
            if m:
                with self.subTest(funcion=m.group(1)):
                    self.assertNotRegex(cuerpo, re.compile(r"\bimmutable\b", re.I))

    def test_reset_de_pruebas_es_una_funcion_con_search_path_vacio(self):
        funciones = _funciones(RESET)
        self.assertEqual(len(funciones), 1)
        self.assertRegex(funciones[0], re.compile(r"function public\._test_reiniciar\(", re.I))
        self.assertRegex(funciones[0], re.compile(r"set search_path = ''", re.I))
        self.assertRegex(
            _sin_comentarios(RESET),
            re.compile(r"grant execute on function public\._test_reiniciar\(\) to service_role", re.I),
        )
        self.assertNotIn("_test_reiniciar", SCHEMA)  # solo existe en el proyecto de prueba


class ChequeoFinalTest(unittest.TestCase):
    def test_check_de_clave_coincide_con_la_lista_fija(self):
        texto = _tabla(SCHEMA, "orden_chequeo_final")
        m = re.search(r"clave\s+text\s+not null\s+check\s*\(\s*clave in \((.*?)\)\s*\)", texto, re.S | re.I)
        self.assertIsNotNone(m, "falta el CHECK de clave")
        claves = tuple(re.findall(r"'([^']+)'", m.group(1)))
        self.assertEqual(claves, CLAVES_CHEQUEO_FINAL)

    def test_el_chequeo_detecta_una_lista_distinta(self):
        # Triangulacion: el extractor no acepta cualquier cosa (mismo regex sobre otro texto).
        falso = "clave text not null check (clave in ('combustible', 'lavado'))"
        m = re.search(r"clave\s+text\s+not null\s+check\s*\(\s*clave in \((.*?)\)\s*\)", falso, re.S | re.I)
        self.assertNotEqual(tuple(re.findall(r"'([^']+)'", m.group(1))), CLAVES_CHEQUEO_FINAL)


if __name__ == "__main__":
    unittest.main()
