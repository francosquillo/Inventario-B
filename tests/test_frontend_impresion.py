"""Guardas estaticas de C-06j (impresion): estilo comun static/css/print.css, encabezado comun,
inventario agrupado por categoria, fechas DD-mmm-AA y hoja de una orden. No ejecutan JS: fijan
estructura y reglas de seguridad sobre los archivos de static/ (specs impresion-ordenes, exportacion-pdf
e interfaz-web de paso-5j-impresion-ordenes)."""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
STATIC = RAIZ / "static"


def leer(*partes):
    return (STATIC.joinpath(*partes)).read_text(encoding="utf-8")


def sin_comentarios_css(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def bloques_print(css):
    """Texto de todos los bloques `@media print { ... }` (llaves balanceadas)."""
    salida, i = [], 0
    while True:
        i = css.find("@media print", i)
        if i == -1:
            return " ".join(salida)
        j = css.index("{", i)
        nivel, k = 1, j + 1
        while nivel:
            nivel += {"{": 1, "}": -1}.get(css[k], 0)
            k += 1
        salida.append(css[j:k])
        i = k


class PrintCssTest(unittest.TestCase):
    """Spec exportacion-pdf: Hoja de impresion clara (mismo estilo en todos los documentos)."""

    def setUp(self):
        self.css = leer("css", "print.css")

    def test_existe_y_las_tres_paginas_lo_cargan_despues_de_app_css(self):
        for nombre in ("index.html", "ordenes.html", "reportes.html"):
            with self.subTest(pagina=nombre):
                html = leer(nombre)
                self.assertIn("/static/css/print.css", html)
                self.assertLess(html.index("/static/css/app.css"), html.index("/static/css/print.css"))

    def test_hoja_a4_y_colores_exactos(self):
        self.assertRegex(self.css, r"@page\s*\{[^}]*size\s*:\s*A4")
        self.assertIn("print-color-adjust: exact", self.css)

    def test_encabezado_de_columnas_gris_en_mayusculas_y_negrita(self):
        self.assertRegex(self.css, r"th\s*\{[^}]*text-transform\s*:\s*uppercase")
        self.assertRegex(self.css, r"th\s*\{[^}]*font-weight\s*:\s*(?:800|700|bold)")
        self.assertRegex(self.css, r"th\s*\{[^}]*background\s*:\s*#e6e6e6")

    def test_encabezado_repetido_y_filas_sin_partir(self):
        self.assertRegex(self.css, r"thead\s*\{\s*display\s*:\s*table-header-group")
        self.assertIn("break-inside: avoid", self.css)

    def test_hoja_sin_recorte_a_la_derecha(self):
        self.assertIn("max-width: 186mm", self.css)
        self.assertIn("table-layout: fixed", self.css)

    def test_encabezado_comun_con_marca_titulo_y_meta(self):
        for clase in ("#print-head", ".ph-brand", ".ph-title", ".ph-meta"):
            with self.subTest(clase=clase):
                self.assertIn(clase, self.css)

    def test_las_reglas_de_impresion_de_c06c_ya_no_estan_en_app_css(self):
        app = sin_comentarios_css(leer("css", "app.css"))
        self.assertNotIn("#print-head", app)
        self.assertNotIn("table-header-group", app)
        self.assertNotIn("@page", app)
        self.assertIn(".print-only", app)  # en pantalla lo solo-papel sigue oculto


class EncabezadoComunTest(unittest.TestCase):
    """Spec exportacion-pdf: Encabezado del documento exportado ("Inventario" + titulo + linea)."""

    def setUp(self):
        self.js = leer("js", "exportar.js")
        self.cuerpo = self.js[self.js.index("function llenarEncabezado"):self.js.index("function imprimir")]

    def test_agrega_la_linea_inventario_antes_del_titulo(self):
        self.assertIn('"Inventario"', self.cuerpo)
        self.assertIn("ph-brand", self.cuerpo)
        self.assertLess(self.cuerpo.index("ph-brand"), self.cuerpo.index('createElement("h1")'))

    def test_solo_textcontent_y_createelement(self):
        self.assertNotIn("innerHTML", self.js)
        self.assertIn("createElement", self.cuerpo)
        self.assertIn("textContent", self.cuerpo)


class InventarioPapelTest(unittest.TestCase):
    """Spec interfaz-web: Exportar el inventario a PDF (agrupado por categoria, D11)."""

    def setUp(self):
        self.html = leer("index.html")
        self.js = leer("js", "inventario.js")
        self.css = leer("css", "print.css")
        self.exportar = self.js[self.js.index("function exportarInventario"):]
        self.exportar = self.exportar[:self.exportar.index("function etiquetaProducto")]

    def test_tabla_de_papel_solo_para_impresion(self):
        self.assertRegex(self.html, r'id="inv-papel"[^>]*class="[^"]*print-only|class="[^"]*print-only[^"]*"[^>]*id="inv-papel"')

    def test_se_arma_con_lo_visible_agrupado_y_solo_con_texto(self):
        self.assertRegex(self.exportar, r"Busqueda\.agruparPorCategoria\(\s*Busqueda\.filtrar\(")
        for fragmento in ("inv-papel", "colspan", "textContent|UI.el", "Código", "Nombre", "Stock"):
            with self.subTest(fragmento=fragmento):
                self.assertRegex(self.js, fragmento)
        self.assertNotIn("innerHTML", self.js)

    def test_sin_stock_se_sigue_marcando_con_texto(self):
        self.assertIn("(sin stock)", self.js)

    def test_se_vacia_al_restaurar(self):
        self.assertRegex(self.exportar, r"alRestaurar\s*:")
        self.assertIn("inv-papel", self.exportar[self.exportar.index("alRestaurar"):])

    def test_en_modo_inventario_solo_se_imprime_la_tabla_de_papel(self):
        self.assertIn('body[data-exportando="inventario"]', self.css)
        self.assertIn("#inv-papel", self.css)


class FechasImpresasTest(unittest.TestCase):
    """Spec impresion-ordenes: Formato de fechas impresas (DD-mmm-AA) en los encabezados."""

    def test_inventario_formatea_la_fecha_del_encabezado(self):
        js = leer("js", "inventario.js")
        self.assertIn("Formato.fecha(Exportar.fecha(", js)
        html = leer("index.html")
        self.assertLess(html.index("/static/js/formato.js"), html.index("/static/js/inventario.js"))

    def test_reporte_formatea_desde_y_hasta_solo_en_el_documento(self):
        js = leer("js", "reportes.js")
        exportar = js[js.index("function exportar()"):]
        exportar = exportar[:exportar.index("function cargarProductos")]
        self.assertIn("Formato.fecha(ultimo.desde)", exportar)
        self.assertIn("Formato.fecha(ultimo.hasta)", exportar)
        # el nombre de archivo sigue con AAAA-MM-DD
        self.assertRegex(exportar, r"nombreArchivo\(ultimo\.desde,\s*ultimo\.hasta")
        html = leer("reportes.html")
        self.assertLess(html.index("/static/js/formato.js"), html.index("/static/js/reportes.js"))


class HojaDeUnaOrdenTest(unittest.TestCase):
    """Spec impresion-ordenes: hoja de una orden en /ordenes."""

    def setUp(self):
        self.html = leer("ordenes.html")
        self.js = leer("js", "ordenes.js")
        self.hoja = leer("js", "hoja-orden.js")
        self.css = leer("css", "print.css")

    def test_contenedor_solo_papel_y_scripts_en_orden(self):
        self.assertRegex(self.html, r'<div id="hoja-orden" class="print-only" aria-hidden="true">\s*</div>')
        for modulo in ("formato.js", "hoja-orden.js"):
            with self.subTest(modulo=modulo):
                self.assertLess(self.html.index("/static/js/" + modulo), self.html.index("/static/js/ordenes.js"))
        self.assertLess(self.html.index("/static/js/formato.js"), self.html.index("/static/js/hoja-orden.js"))

    def test_pintar_solo_con_createelement_y_textcontent(self):
        for prohibido in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
            self.assertNotIn(prohibido, self.hoja)
        self.assertIn("createElement", self.hoja)
        self.assertIn("textContent", self.hoja)

    def test_tabla_de_siete_columnas_con_thead_y_rowspan(self):
        self.assertIn('el("thead")', self.hoja)
        self.assertIn("rowspan", self.hoja)
        for encabezado in ("N°", "Descripción / tareas", "SI/NO", "Precio", "Cant.", "Código"):
            with self.subTest(encabezado=encabezado):
                self.assertIn('"%s"' % encabezado, self.hoja)
        for col in ("col-n", "col-sino", "col-srv", "col-cant", "col-ins", "col-cod"):
            self.assertIn('"%s"' % col, self.hoja)

    def test_boton_y_cableado_de_exportar_orden(self):
        for fragmento in ('"Exportar PDF"', "data-exportar-orden", '"Exportar PDF de la orden " + o.numero'):
            with self.subTest(fragmento=fragmento):
                self.assertIn(fragmento, self.js)
        cuerpo = self.js[self.js.index("function exportarOrden"):]
        cuerpo = cuerpo[:cuerpo.index("// ----")]
        for fragmento in ("HojaOrden.armar(o)", "HojaOrden.pintar(", 'modo: "hoja-orden"',
                          'base: "orden-" + o.numero', "alRestaurar", 'titulo: "ORDEN DE SERVICIO"',
                          '"Orden N°: " + o.numero'):
            with self.subTest(fragmento=fragmento):
                self.assertIn(fragmento, cuerpo)
        self.assertNotIn("fetch", cuerpo)
        self.assertNotIn("Api.", cuerpo)
        self.assertIn('$("hoja-orden")', cuerpo)

    def test_en_modo_hoja_orden_solo_se_ve_la_hoja(self):
        self.assertIn('body[data-exportando="hoja-orden"]', self.css)
        self.assertIn("#hoja-orden", self.css)


class RetiroDeLaHojaAnteriorTest(unittest.TestCase):
    """C-06j D2: la tarjeta reordenada para papel (C-06c/C-06f..C-06i) se retira; la pantalla no cambia."""

    def test_ordenes_js_sin_codigo_de_la_hoja_anterior(self):
        js = leer("js", "ordenes.js")
        for retirado in ("chequeoParaPapel", "lbl-print", "chk-print", "data-exportar\"", "[✓]", "No se hizo"):
            with self.subTest(retirado=retirado):
                self.assertNotIn(retirado, js)

    def test_app_css_sin_reglas_de_impresion_de_la_tarjeta(self):
        app = sin_comentarios_css(leer("css", "app.css"))
        for retirado in (".chk-print", ".lbl-print", 'data-exportando="orden"'):
            with self.subTest(retirado=retirado):
                self.assertNotIn(retirado, app)
        impresion = bloques_print(app)
        for retirado in (".chips", ".ord-datos", ".ord-foot"):
            with self.subTest(retirado=retirado):
                self.assertNotIn(retirado, impresion)

    def test_la_pantalla_de_ordenes_conserva_sus_piezas(self):
        js = leer("js", "ordenes.js")
        for pieza in ("ord-datos", "ord-foot", "chips-chk", "Chequeo final:", "Servicios adicionales:", "resumenOrden"):
            with self.subTest(pieza=pieza):
                self.assertIn(pieza, js)


if __name__ == "__main__":
    unittest.main()
