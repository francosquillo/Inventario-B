# Design — paso-6b-migracion-datos-supabase (C-07b)

## Context

Ver `proposal.md` (Why). Depende de C-07 (`paso-6-migracion-supabase`), que entrega `supabase/schema.sql` (13 tablas, identity, `timestamptz`, unicidad por `lower(nombre)`, RLS sin políticas, privilegios solo para `service_role`), los repositorios Supabase, `config.supabase_url()/supabase_key()` y el proyecto Supabase **de prueba** con `_test_reiniciar()` y el helper `tests/supabase_prueba.py`.

Origen observado en el código (`inventario/repositories/sqlite_repo.py`, sin abrir la base real):

- `dev-local.db` en la raíz es la base real (confirmado por el usuario, Q2). Hay backups `.bak-5h`/`.bak-5i` que **no** se migran (Q8).
- `usuarios.created_at` usa `DEFAULT CURRENT_TIMESTAMP` (UTC, `YYYY-MM-DD HH:MM:SS`, **sin offset**); `ordenes.created_at` lo escribe la app con `-03:00` pero tiene el mismo default; `movimientos.fecha` se normaliza a `-03:00` al arrancar y las filas no interpretables quedan intactas.
- Unicidades `COLLATE NOCASE` (SQLite pliega solo ASCII) vs. `lower()` de Postgres (Unicode) → "Ñandú"/"ñandú" conviven en SQLite y chocan en Postgres.
- Booleanos 0/1; fechas de orden como texto `YYYY-MM-DD`; SQLite admite `\x00` en texto, Postgres no.
- `inicializar_esquema` **migra** la base al abrirla: la herramienta nunca lo llama sobre el origen.
- Volumen: unos 55 productos (dato del usuario); el payload esperado es de pocos cientos de KB.

## Goals / Non-Goals

**Goals:**
- Copia única, todo-o-nada, fiel (ids, hashes, fechas, snapshots, historial) y verificada.
- Imposible dañar el origen; imposible duplicar en el destino; imposible ejecutarla contra producción desde los tests.

**Non-Goals:**
- Migraciones incrementales, repetidas o bidireccionales; reemplazar un destino con datos (se recrea el proyecto, Q7).
- Corregir datos del origen automáticamente (los problemas se reportan y el usuario los corrige en la app local).

## Decisions

### D1 — Módulos

- `inventario/herramientas/origen_sqlite.py` (puro, sin red): `abrir_solo_lectura(ruta)` (`sqlite3.connect("file:<ruta>?mode=ro", uri=True)`; ruta inexistente → error sin crear archivo), `verificar_esquema(conn)` (13 tablas y columnas de C-06j por `PRAGMA table_info`), `leer(conn) -> DatosOrigen`, `validar(datos) -> list[Problema]`, `resumir(datos) -> Resumen`, `tamano_payload(datos)`.
- `inventario/herramientas/migrar_a_supabase.py`: CLI `argparse` (`--origen` obligatorio, `--simular`, `--tope-mb` con default 5) que orquesta y conversa con el operador. Sin opción de reemplazo (Q7).
- `supabase/importacion.sql`: `importar_datos(p_datos jsonb)` y `resumen_datos()`, `security invoker`, `set search_path = ''`, `revoke` a `anon`/`authenticated`/`public`, `grant execute` solo a `service_role` (mismos criterios que C-07 D9).

Alternativas: insertar tabla por tabla por REST (sin todo-o-nada); `pg_dump`/`psql` (requiere password de la DB y deja un `.sql` con hashes en disco); importación CSV del dashboard (manual, sin validación ni secuencias). Descartadas.

### D2 — Conversión

0/1 → `bool`; `fecha`, `fecha_ingreso`, `fecha_egreso` → `date` ISO; `created_at` y `movimientos.fecha`: con offset → se respeta; sin offset (`YYYY-MM-DD HH:MM:SS`) → se interpreta **UTC** y se expresa en `-03:00`; cualquier otro formato → `Problema`. Hashes y salts se copian como texto sin tocar.

### D3 — Validación previa (todo antes de conectar para escribir)

`Problema(tabla, id, motivo)`; se reportan **todos**: CHECK de cada columna (largos, rangos, claves `^[a-z0-9]+(-[a-z0-9]+)*$`, claves de chequeo final, `ajuste` ⇔ stock anterior/nuevo), unicidad con `str.lower()` (catálogos, `servicio_chequeos`, `orden_procesos`, `orden_servicio_chequeos`), `\x00`, `PRAGMA foreign_key_check`, `fecha_egreso >= fecha_ingreso`, fechas interpretables. El informe identifica filas por tabla+id, nunca vuelca hashes ni salts.

### D4 — Flujo de ejecución

1. Abrir origen en solo lectura → verificar esquema → leer → validar. Con problemas: informe y salida ≠ 0.
2. Tamaño del payload; si supera `--tope-mb` → aborta (Q4), sin partir la copia.
3. Conectar al destino con `SUPABASE_URL`/`SUPABASE_KEY`; `resumen_datos()`; si hay filas operativas o catálogos distintos del seed → se niega ("usá un proyecto recién creado").
4. Mostrar identificador del proyecto (subdominio de la URL), conteos por tabla y tamaño. `--simular` termina acá.
5. Confirmación: el operador escribe el identificador del proyecto; si no coincide, no se escribe.
6. `rpc('importar_datos', {p_datos})` — una transacción: `lock table … in exclusive mode` de las 13 tablas; re-chequeo de destino vacío dentro de la transacción; borrado de los catálogos sembrados; `insert … overriding system value` en orden FK `usuarios → categorias → productos → procesos → servicios_generales → servicio_chequeos → ordenes → orden_items → orden_procesos → orden_servicio → orden_servicio_chequeos → orden_chequeo_final → movimientos`; `setval(pg_get_serial_sequence(t, 'id'), greatest(max(id), 1), max(id) is not null)` por tabla con identity; devuelve conteos. Cualquier error → rollback total.
7. Verificación: `resumen_datos()` vs. `resumir(origen)` (filas por tabla, `sum(stock)`, `sum(orden_items.cantidad)`, `sum(movimientos.cantidad)`, max id). Diferencia → error con detalle.

### D5 — Herramientas de operador vs. "No hay CLI" (Q9)

Decisión (delegada por el usuario al orquestador, 2026-11-30): los comandos `python -m inventario.herramientas.*` (seed del admin en C-07, migración en C-07b) son **herramientas de mantenimiento que el dueño corre una vez**, no una CLI para operar inventario u órdenes día a día; por eso **no contradicen** la decisión del 2026-11-19 "No hay CLI" (DD-12), que trata de no operar el negocio desde una terminal. Al archivar se agrega la aclaración a KB 09.

### D6 — Tests (Strict TDD, sin mocks de base)

- `tests/test_migracion_origen.py` (sin red, siempre): SQLite `:memory:` o temporal construido con `inicializar_esquema` + filas legadas insertadas a mano (created_at UTC, "Ñandú"/"ñandú", fecha `ayer`, NUL, FK huérfana con `foreign_keys=OFF`); solo lectura; esquema viejo sin `orden_chequeo_final`; conversión; resumen; tope.
- `tests/test_migracion_supabase.py` (proyecto de prueba de C-07, skip sin `SUPABASE_TEST_*`, **bloqueante en verify**): `importacion.sql` aplicado en prueba; importación completa; negativa con destino con datos; catálogos sembrados reemplazados; segunda ejecución sin duplicados; fila inválida al final → destino intacto; ids nuevos > máximo; login por API con backend `supabase` y la contraseña del origen; orden idéntica a la de SQLite; verificación posterior; CLI sin confirmación no escribe; salida sin clave ni hashes.

### D7 — Seguridad (aplica S5, S6 y S8 de C-07 D9) — **Aprobadas por el usuario (2026-11-30)**

- **S5 (parte migración) — Clave secreta exclusiva** para la migración (Q6): el usuario crea una clave `sb_secret_…` nueva en el proyecto de producción, la usa solo para correr la herramienta y la **revoca** al terminar. La app sigue con su propia clave.
- **S6 — `importar_datos` temporal**: se aplica justo antes de migrar y se hace `drop function` después; `resumen_datos()` (solo conteos) puede quedar.
- **S8 — Datos sensibles en tránsito**: el payload (hashes PBKDF2, teléfonos de clientes) viaja por HTTPS directo a Supabase, nunca se escribe a disco ni se loguea; la simulación tampoco lo vuelca.

## Risks / Trade-offs

- [`str.lower()` de Python ≠ `lower()` de Postgres en casos raros (p. ej. `İ`)] → si la base rechaza, el todo-o-nada deja el destino intacto y el error nombra la fila.
- [Uso de la app local durante/después de migrar → divergencia] → frenar la app, backup, migrar desde la copia y pasar a `INVENTARIO_BACKEND=supabase`; `dev-local.db` queda como histórico.
- [`statement_timeout` del rol] → volumen chico (~55 productos); el simulacro informa tamaño.
- [Ejecución accidental contra producción desde un agente] → la regla del change lo prohíbe; los tests usan `SUPABASE_TEST_*` y se niegan si coincide con `SUPABASE_URL`; la confirmación exige escribir el identificador del proyecto.

## Migration Plan

Ver tareas del grupo 5 (manual, usuario). Rollback: el origen nunca cambia; ante cualquier problema se sigue con `INVENTARIO_BACKEND=sqlite`, se recrea el proyecto de producción y se reintenta.

## Open Questions

Todas cerradas (2026-11-30): Q2 origen = `dev-local.db` (con `--origen` obligatorio igual); Q4 abortar sobre el tope (5 MB); Q6 clave exclusiva revocada al terminar; Q7 sin `--reemplazar-destino`, se recrea el proyecto; Q8 sin backups `.bak-*`; Q9 ver D5. (Q1, Q3 y Q5 en C-07.)

## UI Mockups

- Design system revision: 2
- Decision: no (no UI) (2026-11-30)
- Mockups: —
- Approval: —
- Preview: —
- Visual verify: —
