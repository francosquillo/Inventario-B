"""Comportamiento de static/js/formato.js (importes y fechas impresos) con Node.

Spec impresion-ordenes: "Formato de importes impresos" y "Formato de fechas impresas".
Se omite si Node no esta instalado.
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
MODULO = RAIZ / "static" / "js" / "formato.js"
NODE = shutil.which("node")

PUENTE = """
globalThis.window = {};
require(process.argv[1]);
const [funcion, argumentos] = JSON.parse(process.argv[2]);
process.stdout.write(JSON.stringify(window.Formato[funcion](...argumentos)));
"""


def llamar(funcion, *argumentos):
    r = subprocess.run(
        [NODE, "-e", PUENTE, str(MODULO), json.dumps([funcion, list(argumentos)])],
        capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    if r.returncode != 0:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


@unittest.skipUnless(NODE, "Node no esta instalado")
class ImporteTest(unittest.TestCase):
    def test_un_decimal_cuando_los_centavos_terminan_en_cero(self):
        self.assertEqual(llamar("importe", 7380000), "$ 73.800,0")
        self.assertEqual(llamar("importe", 1250050), "$ 12.500,5")

    def test_dos_decimales_en_otro_caso(self):
        self.assertEqual(llamar("importe", 1250055), "$ 12.500,55")
        self.assertEqual(llamar("importe", 5), "$ 0,05")

    def test_cero(self):
        self.assertEqual(llamar("importe", 0), "$ 0,0")

    def test_maximo_sin_perder_centavos(self):
        self.assertEqual(llamar("importe", 99999999999), "$ 999.999.999,99")

    def test_vacio_es_raya(self):
        self.assertEqual(llamar("importe", None), "—")


@unittest.skipUnless(NODE, "Node no esta instalado")
class FechaTest(unittest.TestCase):
    def test_dia_mes_abreviado_y_anio_de_dos_digitos(self):
        self.assertEqual(llamar("fecha", "2026-11-20"), "20-nov-26")
        self.assertEqual(llamar("fecha", "2026-01-05"), "05-ene-26")
        self.assertEqual(llamar("fecha", "2027-09-30"), "30-sep-27")

    def test_los_doce_meses(self):
        meses = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
        for i, mes in enumerate(meses, start=1):
            self.assertEqual(llamar("fecha", "2026-%02d-15" % i), "15-%s-26" % mes)

    def test_vacia_o_nula_es_cadena_vacia(self):
        self.assertEqual(llamar("fecha", None), "")
        self.assertEqual(llamar("fecha", ""), "")


if __name__ == "__main__":
    unittest.main()
