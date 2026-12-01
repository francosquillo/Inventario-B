"""Escaner de secretos sobre los archivos versionados (C-08, D7). Nunca imprime valores."""
import subprocess
import unittest
from pathlib import Path

from tests.escaner_secretos import escanear

RAIZ = Path(__file__).resolve().parent.parent
RELLENO = "abcdefghijklmnopqrstuvwxyz0123456789"


def _armar(*partes):
    """Concatena en tiempo de ejecucion: ningun secreto con formato real queda escrito en el repo."""
    return "".join(partes)


class EscanerTest(unittest.TestCase):
    def assertHallazgo(self, texto, tipo):
        hallazgos = escanear(texto)
        self.assertEqual([t for _, t in hallazgos], [tipo], hallazgos)
        self.assertEqual(hallazgos[0][0], 1)
        valor = texto.split("=", 1)[-1] if "=" in texto else texto
        self.assertNotIn(RELLENO, repr(hallazgos))
        self.assertNotIn(valor.strip(), repr(hallazgos))

    def test_detecta_clave_secreta_y_publicable(self):
        self.assertHallazgo(_armar("x = '", "sb_secret_", RELLENO, "'"), "clave-supabase")
        self.assertHallazgo(_armar("sb_publishable", "_", RELLENO), "clave-supabase")

    def test_detecta_jwt_de_tres_segmentos_largos(self):
        jwt = _armar("ey", "J", RELLENO, ".", "ey", "J", RELLENO, ".", RELLENO)
        self.assertHallazgo("token: " + jwt, "jwt")

    def test_detecta_url_de_proyecto_real(self):
        url = _armar("https://", "abcdefghijklmnopqrst", ".supabase", ".co")
        self.assertHallazgo("URL " + url, "url-supabase")

    def test_detecta_asignaciones_con_valor(self):
        for nombre in ("SECRET_KEY", "SUPABASE_KEY", "SUPABASE_TEST_KEY", "ADMIN_DEFAULT_PASSWORD"):
            with self.subTest(nombre=nombre):
                self.assertHallazgo(_armar(nombre, "=", "algo-raro"), "asignacion-secreta")

    def test_informa_la_linea_correcta(self):
        texto = "uno\ndos\n" + _armar("SECRET_KEY", "=", "valor")
        self.assertEqual(escanear(texto), [(3, "asignacion-secreta")])

    def test_valores_de_ejemplo_no_son_hallazgos(self):
        casos = [
            _armar("sb_secret_", "corto"),
            "cookie = 'eyJ...=.abc.def'",
            "SUPABASE_KEY=",
            "SECRET_KEY=   ",
            "https://ejemplo.supabase.co",
            "# SECRET_KEY=algo",
            "ADMIN_DEFAULT_PASSWORD = os.environ.get(ENV)",
        ]
        for caso in casos:
            with self.subTest(caso=caso):
                self.assertEqual(escanear(caso), [])


class RepositorioLimpioTest(unittest.TestCase):
    def test_los_archivos_versionados_no_tienen_secretos(self):
        try:
            salida = subprocess.run(
                ["git", "ls-files", "-z"], cwd=RAIZ, capture_output=True, check=True
            ).stdout
        except (OSError, subprocess.CalledProcessError) as exc:
            self.skipTest(f"git no disponible ({type(exc).__name__}); en verify un skip es bloqueante")
        hallazgos = []
        for nombre in salida.decode("utf-8").split("\0"):
            ruta = RAIZ / nombre
            if not nombre or not ruta.is_file():
                continue
            try:
                texto = ruta.read_bytes().decode("utf-8")
            except UnicodeDecodeError:
                continue  # binario
            hallazgos += [(nombre, linea, tipo) for linea, tipo in escanear(texto)]
        self.assertEqual(hallazgos, [], "hallazgos (archivo, linea, tipo)")


if __name__ == "__main__":
    unittest.main()
