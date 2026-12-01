"""Guardas estaticas del buscador por linea de "Modificar stock" y del lapiz del inventario (C-06k).
No ejecutan JS: fijan la estructura aprobada en los mockups y las reglas de seguridad."""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
STATIC = RAIZ / "static"


def leer(*partes):
    return STATIC.joinpath(*partes).read_text(encoding="utf-8")


def seccion(texto, desde, hasta):
    i = texto.index(desde)
    return texto[i:texto.index(hasta, i)]


class PlantillaBuscadorTest(unittest.TestCase):
    def setUp(self):
        self.html = leer("index.html")
        self.css = leer("css", "app.css")
        self.plantilla = seccion(self.html, 'id="tpl-mline"', "</template>")
        self.cabecera = seccion(self.plantilla, 'class="mline-head"', 'class="mline-body"')

    def test_buscador_entre_filtro_y_producto(self):
        c = self.cabecera
        i_filtro = re.search(r"<select[^>]*data-filtro[\s>]", c).start()
        i_buscar = re.search(r"<input[^>]*data-buscar[\s>]", c).start()
        i_producto = re.search(r"<select[^>]*data-producto[\s>]", c).start()
        self.assertLess(i_filtro, i_buscar)
        self.assertLess(i_buscar, i_producto)

    def test_buscador_es_input_search_sin_autocompletar(self):
        self.assertRegex(self.cabecera, r'<input[^>]*type="search"[^>]*data-buscar|<input[^>]*data-buscar[^>]*type="search"')
        buscador = re.search(r"<input[^>]*data-buscar[^>]*>", self.cabecera).group(0)
        self.assertIn('autocomplete="off"', buscador)
        self.assertIn('placeholder="Código o nombre"', buscador)

    def test_etiqueta_visible_buscar(self):
        self.assertRegex(self.cabecera, r"data-buscar-etiqueta[^>]*>Buscar<")

    def test_sin_innerhtml_en_la_plantilla(self):
        self.assertNotIn("innerHTML", self.plantilla)

    def test_css_area_del_buscador_en_la_cabecera(self):
        self.assertRegex(self.css, r"\.mline-head\s*\{[^}]*grid-template-areas:\s*\"n fil bus quitar\"\s*\". prod prod \.\"")
        self.assertRegex(self.css, r"\.mline-head\s*>\s*\.mh-bus\s*\{[^}]*grid-area:\s*bus")
        self.assertIn('grid-template-areas: "n fil quitar" ". bus bus" ". prod prod"', self.css)

    def test_css_boton_icono_y_celda_de_acciones(self):
        self.assertRegex(self.css, r"\.btn-icon\s*\{[^}]*width:\s*2rem")
        self.assertRegex(self.css, r"\.btn-icon svg\s*\{[^}]*width:\s*1rem")
        self.assertRegex(self.css, r"\.acc \.btn\s*\{[^}]*vertical-align:\s*middle")
        self.assertRegex(self.css, r"td\.acc\s*\{[^}]*white-space:\s*nowrap")


class LogicaBuscadorTest(unittest.TestCase):
    def setUp(self):
        self.js = leer("js", "inventario.js")
        self.llenar = seccion(self.js, "function llenarSelectMod(", "function refrescarSelectsMod")
        self.refrescar = seccion(self.js, "function refrescarSelectsMod(", "function actualizarAyudaMod")
        self.ayuda = seccion(self.js, "function actualizarAyudaMod(", "function renumerarMod")
        self.renumerar = seccion(self.js, "function renumerarMod(", "function nuevaLineaMod")

    def test_llenar_usa_filtrar_con_elegido_en_ambos_grupos(self):
        self.assertIn("Busqueda.filtrarConElegido(productos,", self.llenar)
        self.assertIn("Busqueda.filtrarConElegido(inactivos,", self.llenar)
        self.assertIn("texto", self.llenar.split("{", 1)[0])  # recibe el texto de la linea

    def test_refrescar_pasa_el_texto_de_cada_linea(self):
        self.assertIn("[data-buscar]", self.refrescar)
        self.assertIn("llenarSelectMod(", self.refrescar)

    def test_ayuda_usa_el_mensaje_compartido_y_conserva_la_de_categoria(self):
        self.assertIn("Busqueda.mensajeSinCoincidencias(", self.ayuda)
        self.assertIn("AYUDA_SIN_PRODUCTOS", self.ayuda)
        self.assertIn("[data-buscar]", self.ayuda)

    def test_renumerar_etiqueta_el_buscador(self):
        self.assertIn('"Buscar por código o nombre, línea " + n', self.renumerar)
        self.assertIn('"mod-" + k + "-bus"', self.renumerar)
        self.assertIn("[data-buscar-etiqueta]", self.renumerar)

    def test_listener_input_y_escape_sobre_el_buscador(self):
        handler = seccion(self.js, 'const b = e.target.closest("[data-buscar]")', "});")
        self.assertIn('e.key === "Escape"', handler)
        self.assertIn('b.value !== ""', handler)  # vacio: no se intercepta y ui.js cierra el modal
        self.assertIn("stopPropagation()", handler)
        self.assertIn("preventDefault()", handler)

    def test_leer_lineas_no_lee_el_buscador(self):
        leer_lineas = seccion(self.js, "function leerLineasMod(", "function ocultarGeneralMod")
        self.assertNotIn("data-buscar", leer_lineas)

    def test_sin_comparaciones_de_texto_propias(self):
        modificar = seccion(self.js, "function llenarSelectMod(", "function renumerarMod")
        self.assertNotIn("normalizar(", modificar)
        self.assertNotIn(".indexOf(", modificar)

    def test_sin_innerhtml(self):
        self.assertNotIn("innerHTML", self.js)


class LapizFilaTest(unittest.TestCase):
    def setUp(self):
        self.js = leer("js", "inventario.js")
        self.tabla = seccion(self.js, "function pintarTabla(", "function aplicarBusqueda")

    def test_lapiz_con_nombre_accesible_y_antes_de_eliminar(self):
        t = self.tabla
        self.assertIn('"data-editar": p.codigo', t)
        self.assertIn('"aria-label": "Modificar stock de " + p.nombre', t)
        self.assertIn('title: "Modificar stock"', t)
        self.assertIn("btn-icon", t)
        self.assertLess(t.index("data-editar"), t.index("data-baja"))

    def test_icono_svg_por_createelementns_oculto_a_lectores(self):
        self.assertIn("iconoLapiz()", self.tabla)
        icono = seccion(self.js, "function iconoLapiz(", "function pintarTabla")
        self.assertIn('document.createElementNS(NS, "svg")', icono)
        self.assertIn('const NS = "http://www.w3.org/2000/svg"', icono)
        self.assertIn('["aria-hidden", "true"]', icono)

    def test_eliminar_conserva_su_nombre_accesible(self):
        self.assertIn('"aria-label": "Eliminar " + p.codigo', self.tabla)
        self.assertIn('"data-baja": p.codigo', self.tabla)

    def test_delegacion_del_lapiz_abre_modificar_con_el_codigo(self):
        self.assertRegex(self.js, r'\[data-editar\][\s\S]{0,200}abrirModificar\(')

    def test_boton_general_no_pasa_el_evento(self):
        self.assertIn('$("btn-modificar").addEventListener("click", () => abrirModificar())', self.js)

    def test_abrir_modificar_precarga_y_enfoca_el_valor(self):
        abrir = seccion(self.js, "function abrirModificar(", "function validarModificar")
        self.assertIn("buscarProducto(codigo)", abrir)
        self.assertIn("aplicarProductoMod(", abrir)
        self.assertIn("[data-valor]", abrir)
        self.assertIn(".select()", abrir)

    def test_print_css_oculta_la_columna_de_acciones(self):
        css = leer("css", "print.css")
        self.assertRegex(css, r"td:last-child|th:last-child|\.acc|nth-child")

    def test_sin_innerhtml(self):
        self.assertNotIn("innerHTML", self.js)
