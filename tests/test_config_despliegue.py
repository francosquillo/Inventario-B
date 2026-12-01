"""Configuracion de despliegue en Vercel (C-08, D5-D7, D12): sin secretos, versiones fijadas, guia."""
import fnmatch
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

from tests.escaner_secretos import escanear

RAIZ = Path(__file__).resolve().parent.parent
VERCEL_JSON = RAIZ / "vercel.json"
VERSIONES_VERCEL = {"3.12", "3.13", "3.14"}


def _vercel():
    return json.loads(VERCEL_JSON.read_text(encoding="utf-8"))


def _excluye(patrones, ruta):
    """`excludeFiles` es un glob con llaves `{a,b}`: se expande y se compara con fnmatch."""
    patrones = patrones.strip()
    if patrones.startswith("{") and patrones.endswith("}"):
        lista = patrones[1:-1].split(",")
    else:
        lista = [patrones]
    return any(fnmatch.fnmatch(ruta, p) for p in lista)


class VercelJsonTest(unittest.TestCase):
    def test_es_json_valido_con_la_funcion_del_entrypoint_y_region_explicita(self):
        config = _vercel()
        self.assertIn("index.py", config["functions"])
        self.assertTrue((RAIZ / "index.py").is_file())
        self.assertEqual(config["regions"], ["iad1"])

    def test_sin_variables_ni_build_ni_rewrites(self):
        config = _vercel()
        for clave in ("env", "build", "rewrites"):
            with self.subTest(clave=clave):
                self.assertNotIn(clave, config)

    def test_sin_valores_sensibles(self):
        texto = VERCEL_JSON.read_text(encoding="utf-8")
        for marca in ("supabase.co", "sb_secret_", "eyJ"):
            with self.subTest(marca=marca):
                self.assertNotIn(marca, texto)
        self.assertEqual(escanear(texto), [])

    def test_las_exclusiones_sacan_tests_y_planificacion_pero_no_la_app(self):
        excluir = _vercel()["functions"]["index.py"]["excludeFiles"]
        for ruta in ("tests/test_api_app.py", "openspec/config.yaml", "knowledge-base/README.md", "README.md"):
            with self.subTest(excluida=ruta):
                self.assertTrue(_excluye(excluir, ruta))
        for ruta in ("static/js/login.js", "static/index.html", "inventario/api/app.py", "index.py"):
            with self.subTest(conservada=ruta):
                self.assertFalse(_excluye(excluir, ruta))


class VersionesTest(unittest.TestCase):
    def test_python_version_soportada_y_igual_a_la_de_la_suite(self):
        version = (RAIZ / ".python-version").read_text(encoding="utf-8").strip()
        self.assertIn(version, VERSIONES_VERCEL)
        self.assertEqual(version, f"{sys.version_info.major}.{sys.version_info.minor}")

    @staticmethod
    def _paquetes(nombre):
        lineas = (RAIZ / nombre).read_text(encoding="utf-8").splitlines()
        return [l.strip() for l in lineas if l.strip() and not l.strip().startswith(("#", "-"))]

    def test_requirements_de_produccion_fijados_y_sin_httpx(self):
        paquetes = self._paquetes("requirements.txt")
        for linea in paquetes:
            with self.subTest(linea=linea):
                self.assertRegex(linea, r"^[A-Za-z0-9_.\-]+==\d")
        nombres = {re.split(r"==", l)[0].lower() for l in paquetes}
        for requerido in ("fastapi", "supabase", "itsdangerous", "python-dotenv"):
            self.assertIn(requerido, nombres)
        self.assertNotIn("httpx", nombres)

    def test_requirements_dev_incluye_produccion_y_httpx_fijado(self):
        texto = (RAIZ / "requirements-dev.txt").read_text(encoding="utf-8")
        self.assertIn("-r requirements.txt", texto)
        self.assertRegex(texto, r"(?m)^httpx==\d")


class GitignoreTest(unittest.TestCase):
    def _ignorado(self, ruta):
        try:
            r = subprocess.run(["git", "check-ignore", "-q", ruta], cwd=RAIZ)
        except OSError:
            self.skipTest("git no disponible; en verify un skip es bloqueante")
        return r.returncode == 0

    def test_archivos_locales_sensibles_ignorados(self):
        for ruta in (
            ".env", ".env.local", "dev-local.bak-6.db", ".vercel/project.json",
            ".engram/chunks/x.jsonl.gz",
        ):
            with self.subTest(ruta=ruta):
                self.assertTrue(self._ignorado(ruta))

    def test_la_plantilla_no_esta_ignorada(self):
        self.assertFalse(self._ignorado(".env.example"))


class GuiaDeDespliegueTest(unittest.TestCase):
    def setUp(self):
        texto = (RAIZ / "README.md").read_text(encoding="utf-8")
        self.assertIn("## Desplegar en Vercel", texto)
        resto = texto.split("## Desplegar en Vercel", 1)[1]
        self.guia = re.split(r"\n## ", resto, maxsplit=1)[0]

    def test_nombra_las_variables(self):
        for nombre in ("INVENTARIO_BACKEND", "SECRET_KEY", "SUPABASE_URL", "SUPABASE_KEY"):
            with self.subTest(nombre=nombre):
                self.assertIn(nombre, self.guia)

    def test_dice_que_no_se_siembra_el_admin(self):
        self.assertIn("ADMIN_DEFAULT_PASSWORD", self.guia)
        self.assertRegex(self.guia, r"(?i)no se siembra")

    def test_dice_que_el_repo_es_publico_y_no_recomienda_privado(self):
        self.assertRegex(self.guia, r"(?i)repositorio es p[uú]blico")
        self.assertNotRegex(self.guia, r"(?i)privado\s+recomendado|recomend\w+\s+(?:un\s+)?(?:repo\w*\s+)?privado")

    def test_cubre_region_rotacion_y_vuelta_atras(self):
        for tema in ("iad1", "Instant Rollback", "rotaci", "Sensitive"):
            with self.subTest(tema=tema):
                self.assertIn(tema.lower(), self.guia.lower())

    def test_sin_secretos(self):
        self.assertEqual(escanear(self.guia), [])


if __name__ == "__main__":
    unittest.main()
