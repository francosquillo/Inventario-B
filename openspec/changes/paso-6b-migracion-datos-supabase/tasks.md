# Tasks

> **GATE: el apply NO empieza hasta que** (a) C-07 (`paso-6-migracion-supabase`) esté archivado y el usuario diga "Continuar"; (b) el proyecto Supabase **de prueba** de C-07 siga disponible con `SUPABASE_TEST_URL`/`SUPABASE_TEST_KEY` en `.env`. Decisiones de seguridad S5/S6/S8 aprobadas por el usuario el 2026-11-30. Sin UI: `Decision: no (no UI)`.
>
> **Strict TDD**: RED → GREEN → TRIANGULATE → REFACTOR, cada test visto en rojo antes del código. Los tests de Supabase se omiten sin credenciales de prueba, pero **en verify un skip es bloqueante**.
>
> **Comando** (desde la raíz): `.venv/Scripts/python -m unittest discover -s tests -t .`; un módulo: `.venv/Scripts/python -m unittest tests.test_<modulo> -v`.
>
> **Reglas duras**:
> - `unittest`, sin mocks de base ni del cliente Supabase (regla dura 4); sin dependencias nuevas; sin FastAPI en `herramientas/` (regla dura 1).
> - La copia es una sola transacción, todo o nada (regla dura 3).
> - **Nunca** leer, imprimir ni escribir `.env` ni valores de claves; nunca URLs/claves en código, tests, artefactos o logs (regla dura 2).
> - **Los agentes nunca conectan a la base de producción ni ejecutan la migración real; nunca abren ni modifican `dev-local.db`** (el grupo 5 es del usuario). Sin commits (regla dura 6).

## 0. Gate

- [x] 0.1 Decisiones de seguridad S5 (clave exclusiva), S6 (`importar_datos` temporal) y S8 (datos en tránsito) aprobadas por el usuario (2026-11-30)
- [ ] 0.2 C-07 archivado y "Continuar" del usuario
- [ ] 0.3 Proyecto Supabase de prueba disponible con `SUPABASE_TEST_URL`/`SUPABASE_TEST_KEY` en `.env` (lo confirma el usuario; el agente no lee `.env`)

## 1. Red de seguridad

- [ ] 1.1 Correr la suite completa (SQLite y proyecto de prueba) y anotar el baseline; si algo falla, detenerse y reportarlo como falla preexistente

## 1b. Observaciones pendientes del verify de C-07a (pedido del usuario, 2026-11-30)

- [ ] 1b.1 Test faltante (`tests/test_api_supabase.py`): con `INVENTARIO_BACKEND=supabase` y `INVENTARIO_DB_PATH` apuntando a una ruta temporal inexistente, arrancar la app y hacer un request (login + listado) → el archivo SQLite **no** se crea ni se abre. Es un test de caracterización (la conducta ya existe por construcción): verificarlo en rojo rompiendo la conducta a propósito y luego revertir
- [ ] 1b.2 ResourceWarning de `ssl.SSLSocket` sin cerrar en los tests de Supabase: correr con `-W error::ResourceWarning` (o `python -X dev`) para verlo en rojo; cerrar el cliente/sesión HTTP de supabase en `tearDown`/`tearDownClass` (o en el lifespan de la app si el cliente lo crea la app). Si el arreglo requiere tocar `supabase_repo.py`, mantener el cambio mínimo (un `cerrar()` en el cliente) con su test. Suite sin ResourceWarning

## 2. Lectura y validación del origen (puro, SQLite) — spec `migracion-datos-supabase` (Origen, Esquema, Validación) (design D1-D3)

- [ ] 2.1 RED (`tests/test_migracion_origen.py`): ruta inexistente → error que la nombra y no se crea archivo; origen abierto en solo lectura (un `INSERT` por la misma conexión falla); origen sin `orden_chequeo_final` → error que la nombra; verificar rojo
- [ ] 2.2 GREEN: `inventario/herramientas/origen_sqlite.py` (`abrir_solo_lectura`, `verificar_esquema`). Verde
- [ ] 2.3 RED→GREEN: `leer` + conversión de las 13 tablas (bool, `date`, `created_at` `2026-11-19 15:00:00` → `2026-11-19T12:00:00-03:00`, fechas con offset intactas); hashes y salts idénticos; el archivo de origen no cambia (mismo tamaño y hash de archivo antes/después)
- [ ] 2.4 RED→GREEN: `validar` reporta todos los problemas con tabla+id+motivo: "Ñandú"/"ñandú", fecha `ayer`, `\x00` en un nombre, FK huérfana, `fecha_egreso < fecha_ingreso`; origen válido → cero problemas
- [ ] 2.5 RED→GREEN: `resumir` (filas por tabla, `sum(stock)`, sumas de cantidades, max id) y `tamano_payload`; origen por encima del tope → error con tamaño y tope; ~55 productos con historial → por debajo de 5 MB; los textos de informe no contienen hashes ni salts
- [ ] 2.6 REFACTOR; suite verde

## 3. Importación y verificación (proyecto de prueba) — spec `migracion-datos-supabase` (Destino vacío, Todo o nada, Fidelidad, Secuencias, Verificación) (design D1, D4, D7)

- [ ] 3.1 RED (`tests/test_migracion_supabase.py`, skip sin credenciales): importar un origen completo (usuarios, catálogos propios, productos, órdenes con ítems/precios/procesos/servicio/datos/chequeo final, movimientos) → rojo
- [ ] 3.2 GREEN: `supabase/importacion.sql` (`importar_datos`, `resumen_datos`, `security invoker`, `search_path = ''`, grants solo `service_role`; el usuario lo aplica en el proyecto de prueba) y `migrar_a_supabase.importar(...)`. Verde
- [ ] 3.3 TRIANGULATE: destino con un producto → se niega sin escribir; catálogos sembrados → se reemplazan; segunda ejecución → se niega, sin duplicados; última fila de `orden_items` inválida forzada → destino sin cambios; orden nueva tras importar tiene id > máximo; login por API con backend `supabase` y la contraseña del origen; una orden por API idéntica a la de SQLite sobre el origen
- [ ] 3.4 RED→GREEN: verificación posterior compara `resumen_datos()` con `resumir(origen)` y reporta diferencias
- [ ] 3.5 RED→GREEN (sin red): `supabase/importacion.sql` sin `security definer`, con `revoke` a `anon`/`authenticated`/`public` y `search_path = ''`

## 4. CLI de operador — spec `migracion-datos-supabase` (Simulación, Tope, Salida sin secretos) (design D4, D5)

- [ ] 4.1 RED→GREEN: `--origen` obligatorio (sin default); `--simular` informa conteos y tamaño y el destino sigue vacío; sobre el tope aborta sin escribir
- [ ] 4.2 RED→GREEN: sin escribir el identificador del proyecto correcto no escribe; no existe opción de reemplazo (`--reemplazar-destino` → error de argumentos)
- [ ] 4.3 RED→GREEN: la salida completa (simulación, error y éxito) no contiene la clave, hashes ni salts (captura de stdout/stderr)
- [ ] 4.4 Suite completa verde con SQLite **y** con el proyecto de prueba (sin skips); `openspec validate paso-6b-migracion-datos-supabase --strict`; verify

## 5. Migración real a producción — MANUAL, la ejecuta el usuario (solo tras apply + verify y aprobación explícita)

> Ningún agente ejecuta estos pasos ni conecta a producción. El agente puede acompañar leyendo la salida que el usuario pegue.

- [ ] 5.1 Usuario: en el proyecto de **producción** (con `schema.sql` de C-07 aplicado y vacío, sin correr `sembrar_admin`), aplicar `supabase/importacion.sql`; crear una **clave secreta exclusiva** para la migración y ponerla como `SUPABASE_KEY` en `.env` (junto con `SUPABASE_URL`)
- [ ] 5.2 Usuario: frenar la app local; copiar `dev-local.db` → `dev-local.bak-6.db` y comprobar que ambos tienen el mismo tamaño (los `.bak-*` anteriores no se migran)
- [ ] 5.3 Usuario: `.venv/Scripts/python -m inventario.herramientas.migrar_a_supabase --origen dev-local.bak-6.db --simular`; revisar problemas, conteos y tamaño (si hay problemas: corregirlos en la app local sobre `dev-local.db` y volver a 5.2)
- [ ] 5.4 Usuario: aprobación explícita y migración real (mismo comando sin `--simular`), confirmando el identificador del proyecto; guardar la salida de verificación
- [ ] 5.5 Usuario: `drop function public.importar_datos(jsonb);` en producción; **revocar** la clave secreta de la migración y poner en `.env` la clave de la app
- [ ] 5.6 Usuario: `INVENTARIO_BACKEND=supabase` en `.env`; arrancar local y comprobar login con su contraseña, inventario, una orden y movimientos; desde acá no volver a cargar datos en `dev-local.db`. Si el destino quedó con datos parciales o hay que reintentar: recrear el proyecto (sin opción de reemplazo)

## 6. Archive (tras "Continuar")

- [ ] 6.1 Actualizar KB 04 (migración), 09 (DD nueva de migración + aclaración "herramientas de operador ≠ CLI", D5), 11 (Paso 6b) y `CHANGES.md` (C-07b `[x]`); sincronizar el resumen del roadmap de `CLAUDE.md`/`AGENTS.md` (19 changes, C-07b)
