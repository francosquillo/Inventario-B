"""Seguridad del soporte de pruebas de Supabase (sin red)."""
import unittest

from tests import supabase_prueba


class VerificarNoEsProduccionTest(unittest.TestCase):
    def test_se_niega_si_la_url_de_prueba_es_la_de_produccion(self):
        with self.assertRaises(RuntimeError) as ctx:
            supabase_prueba.verificar_no_es_produccion(
                "https://mismo.example.invalid", "https://mismo.example.invalid "
            )
        mensaje = str(ctx.exception)
        self.assertIn("SUPABASE_TEST_URL", mensaje)
        self.assertNotIn("mismo.example.invalid", mensaje)  # nunca se muestra el valor

    def test_deja_pasar_urls_distintas_o_sin_produccion(self):
        supabase_prueba.verificar_no_es_produccion("https://prueba.example.invalid", "https://real.example.invalid")
        supabase_prueba.verificar_no_es_produccion("https://prueba.example.invalid", None)
        supabase_prueba.verificar_no_es_produccion("https://prueba.example.invalid", "")


if __name__ == "__main__":
    unittest.main()
