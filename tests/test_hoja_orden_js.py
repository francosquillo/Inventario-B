"""Comportamiento de static/js/hoja-orden.js (modelo de la hoja de una orden) con Node.

Spec impresion-ordenes: cabecera y datos, servicio general e insumos, servicios adicionales, chequeo final,
totales y leyendas. Se omite si Node no esta instalado.
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
JS = RAIZ / "static" / "js"
NODE = shutil.which("node")

PUENTE = """
globalThis.window = {};
for (const f of process.argv.slice(1, 5)) require(f);
const [funcion, argumentos] = JSON.parse(process.argv[5]);
const r = funcion === "LEYENDAS" ? window.HojaOrden.LEYENDAS : window.HojaOrden[funcion](...argumentos);
process.stdout.write(JSON.stringify(r));
"""

LEYENDAS = [
    "PRECIOS DE INSUMOS IVA INCLUIDO",
    "PRECIOS DE MANO DE OBRA IVA INCLUIDO",
    "**** Repuesto filtro RAMA: se cotiza en base a la presunción que tiene este tipo de repuesto externo. "
    "En caso de tener otro filtro se re cotizara o en caso de no tener no se cobra. En el caso que la "
    "embarcación no posea filtro externo, se recomienda su instalación (No Incluida en este presupuesto).",
    "**** Los filtros de combustible serán reemplazados según el chequeo del técnico. En caso de no ser "
    "necesario, se descuenta el valor del insumo del presupuesto. NO alterando el valor del svs.",
    "**** El aceite de Pata se controla y el técnico evalúa la necesidad del cambio o no.",
]


def llamar(funcion, *argumentos):
    archivos = [str(JS / n) for n in ("precios.js", "chequeo-final.js", "formato.js", "hoja-orden.js")]
    r = subprocess.run(
        [NODE, "-e", PUENTE, *archivos, json.dumps([funcion, list(argumentos)])],
        capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    if r.returncode != 0:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


def orden(**cambios):
    base = {
        "numero": "OT-0041", "fecha": "2026-11-15", "usuario": "admin",
        "cliente": None, "celular": None, "casco": None, "motor": None, "trailer": None,
        "fecha_ingreso": None, "fecha_egreso": None,
        "componentes": [], "servicio": None, "procesos": [], "chequeo_final": [],
        "subtotal_servicios": 0, "subtotal_items": 0, "total": 0,
    }
    base.update(cambios)
    return base


def comp(codigo, nombre, cantidad, precio=None):
    return {"codigo": codigo, "nombre": nombre, "cantidad": cantidad, "precio": precio}


def filas(modelo, tipo=None):
    return [f for f in modelo["filas"] if tipo is None or f["tipo"] == tipo]


def seccion(modelo, titulo):
    """Filas que siguen a la fila-seccion `titulo` hasta la siguiente seccion/subtotal/total."""
    salida, dentro = [], False
    for f in modelo["filas"]:
        if f["tipo"] == "seccion":
            dentro = f["descripcion"] == titulo
            continue
        if f["tipo"] in ("subtotal", "total"):
            dentro = False
        if dentro:
            salida.append(f)
    return salida


@unittest.skipUnless(NODE, "Node no esta instalado")
class CabeceraYDatosTest(unittest.TestCase):
    def test_orden_con_todos_los_datos(self):
        m = llamar("armar", orden(
            numero="OT-0043", fecha="2026-11-20", cliente="UBEIRA, Fernando", celular="11 5555-1234",
            casco="SAFARI 550", motor="Mercury 60", trailer="Tráiler 1 eje",
            fecha_ingreso="2026-11-20", fecha_egreso="2026-11-29"))
        self.assertEqual(m["numero"], "OT-0043")
        self.assertEqual(m["datos"]["izq"], [
            ["Cliente", "UBEIRA, Fernando"], ["Celular", "11 5555-1234"], ["Casco", "SAFARI 550"],
            ["Motor", "Mercury 60"], ["Tráiler", "Tráiler 1 eje"]])
        self.assertEqual(m["datos"]["der"], [
            ["Fecha", "20-nov-26"], ["Ingreso", "20-nov-26"], ["Egreso", "29-nov-26"]])

    def test_orden_sin_datos_deja_las_etiquetas_con_valor_vacio_y_sin_usuario(self):
        m = llamar("armar", orden())
        self.assertEqual(m["datos"]["izq"], [
            ["Cliente", ""], ["Celular", ""], ["Casco", ""], ["Motor", ""], ["Tráiler", ""]])
        self.assertEqual(m["datos"]["der"], [["Fecha", "15-nov-26"], ["Ingreso", ""], ["Egreso", ""]])
        self.assertNotIn("admin", json.dumps(m))


@unittest.skipUnless(NODE, "Node no esta instalado")
class ServicioEInsumosTest(unittest.TestCase):
    def setUp(self):
        self.m = llamar("armar", orden(
            servicio={"nombre": "Servicio 20 hs", "chequeos": ["Inspección motor", "Cambio de aceite"], "precio": 29250000},
            componentes=[comp("9013", "Aceite Motor x Galón", 1, 7380000), comp("B-02", "Filtro", 2)],
            subtotal_items=7380000))

    def test_servicio_con_chequeos_numerados_y_un_solo_precio(self):
        self.assertEqual(filas(self.m)[0]["descripcion"], "SERVICIO: Servicio 20 hs")
        self.assertEqual(filas(self.m)[0]["tipo"], "seccion")
        chequeos = seccion(self.m, "SERVICIO: Servicio 20 hs")
        self.assertEqual([(f["n"], f["descripcion"]) for f in chequeos], [(1, "Inspección motor"), (2, "Cambio de aceite")])
        self.assertEqual(chequeos[0]["servicio"], "$ 292.500,0")
        self.assertEqual(chequeos[0]["span"], 2)
        self.assertIsNone(chequeos[1]["servicio"])  # cubierta por el rowspan
        self.assertEqual([f["sino"] for f in chequeos], ["", ""])

    def test_insumos_con_nombre_cantidad_importe_y_codigo(self):
        insumos = seccion(self.m, "INSUMOS")
        self.assertEqual(
            [(f["n"], f["descripcion"], f["cantidad"], f["insumo"], f["codigo"]) for f in insumos],
            [(1, "Aceite Motor x Galón", "1", "$ 73.800,0", "9013"), (2, "Filtro", "2", "—", "B-02")])

    def test_subtotal_servicio_basico(self):
        sub = filas(self.m, "subtotal")[0]
        self.assertEqual((sub["descripcion"], sub["servicio"], sub["insumo"]),
                         ("SUBTOTAL SERVICIO BÁSICO", "$ 292.500,0", "$ 73.800,0"))

    def test_orden_sin_servicio_no_tiene_fila_servicio(self):
        m = llamar("armar", orden(componentes=[comp("A-01", "Tornillo", 2, 1200000)], subtotal_items=1200000))
        self.assertFalse([f for f in m["filas"] if f["descripcion"].startswith("SERVICIO:")])
        sub = filas(m, "subtotal")[0]
        self.assertEqual((sub["servicio"], sub["insumo"]), ("—", "$ 12.000,0"))
        self.assertEqual(seccion(m, "INSUMOS")[0]["insumo"], "$ 12.000,0")

    def test_componente_dado_de_baja_sigue_en_la_hoja(self):
        m = llamar("armar", orden(componentes=[comp("C-99", "Pieza vieja", 3)]))
        self.assertEqual(seccion(m, "INSUMOS")[0]["codigo"], "C-99")
        self.assertEqual(seccion(m, "INSUMOS")[0]["cantidad"], "3")


@unittest.skipUnless(NODE, "Node no esta instalado")
class AdicionalesTest(unittest.TestCase):
    def test_adicionales_en_orden_con_precio_o_raya(self):
        m = llamar("armar", orden(procesos=[
            {"nombre": "Cambio preventivo del rotor", "personalizado": False, "precio": 1500000},
            {"nombre": "Pulido", "personalizado": True, "precio": None}]))
        adic = seccion(m, "SERVICIOS ADICIONALES")
        self.assertEqual([(f["n"], f["descripcion"], f["servicio"]) for f in adic],
                         [(1, "Cambio preventivo del rotor", "$ 15.000,0"), (2, "Pulido", "—")])

    def test_sin_procesos_no_hay_seccion(self):
        m = llamar("armar", orden())
        self.assertFalse([f for f in filas(m, "seccion") if f["descripcion"] == "SERVICIOS ADICIONALES"])


@unittest.skipUnless(NODE, "Node no esta instalado")
class ChequeoFinalTest(unittest.TestCase):
    def test_chequeo_parcial_siempre_seis_filas_con_si_no(self):
        m = llamar("armar", orden(chequeo_final=[
            {"clave": "limpieza-de-cortesia", "nombre": "Limpieza de cortesía", "precio": 15000000},
            {"clave": "entrega", "nombre": "Entrega", "precio": None}]))
        chk = seccion(m, "CHEQUEO FINAL")
        self.assertEqual(
            [(f["n"], f["descripcion"], f["sino"], f["servicio"]) for f in chk],
            [(1, "Combustible", "NO", ""), (2, "Puesta en marcha", "NO", ""),
             (3, "Check-list y verificación final", "NO", ""), (4, "Prueba en el lago", "NO", ""),
             (5, "Limpieza de cortesía", "SI", "$ 150.000,0"), (6, "Entrega", "SI", "—")])
        self.assertEqual([f["codigo"] for f in chk], [""] * 6)

    def test_orden_sin_chequeo_lista_seis_no(self):
        chk = seccion(llamar("armar", orden()), "CHEQUEO FINAL")
        self.assertEqual([f["sino"] for f in chk], ["NO"] * 6)
        self.assertEqual([f["servicio"] for f in chk], [""] * 6)

    def test_sin_marcas_antiguas(self):
        texto = json.dumps(llamar("armar", orden(chequeo_final=[
            {"clave": "combustible", "nombre": "Combustible", "precio": None}])), ensure_ascii=False)
        for viejo in ("[✓]", "Hecho", "No se hizo"):
            self.assertNotIn(viejo, texto)

    def test_columna_si_no_vacia_fuera_del_chequeo(self):
        m = llamar("armar", orden(componentes=[comp("A-01", "T", 1)], procesos=[
            {"nombre": "P", "personalizado": False, "precio": None}]))
        for titulo in ("INSUMOS", "SERVICIOS ADICIONALES"):
            self.assertEqual([f["sino"] for f in seccion(m, titulo)], [""])


@unittest.skipUnless(NODE, "Node no esta instalado")
class TotalesYLeyendasTest(unittest.TestCase):
    def test_totales_de_la_api_sin_recalcular(self):
        m = llamar("armar", orden(
            subtotal_servicios=45750000, subtotal_items=7380000, total=99999999,
            componentes=[comp("A-01", "T", 1, 100)]))
        sub = [f for f in filas(m, "subtotal") if f["descripcion"] == "SUBTOTAL"][0]
        self.assertEqual((sub["servicio"], sub["insumo"]), ("$ 457.500,0", "$ 73.800,0"))
        tot = filas(m, "total")[0]
        self.assertEqual((tot["descripcion"], tot["insumo"]), ("TOTAL", "$ 999.999,99"))
        self.assertEqual([f["tipo"] for f in m["filas"]][-2:], ["subtotal", "total"])

    def test_orden_sin_precios_muestra_ceros(self):
        m = llamar("armar", orden())
        sub = [f for f in filas(m, "subtotal") if f["descripcion"] == "SUBTOTAL"][0]
        self.assertEqual((sub["servicio"], sub["insumo"]), ("$ 0,0", "$ 0,0"))
        self.assertEqual(filas(m, "total")[0]["insumo"], "$ 0,0")

    def test_leyendas_textuales(self):
        self.assertEqual(llamar("LEYENDAS"), LEYENDAS)


if __name__ == "__main__":
    unittest.main()
