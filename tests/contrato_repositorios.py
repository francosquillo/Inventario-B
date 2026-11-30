"""Contrato compartido de los repositorios (C-07a, D7).

Cada clase es un mixin con los escenarios observables de un contrato. NO es un `test_*.py`, asi que
no se descubre sola: `test_contrato_sqlite.py` la corre contra SQLite `:memory:` y
`test_contrato_supabase.py` contra el proyecto Supabase de prueba. Los dos backends tienen que dar
los mismos resultados (datos, orden, errores). Solo se usan los repositorios (sin SQL propio).
"""
from datetime import date, datetime, timedelta, timezone

from inventario.domain.chequeo_final import CLAVES_CHEQUEO_FINAL, NOMBRES_CHEQUEO_FINAL
from inventario.domain.entities import (
    AjusteStock,
    Categoria,
    ChequeoFinal,
    DatosOrden,
    Faltante,
    LineaModificacion,
    Movimiento,
    Proceso,
    ProcesoOrden,
    ProductoEnOrdenes,
    ProductoUsado,
    Reintegro,
    ServicioGeneral,
    ServicioOrden,
)
from inventario.domain.errors import (
    CategoriaDuplicada,
    CategoriaEnUso,
    CategoriaNoEncontrada,
    DatosInvalidos,
    NombreRequerido,
    OrdenDuplicada,
    OrdenNoEncontrada,
    ProcesoDuplicado,
    ProcesoNoEncontrado,
    ProductoDuplicado,
    ProductoNoEncontrado,
    ProductosInexistentes,
    ProductosNoEncontrados,
    ServicioGeneralDuplicado,
    ServicioGeneralNoEncontrado,
    StockInsuficiente,
    StockInsuficienteOrden,
)
from inventario.domain.tiempo import ZONA_AR

AHORA = datetime(2026, 11, 30, 10, 0, 0, tzinfo=ZONA_AR)
HOY = date(2026, 11, 30)


class ContratoBase:
    """Subclases (con `unittest.TestCase`) aportan `crear_repositorios()` -> `Repositorios`."""

    def crear_repositorios(self):
        raise NotImplementedError

    def setUp(self):
        self.repos = self.crear_repositorios()
        self.usuario = self.repos.usuarios.crear("operario", "hash", "salt")

    def alta(self, codigo, nombre=None, stock=0, categoria=None):
        return self.repos.stock.dar_de_alta(
            codigo, nombre or f"Producto {codigo}", stock, self.usuario.id, AHORA, categoria
        ).producto

    def stock_de(self, codigo):
        productos = self.repos.productos.listar_activos() + self.repos.productos.listar_inactivos()
        return {p.codigo: p.stock for p in productos}[codigo]

    def stocks(self):
        productos = self.repos.productos.listar_activos() + self.repos.productos.listar_inactivos()
        return {p.codigo: p.stock for p in productos}

    def orden(self, numero="OT-1", fecha=HOY, items=(("P-1", 2, None),), **kwargs):
        return self.repos.ordenes.crear(
            numero, fecha, list(items), self.usuario.id, AHORA, **kwargs
        )

    def editar(self, numero="OT-1", fecha=HOY, items=(("P-1", 2, None),), procesos=(),
               servicio=None, datos=DatosOrden(), chequeo_final=(), conservar_servicio=False):
        return self.repos.ordenes.editar(
            numero, fecha, list(items), procesos, servicio, datos, chequeo_final,
            conservar_servicio,
        )


# --- Usuarios ---------------------------------------------------------------------------
class UsuarioContrato(ContratoBase):
    def test_crear_y_obtener_por_username_y_por_id(self):
        creado = self.repos.usuarios.crear("maria", "hash-1", "salt-1")
        self.assertEqual((creado.username, creado.password_hash, creado.salt), ("maria", "hash-1", "salt-1"))
        self.assertEqual(self.repos.usuarios.obtener_por_username("maria"), creado)
        self.assertEqual(self.repos.usuarios.obtener_por_id(creado.id), creado)

    def test_inexistente_devuelve_none(self):
        self.assertIsNone(self.repos.usuarios.obtener_por_username("nadie"))
        self.assertIsNone(self.repos.usuarios.obtener_por_id(987654))

    def test_ids_distintos_y_username_exacto(self):
        a = self.repos.usuarios.crear("ana", "h", "s")
        b = self.repos.usuarios.crear("Ana", "h", "s")
        self.assertNotEqual(a.id, b.id)
        self.assertEqual(self.repos.usuarios.obtener_por_username("Ana"), b)


# --- Categorias -------------------------------------------------------------------------
class CategoriaContrato(ContratoBase):
    def test_catalogo_sembrado_ordenado_por_nombre(self):
        self.assertEqual(
            self.repos.categorias.listar(),
            [Categoria("aceite", "Aceite"), Categoria("filtro", "Filtro"), Categoria("motor", "Motor")],
        )

    def test_orden_ignora_mayusculas_ascii_y_deja_los_acentuados_al_final(self):
        # La columna `nombre` ordena con COLLATE NOCASE en SQLite (solo pliega A-Z ASCII).
        for clave, nombre in (("zinc", "Zinc"), ("bujias", "Bujías"), ("nandu", "ñandú"), ("a2", "aceite2")):
            self.repos.categorias.crear(clave, nombre)
        nombres = [c.nombre for c in self.repos.categorias.listar()]
        self.assertEqual(nombres, ["Aceite", "aceite2", "Bujías", "Filtro", "Motor", "Zinc", "ñandú"])

    def test_crear_y_obtener(self):
        self.assertEqual(self.repos.categorias.crear("bujias", "Bujías"), Categoria("bujias", "Bujías"))
        self.assertEqual(self.repos.categorias.obtener("bujias"), Categoria("bujias", "Bujías"))
        self.assertIsNone(self.repos.categorias.obtener("no-existe"))

    def test_duplicada_por_clave_o_por_nombre_sin_distinguir_mayusculas(self):
        with self.assertRaises(CategoriaDuplicada) as c:
            self.repos.categorias.crear("motor", "Otro nombre")
        self.assertEqual((c.exception.campo, c.exception.valor), ("clave", "motor"))
        with self.assertRaises(CategoriaDuplicada) as c:
            self.repos.categorias.crear("otra-clave", "motor")
        self.assertEqual((c.exception.campo, c.exception.valor), ("nombre", "motor"))
        self.assertEqual(len(self.repos.categorias.listar()), 3)

    def test_renombrar(self):
        self.assertEqual(self.repos.categorias.renombrar("motor", "Motores"), Categoria("motor", "Motores"))
        self.assertEqual(self.repos.categorias.obtener("motor").nombre, "Motores")

    def test_renombrar_a_nombre_existente_o_inexistente(self):
        with self.assertRaises(CategoriaDuplicada) as c:
            self.repos.categorias.renombrar("motor", "aceite")
        self.assertEqual((c.exception.campo, c.exception.valor), ("nombre", "aceite"))
        self.assertEqual(self.repos.categorias.obtener("motor").nombre, "Motor")
        with self.assertRaises(CategoriaNoEncontrada) as c:
            self.repos.categorias.renombrar("fantasma", "X")
        self.assertEqual(c.exception.clave, "fantasma")

    def test_borrar_devuelve_la_categoria(self):
        self.assertEqual(self.repos.categorias.borrar("filtro"), Categoria("filtro", "Filtro"))
        self.assertIsNone(self.repos.categorias.obtener("filtro"))

    def test_borrar_inexistente(self):
        with self.assertRaises(CategoriaNoEncontrada):
            self.repos.categorias.borrar("fantasma")

    def test_borrar_en_uso_cuenta_activos_e_inactivos(self):
        self.alta("P-1", stock=1, categoria="motor")
        self.alta("P-2", stock=1, categoria="motor")
        self.repos.productos.dar_de_baja("P-2")
        with self.assertRaises(CategoriaEnUso) as c:
            self.repos.categorias.borrar("motor")
        self.assertEqual((c.exception.clave, c.exception.cantidad), ("motor", 2))
        self.assertIsNotNone(self.repos.categorias.obtener("motor"))


# --- Procesos ---------------------------------------------------------------------------
class ProcesoContrato(ContratoBase):
    def test_catalogo_sembrado_ordenado(self):
        self.assertEqual(
            self.repos.procesos.listar(),
            [Proceso("cambio-filtro", "Cambio filtro"), Proceso("cambio-motor", "Cambio motor"),
             Proceso("limpieza", "Limpieza")],
        )

    def test_crear_obtener_y_orden_sin_distinguir_mayusculas(self):
        self.repos.procesos.crear("zinc", "Zinc")
        self.repos.procesos.crear("pulido", "pulido")
        nombres = [p.nombre for p in self.repos.procesos.listar()]
        self.assertEqual(nombres, ["Cambio filtro", "Cambio motor", "Limpieza", "pulido", "Zinc"])
        self.assertEqual(self.repos.procesos.obtener("zinc"), Proceso("zinc", "Zinc"))
        self.assertIsNone(self.repos.procesos.obtener("no-existe"))

    def test_duplicado_por_clave_o_nombre(self):
        with self.assertRaises(ProcesoDuplicado) as c:
            self.repos.procesos.crear("limpieza", "Otro")
        self.assertEqual((c.exception.campo, c.exception.valor), ("clave", "limpieza"))
        with self.assertRaises(ProcesoDuplicado) as c:
            self.repos.procesos.crear("otra", "LIMPIEZA")
        self.assertEqual((c.exception.campo, c.exception.valor), ("nombre", "LIMPIEZA"))

    def test_renombrar_y_errores(self):
        self.assertEqual(self.repos.procesos.renombrar("limpieza", "Limpieza total"), Proceso("limpieza", "Limpieza total"))
        with self.assertRaises(ProcesoDuplicado) as c:
            self.repos.procesos.renombrar("limpieza", "cambio motor")
        self.assertEqual(c.exception.campo, "nombre")
        with self.assertRaises(ProcesoNoEncontrado):
            self.repos.procesos.renombrar("fantasma", "X")

    def test_borrar_y_borrar_inexistente(self):
        self.assertEqual(self.repos.procesos.borrar("limpieza"), Proceso("limpieza", "Limpieza"))
        self.assertIsNone(self.repos.procesos.obtener("limpieza"))
        with self.assertRaises(ProcesoNoEncontrado):
            self.repos.procesos.borrar("limpieza")

    def test_borrar_conserva_el_snapshot_de_las_ordenes(self):
        self.alta("P-1", stock=5)
        self.orden(procesos=(ProcesoOrden("Limpieza", False, 100),))
        self.repos.procesos.borrar("limpieza")
        self.assertEqual(
            self.repos.ordenes.listar("OT-1", None, None)[0].procesos,
            (ProcesoOrden("Limpieza", False, 100),),
        )


# --- Servicios generales ----------------------------------------------------------------
class ServicioGeneralContrato(ContratoBase):
    def test_catalogo_sembrado_con_chequeos_en_orden(self):
        self.assertEqual(
            self.repos.servicios.listar(),
            [ServicioGeneral("servicio-20-hs", "Servicio 20 hs",
                             ("Chequeo de motor", "Chequeo de combustible", "Chequeo eléctrico"))],
        )

    def test_crear_obtener_y_orden_de_listado(self):
        self.repos.servicios.crear("zeta", "Zeta", ("Uno", "Dos"))
        self.repos.servicios.crear("anual", "anual", ())
        self.assertEqual(self.repos.servicios.obtener("zeta"), ServicioGeneral("zeta", "Zeta", ("Uno", "Dos")))
        self.assertEqual(self.repos.servicios.obtener("anual").chequeos, ())
        self.assertIsNone(self.repos.servicios.obtener("no-existe"))
        nombres = [s.nombre for s in self.repos.servicios.listar()]
        self.assertEqual(nombres, ["anual", "Servicio 20 hs", "Zeta"])

    def test_crear_duplicado_por_clave_o_nombre_no_deja_nada(self):
        with self.assertRaises(ServicioGeneralDuplicado) as c:
            self.repos.servicios.crear("servicio-20-hs", "Otro", ("A",))
        self.assertEqual((c.exception.campo, c.exception.valor), ("clave", "servicio-20-hs"))
        with self.assertRaises(ServicioGeneralDuplicado) as c:
            self.repos.servicios.crear("otro", "SERVICIO 20 HS", ("A",))
        self.assertEqual((c.exception.campo, c.exception.valor), ("nombre", "SERVICIO 20 HS"))
        self.assertIsNone(self.repos.servicios.obtener("otro"))
        self.assertEqual(len(self.repos.servicios.listar()), 1)

    def test_modificar_nombre_y_reemplazar_chequeos(self):
        self.repos.servicios.crear("s", "S", ("A", "B"))
        r = self.repos.servicios.modificar("s", nombre="Nuevo")
        self.assertEqual(r, ServicioGeneral("s", "Nuevo", ("A", "B")))
        r = self.repos.servicios.modificar("s", chequeos=("C",))
        self.assertEqual(r, ServicioGeneral("s", "Nuevo", ("C",)))
        r = self.repos.servicios.modificar("s", nombre="Otro", chequeos=("Z", "Y"))
        self.assertEqual(self.repos.servicios.obtener("s"), r)
        self.assertEqual(r, ServicioGeneral("s", "Otro", ("Z", "Y")))

    def test_modificar_errores_son_todo_o_nada(self):
        with self.assertRaises(ServicioGeneralNoEncontrado):
            self.repos.servicios.modificar("fantasma", nombre="X")
        self.repos.servicios.crear("s", "S", ("A",))
        with self.assertRaises(ServicioGeneralDuplicado) as c:
            self.repos.servicios.modificar("s", nombre="servicio 20 hs", chequeos=("Z",))
        self.assertEqual(c.exception.campo, "nombre")
        self.assertEqual(self.repos.servicios.obtener("s"), ServicioGeneral("s", "S", ("A",)))

    def test_borrar_y_borrar_inexistente(self):
        self.repos.servicios.crear("s", "S", ("A",))
        self.assertEqual(self.repos.servicios.borrar("s"), ServicioGeneral("s", "S", ("A",)))
        self.assertIsNone(self.repos.servicios.obtener("s"))
        with self.assertRaises(ServicioGeneralNoEncontrado):
            self.repos.servicios.borrar("s")

    def test_borrar_conserva_el_snapshot_de_las_ordenes(self):
        self.alta("P-1", stock=5)
        snapshot = ServicioOrden("Servicio 20 hs", ("Chequeo de motor",), 900)
        self.orden(servicio=snapshot)
        self.repos.servicios.borrar("servicio-20-hs")
        self.assertEqual(self.repos.ordenes.listar("OT-1", None, None)[0].servicio, snapshot)


# --- Productos --------------------------------------------------------------------------
class ProductoContrato(ContratoBase):
    def test_listar_activos_e_inactivos_con_categoria(self):
        self.alta("B-2", "Bujía", 3, "motor")
        self.alta("A-1", "Aceite", 4)
        self.alta("Z-9", "Zeta", 1)
        self.repos.productos.dar_de_baja("Z-9")
        activos = {p.codigo: p for p in self.repos.productos.listar_activos()}
        self.assertEqual(set(activos), {"A-1", "B-2"})
        self.assertEqual((activos["B-2"].nombre, activos["B-2"].stock, activos["B-2"].categoria), ("Bujía", 3, "motor"))
        self.assertIsNone(activos["A-1"].categoria)
        self.assertTrue(all(p.activo for p in activos.values()))
        inactivos = self.repos.productos.listar_inactivos()
        self.assertEqual([(p.codigo, p.activo) for p in inactivos], [("Z-9", False)])

    def test_inactivos_ordenados_por_codigo_binario(self):
        for codigo in ("b-1", "B-2", "A-3"):
            self.alta(codigo)
            self.repos.productos.dar_de_baja(codigo)
        self.assertEqual([p.codigo for p in self.repos.productos.listar_inactivos()], ["A-3", "B-2", "b-1"])

    def test_dar_de_baja_conserva_stock_y_no_escribe_movimientos(self):
        self.alta("P-1", "Pieza", 7)
        antes = len(self.repos.movimientos.listar(None, None, None))
        producto = self.repos.productos.dar_de_baja("P-1")
        self.assertEqual((producto.codigo, producto.stock, producto.activo), ("P-1", 7, False))
        self.assertEqual(len(self.repos.movimientos.listar(None, None, None)), antes)

    def test_dar_de_baja_inexistente_o_ya_inactivo(self):
        with self.assertRaises(ProductoNoEncontrado) as c:
            self.repos.productos.dar_de_baja("X-1")
        self.assertEqual(c.exception.codigo, "X-1")
        self.alta("P-1")
        self.repos.productos.dar_de_baja("P-1")
        with self.assertRaises(ProductoNoEncontrado):
            self.repos.productos.dar_de_baja("P-1")


# --- Stock ------------------------------------------------------------------------------
def _todos(repos):
    return repos.movimientos.listar(None, None, None)


class StockContrato(ContratoBase):
    def test_ingreso_crea_producto_con_nombre_y_registra_movimiento(self):
        r = self.repos.stock.registrar_ingreso("P-1", 5, "Pieza", self.usuario.id, AHORA)
        self.assertTrue(r.creado)
        self.assertFalse(r.reactivado)
        self.assertEqual((r.producto.codigo, r.producto.nombre, r.producto.stock, r.producto.activo), ("P-1", "Pieza", 5, True))
        self.assertEqual(
            _todos(self.repos),
            [Movimiento(AHORA, "P-1", "Pieza", "ingreso", 5, "operario")],
        )

    def test_ingreso_a_existente_suma_e_ignora_el_nombre(self):
        self.alta("P-1", "Pieza", 5)
        r = self.repos.stock.registrar_ingreso("P-1", 3, "Otro nombre", self.usuario.id, AHORA)
        self.assertFalse(r.creado)
        self.assertEqual((r.producto.nombre, r.producto.stock), ("Pieza", 8))

    def test_ingreso_a_inactivo_reactiva(self):
        self.alta("P-1", "Pieza", 5)
        self.repos.productos.dar_de_baja("P-1")
        r = self.repos.stock.registrar_ingreso("P-1", 2, None, self.usuario.id, AHORA)
        self.assertTrue(r.reactivado)
        self.assertEqual((r.producto.stock, r.producto.activo), (7, True))

    def test_ingreso_nuevo_sin_nombre_no_deja_nada(self):
        with self.assertRaises(NombreRequerido) as c:
            self.repos.stock.registrar_ingreso("P-1", 5, None, self.usuario.id, AHORA)
        self.assertEqual(c.exception.codigo, "P-1")
        self.assertEqual(self.stocks(), {})
        self.assertEqual(_todos(self.repos), [])

    def test_egreso_descuenta_y_registra(self):
        self.alta("P-1", "Pieza", 5)
        producto = self.repos.stock.registrar_egreso("P-1", 2, self.usuario.id, AHORA)
        self.assertEqual(producto.stock, 3)
        self.assertEqual(_todos(self.repos)[0], Movimiento(AHORA, "P-1", "Pieza", "egreso", 2, "operario"))

    def test_egreso_insuficiente_no_cambia_nada(self):
        self.alta("P-1", "Pieza", 3)
        with self.assertRaises(StockInsuficiente) as c:
            self.repos.stock.registrar_egreso("P-1", 4, self.usuario.id, AHORA)
        self.assertEqual((c.exception.codigo, c.exception.disponible, c.exception.solicitado), ("P-1", 3, 4))
        self.assertEqual(self.stock_de("P-1"), 3)
        self.assertEqual(len(_todos(self.repos)), 1)  # solo el ingreso del alta

    def test_egreso_de_inexistente_o_inactivo(self):
        with self.assertRaises(ProductoNoEncontrado):
            self.repos.stock.registrar_egreso("X-1", 1, self.usuario.id, AHORA)
        self.alta("P-1", "Pieza", 3)
        self.repos.productos.dar_de_baja("P-1")
        with self.assertRaises(ProductoNoEncontrado):
            self.repos.stock.registrar_egreso("P-1", 1, self.usuario.id, AHORA)
        self.assertEqual(self.stock_de("P-1"), 3)

    def test_alta_nueva_con_stock_registra_ingreso_y_sin_stock_no(self):
        r = self.repos.stock.dar_de_alta("P-1", "Pieza", 4, self.usuario.id, AHORA, "motor")
        self.assertEqual((r.creado, r.reactivado, r.producto.categoria, r.producto.stock), (True, False, "motor", 4))
        r0 = self.repos.stock.dar_de_alta("P-2", "Vacio", 0, self.usuario.id, AHORA)
        self.assertEqual((r0.creado, r0.producto.stock, r0.producto.categoria), (True, 0, None))
        self.assertEqual([(m.codigo, m.tipo) for m in _todos(self.repos)], [("P-1", "ingreso")])

    def test_alta_de_activo_existente_es_duplicado(self):
        self.alta("P-1", "Pieza", 4)
        with self.assertRaises(ProductoDuplicado) as c:
            self.repos.stock.dar_de_alta("P-1", "Otra", 9, self.usuario.id, AHORA)
        self.assertEqual(c.exception.codigo, "P-1")
        self.assertEqual(self.stock_de("P-1"), 4)

    def test_alta_de_inactivo_reactiva_y_registra_ajuste_si_cambia_el_stock(self):
        self.alta("P-1", "Pieza", 4, "motor")
        self.repos.productos.dar_de_baja("P-1")
        r = self.repos.stock.dar_de_alta("P-1", "Nueva pieza", 9, self.usuario.id, AHORA, "filtro")
        self.assertEqual((r.creado, r.reactivado), (False, True))
        self.assertEqual(
            (r.producto.nombre, r.producto.stock, r.producto.activo, r.producto.categoria),
            ("Nueva pieza", 9, True, "filtro"),
        )
        ajuste = _todos(self.repos)[0]
        self.assertEqual((ajuste.tipo, ajuste.cantidad, ajuste.stock_anterior, ajuste.stock_nuevo), ("ajuste", 5, 4, 9))

    def test_alta_de_inactivo_con_el_mismo_stock_no_registra_ajuste(self):
        self.alta("P-1", "Pieza", 4)
        self.repos.productos.dar_de_baja("P-1")
        antes = len(_todos(self.repos))
        r = self.repos.stock.dar_de_alta("P-1", "Pieza", 4, self.usuario.id, AHORA)
        self.assertTrue(r.reactivado)
        self.assertEqual(len(_todos(self.repos)), antes)

    # --- modificar (lote) ---
    def test_modificar_fijar_sumar_y_nombre(self):
        self.alta("P-1", "Pieza", 5)
        self.alta("P-2", "Otra", 2)
        resultados = self.repos.stock.modificar(
            [LineaModificacion("P-1", "fijar", 8, "Pieza nueva"), LineaModificacion("P-2", "sumar", 3, None)],
            self.usuario.id, AHORA,
        )
        r1, r2 = resultados
        self.assertEqual(
            (r1.codigo, r1.nombre, r1.stock, r1.modo, r1.stock_anterior, r1.nombre_anterior, r1.reactivado),
            ("P-1", "Pieza nueva", 8, "fijar", 5, "Pieza", False),
        )
        self.assertEqual((r2.stock, r2.modo, r2.stock_anterior, r2.nombre), (5, "sumar", 2, "Otra"))
        self.assertEqual(self.stocks(), {"P-1": 8, "P-2": 5})
        movimientos = {m.codigo: m for m in _todos(self.repos) if m.tipo != "ingreso" or m.cantidad == 3}
        self.assertEqual(movimientos["P-1"].tipo, "ajuste")
        self.assertEqual((movimientos["P-1"].cantidad, movimientos["P-1"].stock_anterior, movimientos["P-1"].stock_nuevo), (3, 5, 8))
        self.assertEqual((movimientos["P-2"].tipo, movimientos["P-2"].cantidad), ("ingreso", 3))

    def test_modificar_sin_cambios_no_registra_movimientos(self):
        self.alta("P-1", "Pieza", 5)
        antes = len(_todos(self.repos))
        r = self.repos.stock.modificar([LineaModificacion("P-1", "fijar", 5, None)], self.usuario.id, AHORA)
        self.assertEqual((r[0].stock, r[0].stock_anterior, r[0].reactivado), (5, 5, False))
        self.assertEqual(len(_todos(self.repos)), antes)

    def test_modificar_categoria_asigna_y_quita(self):
        self.alta("P-1", "Pieza", 5, "motor")
        r = self.repos.stock.modificar(
            [LineaModificacion("P-1", "fijar", 5, None, True, "filtro")], self.usuario.id, AHORA)
        self.assertEqual((r[0].categoria, r[0].categoria_anterior), ("filtro", "motor"))
        r = self.repos.stock.modificar(
            [LineaModificacion("P-1", "fijar", 5, None, True, None)], self.usuario.id, AHORA)
        self.assertEqual((r[0].categoria, r[0].categoria_anterior), (None, "filtro"))
        r = self.repos.stock.modificar(
            [LineaModificacion("P-1", "fijar", 5, None, False, "motor")], self.usuario.id, AHORA)
        self.assertEqual((r[0].categoria, r[0].categoria_anterior), (None, None))

    def test_modificar_reactiva_solo_si_el_stock_cambia_y_queda_positivo(self):
        for codigo in ("P-1", "P-2", "P-3"):
            self.alta(codigo, stock=2)
            self.repos.productos.dar_de_baja(codigo)
        r = self.repos.stock.modificar(
            [LineaModificacion("P-1", "sumar", 3, None),   # cambia y > 0 -> reactiva
             LineaModificacion("P-2", "fijar", 2, None),   # sin cambio -> sigue inactivo
             LineaModificacion("P-3", "fijar", 0, None)],  # cambia pero queda en 0 -> sigue inactivo
            self.usuario.id, AHORA,
        )
        self.assertEqual([x.reactivado for x in r], [True, False, False])
        activos = {p.codigo for p in self.repos.productos.listar_activos()}
        self.assertEqual(activos, {"P-1"})

    def test_modificar_con_un_codigo_inexistente_no_cambia_nada(self):
        self.alta("P-1", "Pieza", 5)
        antes = _todos(self.repos)
        with self.assertRaises(ProductosInexistentes) as c:
            self.repos.stock.modificar(
                [LineaModificacion("P-1", "fijar", 99, "Cambiada"), LineaModificacion("X-1", "sumar", 1, None),
                 LineaModificacion("X-2", "sumar", 1, None)],
                self.usuario.id, AHORA,
            )
        self.assertEqual(c.exception.codigos, ("X-1", "X-2"))
        self.assertEqual(self.stocks(), {"P-1": 5})
        self.assertEqual(self.repos.productos.listar_activos()[0].nombre, "Pieza")
        self.assertEqual(_todos(self.repos), antes)

    def test_fecha_sin_zona_horaria_se_rechaza(self):
        self.alta("P-1", "Pieza", 5)
        naive = datetime(2026, 11, 30, 10, 0, 0)
        with self.assertRaises(ValueError):
            self.repos.stock.registrar_ingreso("P-1", 1, None, self.usuario.id, naive)
        with self.assertRaises(ValueError):
            self.repos.stock.registrar_egreso("P-1", 1, self.usuario.id, naive)
        self.assertEqual(self.stock_de("P-1"), 5)


# --- Movimientos ------------------------------------------------------------------------
class MovimientoContrato(ContratoBase):
    def test_orden_mas_nuevo_primero_y_desempate_por_id(self):
        self.alta("P-1", "Pieza", 10)
        self.repos.stock.registrar_ingreso("P-1", 1, None, self.usuario.id, AHORA + timedelta(hours=1))
        self.repos.stock.registrar_egreso("P-1", 2, self.usuario.id, AHORA + timedelta(hours=1))
        self.repos.stock.registrar_egreso("P-1", 3, self.usuario.id, AHORA - timedelta(hours=5))
        self.assertEqual(
            [(m.tipo, m.cantidad) for m in _todos(self.repos)],
            [("egreso", 2), ("ingreso", 1), ("ingreso", 10), ("egreso", 3)],
        )

    def test_filtro_por_codigo(self):
        self.alta("P-1", "Uno", 5)
        self.alta("P-2", "Dos", 5)
        self.assertEqual([m.codigo for m in self.repos.movimientos.listar("P-2", None, None)], ["P-2"])
        self.assertEqual(self.repos.movimientos.listar("X-9", None, None), [])

    def test_hora_cerca_de_medianoche_en_hora_argentina(self):
        self.alta("P-1", "Pieza", 5)
        tarde = datetime(2026, 11, 30, 23, 30, tzinfo=ZONA_AR)
        self.repos.stock.registrar_egreso("P-1", 1, self.usuario.id, tarde)
        dia = self.repos.movimientos.listar("P-1", date(2026, 11, 30), date(2026, 11, 30))
        self.assertEqual(len(dia), 2)  # el egreso de las 23:30 y el ingreso de las 10:00
        egreso = dia[0]
        self.assertEqual(egreso.fecha.isoformat(), "2026-11-30T23:30:00-03:00")
        self.assertEqual(self.repos.movimientos.listar("P-1", date(2026, 12, 1), None), [])
        self.assertEqual(len(self.repos.movimientos.listar("P-1", None, date(2026, 11, 30))), 2)

    def test_un_instante_en_utc_se_devuelve_en_hora_argentina(self):
        self.alta("P-1", "Pieza", 5)
        utc = datetime(2026, 12, 1, 2, 30, tzinfo=timezone.utc)  # 23:30 del 30/11 en Argentina
        self.repos.stock.registrar_egreso("P-1", 1, self.usuario.id, utc)
        m = self.repos.movimientos.listar("P-1", date(2026, 11, 30), date(2026, 11, 30))[0]
        self.assertEqual(m.fecha.isoformat(), "2026-11-30T23:30:00-03:00")
        self.assertEqual(self.repos.movimientos.listar("P-1", date(2026, 12, 1), date(2026, 12, 1)), [])

    def test_desde_y_hasta_inclusivos_por_dia(self):
        self.alta("P-1", "Pieza", 50)
        for dia in (1, 2, 3):
            self.repos.stock.registrar_egreso(
                "P-1", dia, self.usuario.id, datetime(2026, 10, dia, 12, 0, tzinfo=ZONA_AR))
        r = self.repos.movimientos.listar("P-1", date(2026, 10, 2), date(2026, 10, 2))
        self.assertEqual([m.cantidad for m in r], [2])
        r = self.repos.movimientos.listar("P-1", date(2026, 10, 2), date(2026, 10, 3))
        self.assertEqual([m.cantidad for m in r], [3, 2])

    def test_ajuste_trae_stock_anterior_y_nuevo(self):
        self.alta("P-1", "Pieza", 5)
        self.repos.stock.modificar([LineaModificacion("P-1", "fijar", 2, None)], self.usuario.id, AHORA)
        ajuste = _todos(self.repos)[0]
        self.assertEqual((ajuste.tipo, ajuste.cantidad, ajuste.stock_anterior, ajuste.stock_nuevo), ("ajuste", 3, 5, 2))
        ingreso = _todos(self.repos)[1]
        self.assertEqual((ingreso.stock_anterior, ingreso.stock_nuevo), (None, None))


# --- Ordenes ----------------------------------------------------------------------------
class OrdenContrato(ContratoBase):
    def setUp(self):
        super().setUp()
        self.alta("P-1", "Pieza uno", 5)
        self.alta("P-2", "Pieza dos", 10)

    def test_crear_devuelve_la_orden_y_descuenta_stock_sin_movimientos(self):
        antes = len(_todos(self.repos))
        orden = self.orden(items=(("P-2", 10, None), ("P-1", 2, 150)))
        self.assertEqual((orden.numero, orden.fecha, orden.usuario), ("OT-1", HOY, "operario"))
        self.assertEqual(
            [(i.codigo, i.nombre, i.cantidad, i.precio) for i in orden.items],
            [("P-1", "Pieza uno", 2, 150), ("P-2", "Pieza dos", 10, None)],
        )
        self.assertEqual(orden.servicio, None)
        self.assertEqual((orden.procesos, orden.chequeo_final, orden.datos), ((), (), DatosOrden()))
        self.assertEqual(self.stocks(), {"P-1": 3, "P-2": 0})
        self.assertEqual(len(_todos(self.repos)), antes)
        self.assertTrue(self.repos.ordenes.existe_numero("OT-1"))
        self.assertFalse(self.repos.ordenes.existe_numero("OT-2"))

    def test_crear_con_procesos_servicio_datos_y_chequeo_final(self):
        datos = DatosOrden("Juan Pérez", "1122334455", "Casco 1", "Mercury 90", "Trailer A",
                           date(2026, 11, 20), date(2026, 11, 25))
        orden = self.orden(
            items=(("P-1", 1, 500),),
            procesos=(ProcesoOrden("Limpieza", False, 100), ProcesoOrden("Pulido especial", True, None)),
            servicio=ServicioOrden("Servicio 20 hs", ("Motor", "Eléctrico"), 9000),
            datos=datos,
            chequeo_final=(
                ChequeoFinal("entrega", NOMBRES_CHEQUEO_FINAL["entrega"], 50),
                ChequeoFinal("combustible", NOMBRES_CHEQUEO_FINAL["combustible"], None),
            ),
        )
        self.assertEqual(orden.datos, datos)
        self.assertEqual(orden.procesos, (ProcesoOrden("Limpieza", False, 100), ProcesoOrden("Pulido especial", True, None)))
        self.assertEqual(orden.servicio, ServicioOrden("Servicio 20 hs", ("Motor", "Eléctrico"), 9000))
        # El chequeo final sale siempre en el orden fijo de la lista, no en el de carga.
        self.assertEqual(
            orden.chequeo_final,
            (ChequeoFinal("combustible", "Combustible", None), ChequeoFinal("entrega", "Entrega", 50)),
        )
        self.assertEqual(self.repos.ordenes.listar("OT-1", None, None), [orden])

    def test_orden_duplicada_no_cambia_el_stock(self):
        self.orden()
        with self.assertRaises(OrdenDuplicada) as c:
            self.orden(items=(("P-2", 1, None),))
        self.assertEqual(c.exception.numero, "OT-1")
        self.assertEqual(self.stocks(), {"P-1": 3, "P-2": 10})

    def test_faltantes_multiples_se_reportan_juntos_y_no_cambia_nada(self):
        self.alta("P-3", "Sin stock", 0)
        with self.assertRaises(StockInsuficienteOrden) as c:
            self.orden(items=(("P-1", 2, None), ("P-2", 11, None), ("P-3", 1, None)))
        self.assertEqual(c.exception.faltantes, (Faltante("P-2", 10, 11), Faltante("P-3", 0, 1)))
        self.assertEqual(self.stocks(), {"P-1": 5, "P-2": 10, "P-3": 0})
        self.assertEqual(self.repos.ordenes.listar(None, None, None), [])

    def test_ausentes_multiples_se_reportan_antes_que_el_stock(self):
        with self.assertRaises(ProductosNoEncontrados) as c:
            self.orden(items=(("X-1", 1, None), ("P-1", 999, None), ("X-2", 1, None)))
        self.assertEqual(c.exception.codigos, ("X-1", "X-2"))
        self.assertEqual(self.stocks(), {"P-1": 5, "P-2": 10})

    def test_producto_dado_de_baja_no_se_puede_usar(self):
        self.repos.productos.dar_de_baja("P-1")
        with self.assertRaises(ProductosNoEncontrados) as c:
            self.orden()
        self.assertEqual(c.exception.codigos, ("P-1",))

    def test_listar_orden_filtros_y_componentes_por_codigo_binario(self):
        self.alta("a-0", "Minuscula", 5)
        self.orden("OT-1", date(2026, 11, 1), items=(("a-0", 1, None), ("P-2", 1, None), ("P-1", 1, None)))
        self.orden("OT-2", date(2026, 11, 15))
        self.orden("OT-3", date(2026, 11, 15), items=(("P-2", 1, None),))
        todas = self.repos.ordenes.listar(None, None, None)
        self.assertEqual([o.numero for o in todas], ["OT-3", "OT-2", "OT-1"])
        self.assertEqual([i.codigo for i in todas[2].items], ["P-1", "P-2", "a-0"])
        self.assertEqual([o.numero for o in self.repos.ordenes.listar("OT-2", None, None)], ["OT-2"])
        self.assertEqual([o.numero for o in self.repos.ordenes.listar(None, date(2026, 11, 15), None)], ["OT-3", "OT-2"])
        self.assertEqual([o.numero for o in self.repos.ordenes.listar(None, None, date(2026, 11, 1))], ["OT-1"])
        self.assertEqual(
            [o.numero for o in self.repos.ordenes.listar(None, date(2026, 11, 1), date(2026, 11, 15))],
            ["OT-3", "OT-2", "OT-1"],
        )
        self.assertEqual(self.repos.ordenes.listar("OT-9", None, None), [])

    def test_incluye_componentes_de_productos_dados_de_baja(self):
        self.orden(items=(("P-1", 1, None),))
        self.repos.productos.dar_de_baja("P-1")
        self.assertEqual([i.codigo for i in self.repos.ordenes.listar("OT-1", None, None)[0].items], ["P-1"])

    # --- reportes ---
    def test_productos_en_ordenes_agrupa_ordena_y_filtra(self):
        self.alta("P-3", "Pieza tres", 20, "motor")
        self.orden("OT-1", date(2026, 11, 1), items=(("P-1", 2, None), ("P-3", 5, None)))
        self.orden("OT-2", date(2026, 11, 2), items=(("P-1", 1, None), ("P-2", 3, None), ("P-3", 5, None)))
        self.orden("OT-3", date(2026, 12, 1), items=(("P-2", 7, None),))
        todos = self.repos.ordenes.productos_en_ordenes(date(2026, 11, 1), date(2026, 11, 30), None)
        self.assertEqual(
            todos,
            [ProductoEnOrdenes("P-3", "Pieza tres", True, 10, 2, "motor"),
             ProductoEnOrdenes("P-1", "Pieza uno", True, 3, 2, None),
             ProductoEnOrdenes("P-2", "Pieza dos", True, 3, 1, None)],
        )
        solo = self.repos.ordenes.productos_en_ordenes(date(2026, 11, 2), date(2026, 11, 2), "P-1")
        self.assertEqual(solo, [ProductoEnOrdenes("P-1", "Pieza uno", True, 1, 1, None)])
        self.assertEqual(self.repos.ordenes.productos_en_ordenes(date(2027, 1, 1), date(2027, 1, 2), None), [])

    def test_productos_en_ordenes_incluye_dados_de_baja(self):
        self.orden(items=(("P-1", 2, None),))
        self.repos.productos.dar_de_baja("P-1")
        r = self.repos.ordenes.productos_en_ordenes(HOY, HOY, None)
        self.assertEqual([(p.codigo, p.activo) for p in r], [("P-1", False)])

    def test_productos_usados_por_codigo_con_inactivos(self):
        self.assertEqual(self.repos.ordenes.productos_usados(), [])
        self.orden("OT-1", items=(("P-2", 1, None), ("P-1", 1, None)))
        self.repos.productos.dar_de_baja("P-1")
        self.assertEqual(
            self.repos.ordenes.productos_usados(),
            [ProductoUsado("P-1", "Pieza uno", False), ProductoUsado("P-2", "Pieza dos", True)],
        )

    # --- edicion ---
    def test_editar_ajusta_stock_por_diferencia_y_reemplaza_el_contenido(self):
        self.orden(items=(("P-1", 2, 100),), procesos=(ProcesoOrden("Limpieza", False, 5),))
        nueva = DatosOrden("Ana", None, None, "Mercury", None, date(2026, 11, 2), None)
        r = self.editar(
            fecha=date(2026, 12, 2), items=(("P-1", 3, 120), ("P-2", 1, None)),
            procesos=(ProcesoOrden("Pulido", True, 9),), datos=nueva,
            chequeo_final=(ChequeoFinal("entrega", "Entrega", 7),),
        )
        self.assertEqual(
            r.ajustes,
            (AjusteStock("P-1", "Pieza uno", 2, 3, 2, False), AjusteStock("P-2", "Pieza dos", 0, 1, 9, False)),
        )
        orden = r.orden
        self.assertEqual((orden.numero, orden.fecha, orden.datos), ("OT-1", date(2026, 12, 2), nueva))
        self.assertEqual([(i.codigo, i.cantidad, i.precio) for i in orden.items], [("P-1", 3, 120), ("P-2", 1, None)])
        self.assertEqual(orden.procesos, (ProcesoOrden("Pulido", True, 9),))
        self.assertEqual(orden.chequeo_final, (ChequeoFinal("entrega", "Entrega", 7),))
        self.assertEqual(self.stocks(), {"P-1": 2, "P-2": 9})
        self.assertEqual(self.repos.ordenes.listar("OT-1", None, None), [orden])

    def test_editar_quitar_un_producto_lo_reintegra_y_reactiva_si_estaba_de_baja(self):
        self.orden(items=(("P-1", 2, None), ("P-2", 4, None)))
        self.repos.productos.dar_de_baja("P-1")
        r = self.editar(items=(("P-2", 4, None),))
        self.assertEqual(r.ajustes, (AjusteStock("P-1", "Pieza uno", 2, 0, 5, True),))
        self.assertEqual(self.stocks(), {"P-1": 5, "P-2": 6})
        self.assertEqual([p.codigo for p in self.repos.productos.listar_activos()], ["P-1", "P-2"])

    def test_editar_sin_cambios_de_cantidad_no_ajusta_stock(self):
        self.orden(items=(("P-1", 2, None),))
        r = self.editar(items=(("P-1", 2, 77),))
        self.assertEqual(r.ajustes, ())
        self.assertEqual(self.stocks(), {"P-1": 3, "P-2": 10})
        self.assertEqual(r.orden.items[0].precio, 77)

    def test_editar_con_faltante_no_cambia_nada(self):
        self.orden(items=(("P-1", 2, None),))
        antes = self.repos.ordenes.listar("OT-1", None, None)
        with self.assertRaises(StockInsuficienteOrden) as c:
            self.editar(items=(("P-1", 7, None), ("P-2", 11, None)))
        self.assertEqual(c.exception.faltantes, (Faltante("P-1", 3, 5), Faltante("P-2", 10, 11)))
        self.assertEqual(self.stocks(), {"P-1": 3, "P-2": 10})
        self.assertEqual(self.repos.ordenes.listar("OT-1", None, None), antes)

    def test_editar_aumentar_un_inactivo_es_no_encontrado_y_disminuirlo_es_valido(self):
        self.orden(items=(("P-1", 2, None),))
        self.repos.productos.dar_de_baja("P-1")
        with self.assertRaises(ProductosNoEncontrados) as c:
            self.editar(items=(("P-1", 3, None),))
        self.assertEqual(c.exception.codigos, ("P-1",))
        self.assertEqual(self.stock_de("P-1"), 3)
        r = self.editar(items=(("P-1", 1, None),))
        self.assertEqual(r.ajustes, (AjusteStock("P-1", "Pieza uno", 2, 1, 4, True),))

    def test_editar_producto_inexistente_y_orden_inexistente(self):
        self.orden()
        with self.assertRaises(ProductosNoEncontrados) as c:
            self.editar(items=(("X-1", 1, None), ("P-1", 2, None)))
        self.assertEqual(c.exception.codigos, ("X-1",))
        with self.assertRaises(OrdenNoEncontrada) as c:
            self.editar(numero="OT-99")
        self.assertEqual(c.exception.numero, "OT-99")

    def test_editar_conservando_el_servicio_solo_cambia_el_precio(self):
        self.orden(servicio=ServicioOrden("Servicio 20 hs", ("Motor", "Eléctrico"), None))
        r = self.editar(servicio=ServicioOrden("", (), 4500), conservar_servicio=True)
        self.assertEqual(r.orden.servicio, ServicioOrden("Servicio 20 hs", ("Motor", "Eléctrico"), 4500))

    def test_editar_conservar_sin_servicio_es_dato_invalido_y_no_cambia_nada(self):
        self.orden()
        with self.assertRaises(DatosInvalidos) as c:
            self.editar(items=(("P-1", 5, None),), servicio=ServicioOrden("", (), 1), conservar_servicio=True)
        self.assertEqual(str(c.exception), "La orden no tiene un servicio general para conservar.")
        self.assertEqual(self.stock_de("P-1"), 3)

    def test_editar_puede_reemplazar_o_quitar_el_servicio(self):
        self.orden(servicio=ServicioOrden("Viejo", ("A",), 1))
        r = self.editar(servicio=ServicioOrden("Nuevo", ("B", "C"), 2))
        self.assertEqual(r.orden.servicio, ServicioOrden("Nuevo", ("B", "C"), 2))
        r = self.editar(servicio=None)
        self.assertIsNone(r.orden.servicio)

    # --- borrado ---
    def test_borrar_con_reintegro_devuelve_stock_y_reactiva(self):
        self.orden(items=(("P-2", 4, None), ("P-1", 2, None)),
                   procesos=(ProcesoOrden("Limpieza", False, None),),
                   servicio=ServicioOrden("S", ("A",), None),
                   chequeo_final=(ChequeoFinal("entrega", "Entrega", None),))
        self.repos.productos.dar_de_baja("P-1")
        antes = len(_todos(self.repos))
        r = self.repos.ordenes.borrar("OT-1", True)
        self.assertTrue(r.reintegrado)
        self.assertEqual(r.orden.numero, "OT-1")
        self.assertEqual(
            r.reintegros,
            (Reintegro("P-1", "Pieza uno", 2, 5, True), Reintegro("P-2", "Pieza dos", 4, 10, False)),
        )
        self.assertEqual(self.stocks(), {"P-1": 5, "P-2": 10})
        self.assertEqual({p.codigo for p in self.repos.productos.listar_activos()}, {"P-1", "P-2"})
        self.assertFalse(self.repos.ordenes.existe_numero("OT-1"))
        self.assertEqual(self.repos.ordenes.listar(None, None, None), [])
        self.assertEqual(len(_todos(self.repos)), antes)  # DD-09: no escribe movimientos

    def test_borrar_sin_reintegro_no_toca_el_stock(self):
        self.orden(items=(("P-1", 2, None),))
        r = self.repos.ordenes.borrar("OT-1", False)
        self.assertEqual((r.reintegrado, r.reintegros), (False, ()))
        self.assertEqual(self.stocks(), {"P-1": 3, "P-2": 10})
        self.assertEqual(self.repos.ordenes.listar(None, None, None), [])

    def test_borrar_inexistente(self):
        with self.assertRaises(OrdenNoEncontrada) as c:
            self.repos.ordenes.borrar("OT-9", True)
        self.assertEqual(c.exception.numero, "OT-9")

    def test_el_numero_borrado_se_puede_reusar_con_contenido_nuevo(self):
        self.orden(procesos=(ProcesoOrden("Viejo", False, None),), items=(("P-1", 1, None),))
        self.repos.ordenes.borrar("OT-1", True)
        nueva = self.orden(items=(("P-2", 1, None),))
        self.assertEqual((nueva.procesos, [i.codigo for i in nueva.items]), ((), ["P-2"]))


class PreciosYChequeoFinalContrato(ContratoBase):
    """Las claves del chequeo final y los precios extremos son validos de punta a punta."""

    def test_todas_las_claves_del_chequeo_final_se_guardan_en_orden_fijo(self):
        self.alta("P-1", "Pieza", 5)
        todas = tuple(ChequeoFinal(clave, NOMBRES_CHEQUEO_FINAL[clave], 1) for clave in reversed(CLAVES_CHEQUEO_FINAL))
        orden = self.orden(chequeo_final=todas)
        self.assertEqual(tuple(c.clave for c in orden.chequeo_final), CLAVES_CHEQUEO_FINAL)

    def test_precio_maximo_se_guarda_y_se_devuelve(self):
        self.alta("P-1", "Pieza", 5)
        orden = self.orden(items=(("P-1", 1, 99_999_999_999),))
        self.assertEqual(orden.items[0].precio, 99_999_999_999)


TODOS = (
    UsuarioContrato, CategoriaContrato, ProcesoContrato, ServicioGeneralContrato, ProductoContrato,
    StockContrato, MovimientoContrato, OrdenContrato, PreciosYChequeoFinalContrato,
)
