"""Lectura y validacion del origen SQLite de la migracion de datos (C-07b, grupo 2).

Puro y sin red: SQLite real en archivos temporales (el origen se abre en solo lectura, asi que no
sirve `:memory:`). Nunca toca `dev-local.db` ni ningun `.bak-*`.
"""
import hashlib
import os
import sqlite3
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone

from inventario.herramientas import origen_sqlite as o
from inventario.repositories.sqlite_repo import conectar, inicializar_esquema

ARTEMIS = timezone(timedelta(hours=-3))
HASH_SECRETO = "ab" * 32
SALT_SECRETO = "cd" * 16


def crear_origen(testcase, esquema=True):
    """Archivo SQLite temporal con el esquema vigente. Devuelve (ruta, conn de escritura)."""
    tmp = tempfile.TemporaryDirectory()
    testcase.addCleanup(tmp.cleanup)
    ruta = os.path.join(tmp.name, "origen.db")
    conn = conectar(ruta)
    testcase.addCleanup(conn.close)
    if esquema:
        inicializar_esquema(conn)
    return ruta, conn


def poblar_completo(conn):
    """Origen representativo: una fila con todos los tipos de dato de las 13 tablas."""
    conn.execute(
        "INSERT INTO usuarios (id, username, password_hash, salt, created_at) VALUES (?, ?, ?, ?, ?)",
        (7, "admin", HASH_SECRETO, SALT_SECRETO, "2026-11-19 15:00:00"),
    )
    conn.execute(
        "INSERT INTO productos (id, codigo, nombre, stock, activo, categoria_id) "
        "VALUES (1, 'P-1', 'Pieza', 10, 1, (SELECT id FROM categorias WHERE clave = 'motor'))"
    )
    conn.execute("INSERT INTO productos (id, codigo, nombre, stock, activo) VALUES (2, 'P-2', 'Otra', 4, 0)")
    conn.execute(
        "INSERT INTO ordenes (id, numero, fecha, usuario_id, created_at, cliente, celular, fecha_ingreso, fecha_egreso) "
        "VALUES (45, 'OT-45', '2026-11-20', 7, '2026-11-20T09:30:00-03:00', 'Ana', '1122334455', '2026-11-18', '2026-11-20')"
    )
    conn.execute("INSERT INTO orden_items (orden_id, producto_id, cantidad, precio_centavos) VALUES (45, 1, 3, 1500)")
    conn.execute("INSERT INTO orden_procesos (orden_id, posicion, nombre, personalizado, precio_centavos) VALUES (45, 1, 'Limpieza', 0, 200)")
    conn.execute("INSERT INTO orden_servicio (orden_id, nombre, precio_centavos) VALUES (45, 'Servicio 20 hs', 900)")
    conn.execute("INSERT INTO orden_servicio_chequeos (orden_id, posicion, nombre) VALUES (45, 1, 'Chequeo de motor')")
    conn.execute("INSERT INTO orden_chequeo_final (orden_id, clave, precio_centavos) VALUES (45, 'entrega', 50)")
    conn.execute(
        "INSERT INTO movimientos (id, fecha, producto_id, tipo, cantidad, usuario_id) "
        "VALUES (3, '2026-11-19T10:00:00-03:00', 1, 'ingreso', 13, 7)"
    )
    conn.execute(
        "INSERT INTO movimientos (id, fecha, producto_id, tipo, cantidad, usuario_id, stock_anterior, stock_nuevo) "
        "VALUES (4, '2026-11-19 16:00:00', 2, 'ajuste', 2, 7, 2, 4)"
    )
    conn.commit()


def hash_de_archivo(ruta):
    with open(ruta, "rb") as f:
        return os.path.getsize(ruta), hashlib.sha256(f.read()).hexdigest()


class AperturaSoloLecturaTest(unittest.TestCase):
    def test_ruta_inexistente_da_error_que_la_nombra_y_no_crea_archivo(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "no-existe.db")
            with self.assertRaises(o.ErrorOrigen) as ctx:
                o.abrir_solo_lectura(ruta)
            self.assertIn(ruta, str(ctx.exception))
            self.assertEqual(os.listdir(tmp), [])

    def test_archivo_que_no_es_sqlite_da_error_que_nombra_la_ruta(self):
        for contenido in (b"esto es texto plano, no una base de datos " * 10, bytes([0, 255]) * 300):
            with self.subTest(contenido=contenido[:6]), tempfile.TemporaryDirectory() as tmp:
                ruta = os.path.join(tmp, "texto.db")
                with open(ruta, "wb") as f:
                    f.write(contenido)
                with self.assertRaises(o.ErrorOrigen) as ctx:
                    o.abrir_solo_lectura(ruta)
                self.assertIn(ruta, str(ctx.exception))
                self.assertIn("no es una base SQLite", str(ctx.exception))
                self.assertEqual(hash_de_archivo(ruta)[0], len(contenido))

    def test_el_origen_se_abre_en_solo_lectura(self):
        ruta, _ = crear_origen(self)
        conn = o.abrir_solo_lectura(ruta)
        self.addCleanup(conn.close)
        with self.assertRaises(sqlite3.OperationalError):
            conn.execute("INSERT INTO categorias (clave, nombre) VALUES ('x', 'X')")
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM categorias").fetchone()[0], 3)

    def test_la_ruta_puede_tener_espacios_y_caracteres_especiales(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "carpeta con espacios #1", "mi origen.db")
            os.makedirs(os.path.dirname(ruta))
            conn = conectar(ruta)
            inicializar_esquema(conn)
            conn.close()
            ro = o.abrir_solo_lectura(ruta)
            ro.close()


class VerificarEsquemaTest(unittest.TestCase):
    def test_origen_sin_orden_chequeo_final_nombra_la_tabla(self):
        ruta, conn = crear_origen(self)
        conn.execute("DROP TABLE orden_chequeo_final")
        conn.commit()
        ro = o.abrir_solo_lectura(ruta)
        self.addCleanup(ro.close)
        with self.assertRaises(o.ErrorOrigen) as ctx:
            o.verificar_esquema(ro)
        self.assertIn("orden_chequeo_final", str(ctx.exception))
        self.assertIn("app local", str(ctx.exception))

    def test_origen_sin_una_columna_nombra_tabla_y_columna(self):
        ruta, conn = crear_origen(self)
        conn.execute("ALTER TABLE ordenes DROP COLUMN trailer")
        conn.commit()
        ro = o.abrir_solo_lectura(ruta)
        self.addCleanup(ro.close)
        with self.assertRaises(o.ErrorOrigen) as ctx:
            o.verificar_esquema(ro)
        self.assertIn("ordenes.trailer", str(ctx.exception))

    def test_origen_vigente_pasa(self):
        ruta, _ = crear_origen(self)
        ro = o.abrir_solo_lectura(ruta)
        self.addCleanup(ro.close)
        o.verificar_esquema(ro)  # no levanta


def leer_origen(testcase, ruta):
    ro = o.abrir_solo_lectura(ruta)
    testcase.addCleanup(ro.close)
    return o.leer(ro)


class LecturaYConversionTest(unittest.TestCase):
    def setUp(self):
        self.ruta, self.conn = crear_origen(self)
        poblar_completo(self.conn)
        self.datos = leer_origen(self, self.ruta)

    def test_lee_las_13_tablas_con_sus_filas(self):
        self.assertEqual(tuple(self.datos.tablas), o.TABLAS)
        self.assertEqual(len(self.datos.tablas["productos"]), 2)
        self.assertEqual(len(self.datos.tablas["categorias"]), 3)  # sembradas
        self.assertEqual(len(self.datos.tablas["movimientos"]), 2)

    def test_convierte_booleanos_y_fechas(self):
        p1, p2 = self.datos.tablas["productos"]
        self.assertIs(p1["activo"], True)
        self.assertIs(p2["activo"], False)
        orden = self.datos.tablas["ordenes"][0]
        self.assertEqual(orden["fecha"], date(2026, 11, 20))
        self.assertEqual(orden["fecha_ingreso"], date(2026, 11, 18))
        self.assertIsNone(orden["casco"])
        self.assertIs(self.datos.tablas["orden_procesos"][0]["personalizado"], False)

    def test_created_at_sin_offset_se_interpreta_utc_y_pasa_a_menos_3(self):
        creado = self.datos.tablas["usuarios"][0]["created_at"]
        self.assertEqual(creado.isoformat(), "2026-11-19T12:00:00-03:00")
        self.assertEqual(creado, datetime(2026, 11, 19, 15, 0, tzinfo=timezone.utc))

    def test_fechas_con_offset_quedan_intactas(self):
        orden = self.datos.tablas["ordenes"][0]
        self.assertEqual(orden["created_at"].isoformat(), "2026-11-20T09:30:00-03:00")
        mov = self.datos.tablas["movimientos"][0]
        self.assertEqual(mov["fecha"].isoformat(), "2026-11-19T10:00:00-03:00")

    def test_movimiento_legado_sin_offset_tambien_se_convierte(self):
        mov = self.datos.tablas["movimientos"][1]
        self.assertEqual(mov["fecha"].isoformat(), "2026-11-19T13:00:00-03:00")

    def test_hashes_y_salts_pasan_identicos(self):
        u = self.datos.tablas["usuarios"][0]
        self.assertEqual((u["id"], u["password_hash"], u["salt"]), (7, HASH_SECRETO, SALT_SECRETO))

    def test_conserva_ids_y_snapshots(self):
        self.assertEqual(self.datos.tablas["ordenes"][0]["id"], 45)
        self.assertEqual(self.datos.tablas["orden_servicio_chequeos"][0]["nombre"], "Chequeo de motor")
        self.assertEqual(self.datos.tablas["orden_chequeo_final"][0]["precio_centavos"], 50)

    def test_fecha_no_interpretable_queda_cruda_para_que_validar_la_reporte(self):
        self.conn.execute(
            "INSERT INTO movimientos (id, fecha, producto_id, tipo, cantidad, usuario_id) "
            "VALUES (9, 'ayer', 1, 'ingreso', 1, 7)"
        )
        self.conn.commit()
        datos = leer_origen(self, self.ruta)
        self.assertEqual(datos.tablas["movimientos"][-1]["fecha"], "ayer")

    def test_leer_no_modifica_el_archivo_de_origen(self):
        self.conn.close()
        antes = hash_de_archivo(self.ruta)
        leer_origen(self, self.ruta)
        ro = o.abrir_solo_lectura(self.ruta)
        self.addCleanup(ro.close)
        o.verificar_esquema(ro)
        self.assertEqual(hash_de_archivo(self.ruta), antes)


def conexion_sin_checks(ruta):
    """Escritura laxa para sembrar filas ilegales (FK apagadas y CHECK ignorados)."""
    conn = sqlite3.connect(ruta)
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("PRAGMA ignore_check_constraints = ON")
    return conn


class ValidacionTest(unittest.TestCase):
    def setUp(self):
        self.ruta, self.conn = crear_origen(self)
        poblar_completo(self.conn)
        self.conn.commit()

    def problemas(self):
        return o.validar(leer_origen(self, self.ruta))

    def en(self, problemas, tabla, id_):
        return [p for p in problemas if p.tabla == tabla and p.id == id_]

    def test_origen_valido_no_tiene_problemas(self):
        self.assertEqual(self.problemas(), [])

    def test_nombres_que_solo_difieren_en_acentos_y_mayusculas_se_reportan_ambos(self):
        self.conn.execute("INSERT INTO categorias (id, clave, nombre) VALUES (20, 'a', 'Ñandú')")
        self.conn.execute("INSERT INTO categorias (id, clave, nombre) VALUES (21, 'b', 'ñandú')")
        self.conn.commit()
        ps = self.problemas()
        self.assertEqual(len(self.en(ps, "categorias", 20)), 1)
        self.assertEqual(len(self.en(ps, "categorias", 21)), 1)
        self.assertIn("duplicado", self.en(ps, "categorias", 20)[0].motivo)

    def test_fecha_no_interpretable_se_reporta_por_id(self):
        self.conn.execute(
            "INSERT INTO movimientos (id, fecha, producto_id, tipo, cantidad, usuario_id) "
            "VALUES (9, 'ayer', 1, 'ingreso', 1, 7)"
        )
        self.conn.commit()
        ps = self.problemas()
        self.assertEqual([p.motivo for p in self.en(ps, "movimientos", 9)], ["fecha no interpretable"])

    def test_caracter_nulo_en_un_nombre(self):
        self.conn.execute("INSERT INTO productos (id, codigo, nombre) VALUES (30, 'P-30', ?)", ("Pi\x00eza",))
        self.conn.commit()
        ps = self.en(self.problemas(), "productos", 30)
        self.assertEqual(len(ps), 1)
        self.assertIn("nulo", ps[0].motivo)

    def test_clave_foranea_huerfana(self):
        self.conn.close()
        laxa = conexion_sin_checks(self.ruta)
        laxa.execute("INSERT INTO orden_items (orden_id, producto_id, cantidad) VALUES (45, 999, 1)")
        laxa.commit()
        laxa.close()
        ps = self.problemas()
        huerfanos = [p for p in ps if p.tabla == "orden_items"]
        self.assertEqual(len(huerfanos), 1)
        self.assertIn("producto_id", huerfanos[0].motivo)

    def test_fecha_egreso_anterior_a_la_de_ingreso(self):
        self.conn.close()
        laxa = conexion_sin_checks(self.ruta)
        laxa.execute("UPDATE ordenes SET fecha_ingreso = '2026-11-20', fecha_egreso = '2026-11-18' WHERE id = 45")
        laxa.commit()
        laxa.close()
        ps = self.en(self.problemas(), "ordenes", 45)
        self.assertEqual(len(ps), 1)
        self.assertIn("fecha_egreso", ps[0].motivo)

    def test_reporta_todos_los_problemas_juntos(self):
        self.conn.execute("INSERT INTO categorias (id, clave, nombre) VALUES (20, 'a', 'Ñandú')")
        self.conn.execute("INSERT INTO categorias (id, clave, nombre) VALUES (21, 'b', 'ñandú')")
        self.conn.execute(
            "INSERT INTO movimientos (id, fecha, producto_id, tipo, cantidad, usuario_id) "
            "VALUES (9, 'ayer', 1, 'ingreso', 1, 7)"
        )
        self.conn.commit()
        self.assertEqual(len(self.problemas()), 3)

    def test_restricciones_de_columnas_stock_negativo_y_clave_invalida(self):
        self.conn.close()
        laxa = conexion_sin_checks(self.ruta)
        laxa.execute("UPDATE productos SET stock = -1 WHERE id = 1")
        laxa.execute("INSERT INTO procesos (id, clave, nombre) VALUES (50, 'Mala Clave', 'Proc')")
        laxa.execute("INSERT INTO orden_chequeo_final (orden_id, clave) VALUES (45, 'no-existe')")
        laxa.execute("UPDATE movimientos SET stock_anterior = NULL WHERE id = 4")
        laxa.commit()
        laxa.close()
        ps = self.problemas()
        self.assertEqual(len(self.en(ps, "productos", 1)), 1)
        self.assertEqual(len(self.en(ps, "procesos", 50)), 1)
        self.assertEqual(len([p for p in ps if p.tabla == "orden_chequeo_final"]), 1)
        self.assertEqual(len(self.en(ps, "movimientos", 4)), 1)

    def test_los_motivos_no_incluyen_hashes_ni_salts(self):
        self.conn.execute("INSERT INTO categorias (id, clave, nombre) VALUES (20, 'a', 'Ñandú')")
        self.conn.execute("INSERT INTO categorias (id, clave, nombre) VALUES (21, 'b', 'ñandú')")
        self.conn.commit()
        texto = o.formatear_problemas(self.problemas())
        self.assertIn("categorias", texto)
        for secreto in (HASH_SECRETO, SALT_SECRETO):
            self.assertNotIn(secreto, texto)


class ResumenYTamanoTest(unittest.TestCase):
    def setUp(self):
        self.ruta, self.conn = crear_origen(self)
        poblar_completo(self.conn)

    def test_resumir_cuenta_filas_sumas_y_maximos(self):
        r = o.resumir(leer_origen(self, self.ruta))
        self.assertEqual(r["filas"]["productos"], 2)
        self.assertEqual(r["filas"]["categorias"], 3)
        self.assertEqual(r["filas"]["orden_chequeo_final"], 1)
        self.assertEqual(r["stock_total"], 14)
        self.assertEqual(r["items_cantidad"], 3)
        self.assertEqual(r["movimientos_cantidad"], 15)
        self.assertEqual(r["max_id"]["ordenes"], 45)
        self.assertEqual(r["max_id"]["usuarios"], 7)
        self.assertEqual(r["max_id"]["movimientos"], 4)

    def test_resumir_cambia_con_los_datos(self):
        self.conn.execute("INSERT INTO productos (id, codigo, nombre, stock) VALUES (80, 'P-80', 'X', 6)")
        self.conn.commit()
        r = o.resumir(leer_origen(self, self.ruta))
        self.assertEqual(r["stock_total"], 20)
        self.assertEqual(r["filas"]["productos"], 3)
        self.assertEqual(r["max_id"]["productos"], 80)

    def test_tabla_vacia_tiene_max_id_nulo(self):
        ruta, _ = crear_origen(self)
        r = o.resumir(leer_origen(self, ruta))
        self.assertIsNone(r["max_id"]["ordenes"])
        self.assertEqual(r["stock_total"], 0)

    def test_el_payload_es_json_con_fechas_iso(self):
        import json

        payload = o.a_payload(leer_origen(self, self.ruta))
        json.dumps(payload)  # serializable
        self.assertEqual(payload["usuarios"][0]["created_at"], "2026-11-19T12:00:00-03:00")
        self.assertEqual(payload["ordenes"][0]["fecha"], "2026-11-20")
        self.assertIs(payload["productos"][1]["activo"], False)

    def test_tamano_payload_crece_con_los_datos(self):
        chico = o.tamano_payload(leer_origen(self, self.ruta))
        for i in range(100):
            self.conn.execute("INSERT INTO productos (codigo, nombre, stock) VALUES (?, 'Pieza larga', 1)", (f"Q-{i}",))
        self.conn.commit()
        grande = o.tamano_payload(leer_origen(self, self.ruta))
        self.assertGreater(grande, chico)
        self.assertGreater(chico, 500)

    def test_origen_por_encima_del_tope_da_error_con_tamano_y_tope(self):
        datos = leer_origen(self, self.ruta)
        with self.assertRaises(o.ErrorOrigen) as ctx:
            o.verificar_tope(datos, tope_bytes=100)
        self.assertIn("100", str(ctx.exception))
        self.assertIn(str(o.tamano_payload(datos)), str(ctx.exception))

    def test_origen_dentro_del_tope_pasa(self):
        o.verificar_tope(leer_origen(self, self.ruta), tope_bytes=5 * 1024 * 1024)

    def test_55_productos_con_historial_quedan_por_debajo_de_5_mb(self):
        for i in range(55):
            pid = self.conn.execute(
                "INSERT INTO productos (codigo, nombre, stock) VALUES (?, 'Pieza de repuesto', 20)", (f"R-{i}",)
            ).lastrowid
            for j in range(40):
                self.conn.execute(
                    "INSERT INTO movimientos (fecha, producto_id, tipo, cantidad, usuario_id) "
                    "VALUES ('2026-11-19T10:00:00-03:00', ?, 'ingreso', 1, 7)", (pid,)
                )
        self.conn.commit()
        self.assertLess(o.tamano_payload(leer_origen(self, self.ruta)), 5 * 1024 * 1024)

    def test_los_textos_de_informe_no_contienen_hashes_ni_salts(self):
        datos = leer_origen(self, self.ruta)
        texto = o.formatear_resumen(o.resumir(datos)) + o.formatear_problemas(o.validar(datos))
        self.assertIn("productos", texto)
        for secreto in (HASH_SECRETO, SALT_SECRETO):
            self.assertNotIn(secreto, texto)
        self.assertNotIn(secreto, repr(o.resumir(datos)))


if __name__ == "__main__":
    unittest.main()
