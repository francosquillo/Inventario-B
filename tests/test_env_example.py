"""`.env.example` solo lista nombres de variables, nunca valores (regla dura 2, C-07a S1)."""
import ast
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RUTA = RAIZ / ".env.example"
CONFIG = RAIZ / "inventario" / "config.py"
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


def _variables_de_config(fuente):
    """Valores de las constantes `ENV_*` asignadas a un literal str (AST: no se importa el modulo)."""
    nombres = set()
    for nodo in ast.walk(ast.parse(fuente)):
        if isinstance(nodo, ast.Assign) and isinstance(nodo.value, ast.Constant) and isinstance(nodo.value.value, str):
            if any(isinstance(t, ast.Name) and t.id.startswith("ENV_") for t in nodo.targets):
                nombres.add(nodo.value.value)
    return nombres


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

    def test_declara_toda_variable_que_lee_la_configuracion(self):
        leidas = _variables_de_config(CONFIG.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(leidas), 7)  # el extractor realmente encuentra las ENV_*
        declaradas = {n for _, n, _ in _asignaciones(RUTA.read_text(encoding="utf-8"))}
        self.assertEqual(sorted(leidas - declaradas), [])

    def test_el_extractor_detecta_una_variable_ausente(self):
        # Triangulacion: una config sintetica con una variable nueva se reporta como faltante.
        fuente = 'ENV_A = "A"\nENV_NUEVA = "VARIABLE_NUEVA"\nOTRA = "no-cuenta"\n'
        self.assertEqual(_variables_de_config(fuente), {"A", "VARIABLE_NUEVA"})
        declaradas = {"A"}
        self.assertEqual(sorted(_variables_de_config(fuente) - declaradas), ["VARIABLE_NUEVA"])


if __name__ == "__main__":
    unittest.main()
