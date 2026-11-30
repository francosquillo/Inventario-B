"""El navegador nunca recibe la URL de Supabase ni claves: nada de eso en `static/` (C-07a, S1)."""
import re
import unittest
from pathlib import Path

from tests.helpers import cliente_de_test, login

STATIC = Path(__file__).resolve().parent.parent / "static"
PROHIBIDO = re.compile(r"supabase|SUPABASE_|sb_|\.supabase\.co", re.IGNORECASE)
EXTENSIONES = {".html", ".js", ".css", ".json", ".svg", ".txt", ".map"}


def _archivos():
    return sorted(p for p in STATIC.rglob("*") if p.is_file() and p.suffix.lower() in EXTENSIONES)


class StaticSinSupabaseTest(unittest.TestCase):
    def test_hay_archivos_que_revisar(self):
        nombres = {p.suffix for p in _archivos()}
        self.assertTrue({".html", ".js"} <= nombres)

    def test_ningun_archivo_de_static_menciona_supabase_ni_claves(self):
        encontrados = []
        for ruta in _archivos():
            texto = ruta.read_text(encoding="utf-8", errors="replace")
            for coincidencia in PROHIBIDO.finditer(texto):
                encontrados.append(f"{ruta.relative_to(STATIC)}: {coincidencia.group(0)!r}")
        self.assertEqual(encontrados, [])

    def test_el_detector_encuentra_lo_prohibido(self):
        for texto in ("https://x.supabase.co", "const k = 'sb_secret_abc'", "SUPABASE_KEY", "createClient('Supabase')"):
            with self.subTest(texto=texto):
                self.assertIsNotNone(PROHIBIDO.search(texto))
        self.assertIsNone(PROHIBIDO.search("inventario y ordenes de trabajo"))

    def test_las_paginas_servidas_tampoco_lo_contienen(self):
        client, _ = cliente_de_test(self.addCleanup)
        self.assertEqual(login(client).status_code, 200)
        for ruta in ("/", "/inventario", "/ordenes", "/reportes"):
            with self.subTest(ruta=ruta):
                respuesta = client.get(ruta, follow_redirects=True)
                self.assertEqual(respuesta.status_code, 200)
                self.assertIsNone(PROHIBIDO.search(respuesta.text))
                self.assertIsNone(PROHIBIDO.search(str(respuesta.headers)))


if __name__ == "__main__":
    unittest.main()
