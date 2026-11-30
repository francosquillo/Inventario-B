"""`.env.example` solo lista nombres de variables, nunca valores (regla dura 2, C-07a S1)."""
import re
import unittest
from pathlib import Path

RUTA = Path(__file__).resolve().parent.parent / ".env.example"
NUEVAS = (
    "INVENTARIO_BACKEND", "SUPABASE_URL", "SUPABASE_KEY",
    "SUPABASE_TEST_URL", "SUPABASE_TEST_KEY", "SUPABASE_TEST_ANON_KEY",
)


def _asignaciones(texto):
    """[(numero_de_linea, nombre, valor)] de las lineas `NOMBRE=valor` (no comentarios)."""
    resultado = []
    for n, linea in enumerate(texto.splitlines(), start=1):
        m = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$", linea)
        if m:
            resultado.append((n, m.group(1), m.group(2).strip()))
    return resultado


class EnvExampleTest(unittest.TestCase):
    def test_declara_las_variables_de_supabase(self):
        nombres = {nombre for _, nombre, _ in _asignaciones(RUTA.read_text(encoding="utf-8"))}
        for nombre in NUEVAS:
            with self.subTest(variable=nombre):
                self.assertIn(nombre, nombres)

    def test_ninguna_linea_tiene_valor(self):
        # No se imprime el valor: solo la linea y el nombre.
        con_valor = [
            (n, nombre) for n, nombre, valor in _asignaciones(RUTA.read_text(encoding="utf-8"))
            if valor
        ]
        self.assertEqual(con_valor, [], "lineas de .env.example con valor (numero, variable)")

    def test_el_detector_encuentra_valores(self):
        # Triangulacion del detector: con valor se detecta, vacio y comentario no.
        texto = "# SECRET=x\nA=\nB=algo\n  C = \n"
        self.assertEqual(
            [(n, nombre) for n, nombre, valor in _asignaciones(texto) if valor], [(3, "B")]
        )


if __name__ == "__main__":
    unittest.main()
