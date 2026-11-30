# Design — paso-6-migracion-supabase (C-07)

> Dividido el 2026-11-30 (Q1): este change es el backend Supabase; la migración de datos reales está en `paso-6b-migracion-datos-supabase` (C-07b), que depende de este.

## Context

Ver `proposal.md` (Why). Estado observado (C-01..C-06j archivados, `main` limpio):

- **Contratos** (`inventario/repositories/base.py`): 8 ABC — `UsuarioRepository`, `ProductoRepository`, `CategoriaRepository`, `ProcesoRepository`, `ServicioGeneralRepository`, `StockRepository` (ingreso, egreso, `dar_de_alta`, `modificar` en lote), `MovimientoRepository.listar`, `OrdenRepository` (`crear`, `listar`, `productos_en_ordenes`, `productos_usados`, `existe_numero`, `editar`, `borrar`). Los docstrings ya anticipan las RPC (`crear_orden`, `editar_orden` con `SELECT … FOR UPDATE`, `borrar_orden`, `productos_en_ordenes`, `productos_usados`).
- **Única implementación**: `inventario/repositories/sqlite_repo.py` (1465 líneas). Esquema en `_ESQUEMA_PLANTILLA` + migraciones aditivas (`_migrar_movimientos`, `_migrar_productos_categoria`, `_crear_procesos`, `_crear_servicios_generales`, `_migrar_datos_precios_orden`, `_crear_chequeo_final`) y `NORMALIZAR_FECHAS_SQL`. Transacciones con `BEGIN IMMEDIATE` (`_transaccion`). 13 tablas.
- **Composition root**: `inventario/api/dependencies.py` instancia `Sqlite*Repository(conn)` con una conexión por request; `inventario/api/app.py` (`lifespan`) llama `inicializar_base` (esquema + `sembrar_admin`) y guarda `app.state.ruta_db`. `usuario_de_sesion` usa `SqliteUsuarioRepository`.
- **Config** (`inventario/config.py`): `INVENTARIO_DB_PATH` (default `inventario.db`), `ADMIN_DEFAULT_PASSWORD`, `SECRET_KEY`, `SESSION_HTTPS_ONLY`. En la raíz existe `dev-local.db` (+ backups `.bak-5h`, `.bak-5i`), gitignored, que es la base que el usuario usa de verdad (confirmado por el usuario, Q2; no se abrió). Este change no la toca.
- **Requirements**: `fastapi`, `uvicorn`, `itsdangerous`, `python-dotenv`; dev: `httpx`. No está `supabase`.
- **Datos legados observados en el código** (relevantes para la paridad y para C-07b): `usuarios.created_at` usa `DEFAULT CURRENT_TIMESTAMP` (UTC, `YYYY-MM-DD HH:MM:SS`, **sin offset**) porque `SqliteUsuarioRepository.crear` no lo setea; `ordenes.created_at` lo escribe la app con `-03:00` pero tiene el mismo default; `movimientos.fecha` se normaliza a `-03:00` al arrancar y las filas no interpretables quedan intactas (solo se avisa); unicidades `COLLATE NOCASE` (SQLite pliega solo ASCII); `ORDER BY nombre` usa la colación BINARY de SQLite.
- **supabase-py** (context7, rama v3): `create_client(url, key, …)` síncrono; `client.rpc("fn", {args}).execute()`; errores como `postgrest.exceptions.APIError` con `code`, `message`, `details`, `hint`. Reconoce claves nuevas `sb_secret_…` y las legadas JWT `service_role`.

## Goals / Non-Goals

**Goals:**
- Segundo backend con **paridad observable** (datos, orden, errores, mensajes) verificada por la **misma** batería de tests contra ambos.
- Todas las operaciones multi-tabla todo-o-nada en Postgres, sin carreras de stock.
- Base cerrada a cualquier cliente que no sea el backend.
- Cero cambios en `domain/` y `services/`.

**Non-Goals:**
- Despliegue, `api/index.py`, `vercel.json` (C-08). Supabase Auth, Realtime, Storage.
- Migración de datos reales (C-07b).
- Migraciones de esquema versionadas con Supabase CLI (el esquema se aplica a mano; Q5).
- Optimizar rendimiento más allá del volumen de un taller chico.

## Decisions

### D1 — Esquema `supabase/schema.sql`, aplicado a mano, en una transacción

Un único script (`begin; … commit;`) que el usuario pega en el SQL Editor de un proyecto **vacío**. No es idempotente a propósito: si las tablas existen falla sin tocar nada (evita "resembrar" catálogos borrados, mismo criterio que C-06e/f/g: seed solo al crear).

Mapeo de tipos SQLite → Postgres:

| SQLite | Postgres |
|---|---|
| `id INTEGER PRIMARY KEY` | `id bigint generated always as identity primary key` |
| `activo`/`personalizado` 0/1 | `boolean not null` |
| `stock`, `cantidad`, `posicion`, `stock_anterior/nuevo` | `integer` con los mismos CHECK (`>= 0` / `> 0` / `>= 1`) |
| `precio_centavos` | `bigint check (precio_centavos between 0 and 99999999999)` |
| `fecha` de orden, `fecha_ingreso/egreso` | `date` (+ CHECK `fecha_egreso >= fecha_ingreso`) |
| `created_at`, `movimientos.fecha` | `timestamptz not null default now()` |
| `UNIQUE … COLLATE NOCASE` | `create unique index … (lower(nombre))` (y `(servicio_id, lower(nombre))`, `(orden_id, lower(nombre))`) |
| `clave` con GLOB | `check (char_length(clave) between 1 and 30 and clave ~ '^[a-z0-9]+(-[a-z0-9]+)*$')` |
| `orden_chequeo_final.clave IN (…)` | mismo `CHECK`, generado desde `CHEQUEO_FINAL` (un test compara ambos) |
| CHECK de `movimientos` (`ajuste` ⇔ stock anterior/nuevo, `cantidad = abs(nuevo-anterior)`) | idénticos |

FKs con los mismos `on delete cascade` (`orden_items`, `orden_procesos`, `orden_servicio`, `orden_servicio_chequeos`, `orden_chequeo_final`, `servicio_chequeos`). Índices: los de SQLite (`ordenes.fecha`, `orden_items.producto_id`, `movimientos.producto_id`, `movimientos.fecha`) más los FK que Postgres no indexa solo (`movimientos.usuario_id`, `ordenes.usuario_id`, `productos.categoria_id`). Función `esquema_version()` que devuelve `1` (la usa el arranque, D5).

Alternativa: `create table if not exists` idempotente → descartada: el seed condicional "solo al crear" en SQL puro es frágil y un esquema a medio aplicar sería peor que un error claro.

### D2 — Atomicidad: funciones PL/pgSQL vía RPC (DD-06)

| Contrato | RPC | Bloqueos / notas |
|---|---|---|
| `StockRepository.registrar_ingreso` | `ingresar_stock(p_codigo, p_cantidad, p_nombre, p_usuario_id, p_fecha)` | `for update` del producto |
| `registrar_egreso` | `egresar_stock(...)` | `update … where stock >= p_cantidad` + `found` |
| `dar_de_alta` | `alta_producto(..., p_categoria)` | `on conflict` → `producto_duplicado` |
| `modificar` (lote) | `modificar_stock(p_lineas jsonb, p_usuario_id, p_fecha)` | `for update` de todos los productos **ordenados por id** |
| `OrdenRepository.crear` | `crear_orden(p_numero, p_fecha, p_items jsonb, p_usuario_id, p_creada_en, p_procesos jsonb, p_servicio jsonb, p_datos jsonb, p_chequeo_final jsonb)` | `for update` por id; reúne **todos** los ausentes y faltantes antes de escribir |
| `editar` | `editar_orden(p_numero, …, p_conservar_servicio)` | `for update` de la orden y de la unión de productos por id |
| `borrar` | `borrar_orden(p_numero, p_reintegrar)` | devuelve reintegros |
| `ServicioGeneralRepository.crear/modificar` | `guardar_servicio_general(p_clave, p_nombre, p_chequeos jsonb, p_crear boolean)` | |
| `OrdenRepository.listar` | `listar_ordenes(p_numero, p_desde, p_hasta)` → `jsonb` | un viaje; orden `fecha desc, id desc`, componentes por `codigo collate "C"` |
| `MovimientoRepository.listar` | `listar_movimientos(p_codigo, p_desde, p_hasta)` | `fecha desc, id desc` |
| `productos_en_ordenes` / `productos_usados` | homónimas | `cantidad desc, codigo collate "C"` |

Cada RPC devuelve `jsonb` con la entidad resultante para que el repositorio arme el mismo objeto de dominio que SQLite (un solo viaje por operación). Los services ya validaron formato; las RPC validan **estado** (existencia, stock, duplicados) y, por paridad con KB 04, que precios y cantidades en `jsonb` sean números enteros (`jsonb_typeof = 'number'` y sin parte decimal): un `"10"` texto se rechaza igual que en SQLite estricto.

**Protocolo de errores**: `raise exception using errcode = 'P0001', message = '<codigo>', detail = '<json>'` con códigos cerrados (`orden_duplicada`, `orden_no_encontrada`, `productos_no_encontrados {codigos}`, `stock_insuficiente {codigo, disponible, solicitado}`, `stock_insuficiente_orden {faltantes}`, `productos_inexistentes {codigos}`, `nombre_requerido`, `producto_duplicado`, `producto_no_encontrado`, `servicio_sin_conservar`, `servicio_duplicado {campo, valor}`, `servicio_no_encontrado`). El repositorio traduce `APIError(code='P0001')` a la excepción de dominio con los **mismos argumentos** que SQLite (los mensajes en español los arma el dominio, no SQL). Cualquier otro error sube tal cual (500), sin el cuerpo de la request en el log.

Alternativas: (a) varias llamadas REST encadenadas → sin transacción, viola regla dura 3; (b) conexión Postgres directa (`psycopg`) con transacciones desde Python → otra dependencia y otro secreto (password de la DB) y problemas de conexiones en serverless; descartada.

### D3 — Operaciones de una fila por la API de tablas

Sin RPC (KB 04): usuarios (`obtener_por_username`, `obtener_por_id`, `crear`), categorías y procesos (crear, renombrar, borrar), borrar servicio general (cascade), baja de producto (`update … eq(codigo) eq(activo, true)` con `returning`). `23505` → `*Duplicada` distinguiendo clave/nombre con una lectura posterior (como SQLite); `23503` al borrar categoría → `CategoriaEnUso(clave, usados)` contando productos. Borrar categoría cuenta antes y borra después; si otra request asigna la categoría entre medio, el `23503` cubre la carrera.

**Orden de los listados** (corregido en el apply, 2026-11-30): PostgREST no permite elegir colación y, contra lo que decía la primera versión de este texto, SQLite **no** ordena los catálogos con BINARY: `categorias.nombre`, `procesos.nombre` y `servicios_generales.nombre` están declarados `COLLATE NOCASE`, y `ORDER BY nombre` usa esa colación (sin distinguir A-Z/a-z ASCII; los caracteres no ASCII quedan por código). Los repositorios de catálogo ordenan **en Python** por `(nombre con A-Z plegado a minúsculas, clave)`, que da la misma secuencia ("aceite2" entre "Aceite" y "Bujías"; "ñandú" al final). Lo que sí es BINARY: `productos.codigo` (inactivos, reportes, componentes de órdenes, reintegros), que las RPC ordenan con `collate "C"` o el repositorio con `sorted` de `str`. `listar_activos` no ordena en SQLite (orden de inserción); aquí sale por `id` y el service ya ordena en Python. Además, SQLite **reutiliza** el id más alto tras borrar (`INTEGER PRIMARY KEY` sin AUTOINCREMENT); "los ids no se reutilizan" es una garantía propia de Supabase (identity), no un escenario de paridad.

### D4 — Selector y composition root (sin tocar services)

- `config.backend()` lee `INVENTARIO_BACKEND` (`sqlite` por defecto; inválido → `RuntimeError` con los valores válidos). `config.supabase_url()` / `config.supabase_key()` devuelven `None` si faltan; nunca se loguean.
- `inventario/repositories/fabrica.py`: `Repositorios` (bundle con los 8 repos) + `repositorios_sqlite(conn)` y `repositorios_supabase(cliente)`. `supabase` se importa **solo** dentro de `supabase_repo.py`, y este solo se importa con backend `supabase` (local sin red sigue funcionando y los tests SQLite no dependen del paquete).
- `api/dependencies.py`: `get_repositorios` (SQLite: abre/cierra la conexión por request como hoy; Supabase: reutiliza `app.state.cliente_supabase`, un cliente por proceso) y cada `get_*_service` toma los repos del bundle. `usuario_de_sesion` usa `repos.usuarios`.
- `app.py`: `crear_app(..., backend=None)`; el lifespan con SQLite hace lo de hoy; con Supabase crea el cliente, llama `esquema_version()` (si falla: "Falta aplicar supabase/schema.sql…" sin secretos) y **no** siembra (D6).

### D5 — Fechas y zona horaria

Postgres guarda `timestamptz` (instante). El repositorio envía `fecha.isoformat()` (siempre con `-03:00`, como `_fecha_a_texto`) y al leer hace `datetime.fromisoformat(...).astimezone(ZONA_AR)` → mismas salidas que SQLite. Filtros `desde`/`hasta` de movimientos: `fecha >= 'desde T00:00:00-03:00'` y `< '(hasta+1) T00:00:00-03:00'` (mismo criterio que el texto ISO de SQLite). Fechas de orden son `date`, sin zona.

### D6 — Seed del admin por script

`python -m inventario.herramientas.sembrar_admin`: exige `INVENTARIO_BACKEND=supabase`, URL/KEY y `ADMIN_DEFAULT_PASSWORD` (DD-07; nunca se genera ni se imprime una contraseña en Supabase); reutiliza `sembrar_admin` del service con el `SupabaseUsuarioRepository`. **No se corre en producción si se van a migrar datos** (el `admin` viene del origen y C-07b exige destino vacío). Es una herramienta de operador de un solo uso, no una CLI de operación (Q9, decisión registrada; aclarar en KB 09 al archivar).

### D7 — Estrategia de tests (Strict TDD, sin mocks de base)

- **Contrato compartido**: `tests/contrato_repositorios.py` define mixins con los escenarios de cada contrato (no es `test_*.py`, así no se descubre solo). `tests/test_contrato_sqlite.py` los corre con SQLite `:memory:` (siempre). `tests/test_contrato_supabase.py` los corre contra el **proyecto Supabase de prueba**, con `@skipUnless(SUPABASE_TEST_URL y SUPABASE_TEST_KEY)` y mensaje explícito al omitirse. Los tests SQLite existentes (`test_sqlite_*`) no se tocan; se migran al contrato solo los escenarios de comportamiento observable (no los de migración SQLite).
- **Aislamiento**: el proyecto de prueba tiene además `supabase/test_reset.sql` con `_test_reiniciar()` (truncate de todas las tablas `restart identity cascade` + reseed de catálogos), que se llama en `setUp`. Esa función **no existe** en producción, así que un test mal configurado contra producción falla en el primer `setUp` sin borrar nada. Además el helper se niega si `SUPABASE_TEST_URL == SUPABASE_URL`.
- **Concurrencia**: un test de contrato lanza dos egresos simultáneos (hilos) y comprueba que uno solo confirma.
- **Seguridad**: con `SUPABASE_TEST_ANON_KEY` (opcional) un test verifica que la clave pública no lee tablas ni ejecuta RPC (spec "Acceso a la base solo desde el backend").
- **API**: `TestClient` con backend `supabase` apuntado al proyecto de prueba para un recorrido corto (login, ingreso, orden, edición, borrado), skip igual que arriba. Selector y arranque (valor inválido, variables faltantes, esquema ausente) se testean sin red.
- La infraestructura de prueba (`tests/supabase_prueba.py`, `_test_reiniciar`) la reutiliza C-07b para los tests de migración.

Entorno de prueba decidido (Q3): **segundo proyecto Supabase en la nube**. Alternativa descartada: Supabase local con Docker (`supabase start`).
Alternativa descartada: mockear el cliente (lo sugiere `python-testing-patterns`) → prohibido por la regla dura 4 y no prueba las RPC.

### D8 — Migración de datos → C-07b

Se movió a `paso-6b-migracion-datos-supabase` (Q1). Este change solo deja lo que C-07b necesita: el esquema (D1), el protocolo de RPC y privilegios (D2, D9), el selector y la config (D4) y el proyecto de prueba con su helper (D7).

### D9 — Decisiones de seguridad (governance CRÍTICO) — **Aprobadas por el usuario (2026-11-30)**

- **S1 — Clave**: `SUPABASE_KEY` = clave **secreta** del proyecto (formato nuevo `sb_secret_…` preferido; la JWT legada `service_role` también sirve). Solo en `.env` local (gitignored) y en variables de Vercel (C-08). Nunca en `static/`, logs, respuestas, artefactos ni tests. El backend no expone la URL de Supabase al navegador.
- **S2 — RLS sin políticas en las 13 tablas** (resuelve PA-07 por "sí", actualiza DD-05): la clave secreta lo saltea; cualquier clave pública queda sin filas. Defensa en profundidad si alguna vez se filtra la publishable/anon.
- **S3 — Privilegios**: `revoke all on all tables/sequences/functions in schema public from anon, authenticated, public`; `alter default privileges … revoke …` para objetos futuros; `grant execute` de cada función solo a `service_role`. Sin esto, PostgREST expone por defecto toda función de `public` a `anon`.
- **S4 — Funciones `security invoker` con `set search_path = ''`** y nombres calificados (`public.productos`). Ninguna `security definer` (no hace falta: corre como `service_role`).
- **S5 — Claves**: la app y el seed del admin usan `SUPABASE_KEY`; la migración de C-07b usa una **clave secreta exclusiva**, revocada al terminar (Q6; se implementa en C-07b).
- **S6 — `importar_datos` es temporal** (se implementa en C-07b): vive en `supabase/importacion.sql`, se aplica justo antes de migrar y se borra después; nunca forma parte de `schema.sql`.
- **S7 — Proyecto de prueba separado** con sus propias claves (`SUPABASE_TEST_*`), sin datos reales; `_test_reiniciar()` solo existe ahí; los tests se niegan si la URL de prueba es la de producción.
- **S8 — Datos sensibles en tránsito** (se aplica en C-07b): el payload de migración (hashes PBKDF2, teléfonos de clientes) viaja por HTTPS directo a Supabase y nunca se escribe a disco ni se loguea.
- **S9 — Sin contraseñas de la DB**: no se usa conexión Postgres directa ni `DATABASE_URL`, así que no hay un segundo secreto que proteger.

### D10 — Paquete y versiones

`supabase==<última 2.x estable al momento del apply>` fijada en `requirements.txt` (la rama `main` es v3 con API de `create_client` cambiada; se fija la que se instale y se testea). Se verifica con context7 en el apply. `httpx` ya es transitivo.

**Elegida en el apply (2026-11-30): `supabase==2.34.1`** (última 2.x estable; instala en Python 3.14.7). Verificado con context7 y en el venv: `create_client(url, key)` síncrono, `client.rpc("fn", {params}).execute()` (`.data`), `postgrest.exceptions.APIError` con `.code`, `.message`, `.details`, `.hint`. Dependencias transitivas (postgrest, realtime, storage3, supabase-auth, supabase-functions) quedan en 2.34.1 por pin del paquete.

## Risks / Trade-offs

- [Lógica duplicada en PL/pgSQL y Python] → la batería de contrato compartida es el guardián de paridad; cada RPC tiene sus escenarios en ambos backends.
- [Contract tests de Supabase omitidos por falta de credenciales → paridad sin probar] → el verify **exige** correrlos con el proyecto de prueba; un skip en verify es bloqueante.
- [`lower()` de Postgres ≠ `NOCASE` de SQLite (Unicode)] → Postgres es más estricto: un alta que SQLite aceptaba ("ñandú" junto a "Ñandú") da 409 en Supabase (aceptable, más correcto); C-07b lo valida antes de migrar.
- [Latencia: una RPC por operación vía HTTPS] → aceptable para el volumen; listados en una sola RPC.
- [Cliente compartido entre hilos del threadpool] → el cliente sync de supabase-py usa `httpx.Client` (thread-safe para requests); el test de concurrencia lo cubre.
- [La clave secreta saltea RLS: si se filtra, compromete toda la base] → S1/S5/S7; rotación documentada en el README de C-08.

## Migration Plan

1. Usuario: crea el proyecto Supabase **de prueba**, aplica `supabase/schema.sql` y `supabase/test_reset.sql` (y re-aplica `schema.sql` cuando el apply agregue RPC), carga `SUPABASE_TEST_*` en `.env`.
2. Apply + verify con la suite completa en ambos backends (sin skips de Supabase).
3. El proyecto de **producción** se crea y recibe `schema.sql` recién en C-07b (migración) / C-08 (despliegue); este change no conecta a producción.

**Rollback**: `INVENTARIO_BACKEND` sin definir (o `sqlite`) deja la app exactamente como antes; nada de los datos locales cambia.

## Open Questions

Todas cerradas por el usuario (2026-11-30):

- **Q1 — Dividir**: sí. Este change = C-07a (nombre histórico `paso-6-migracion-supabase`); migración en `paso-6b-migracion-datos-supabase` (C-07b), que depende de este; C-08 depende de C-07b.
- **Q2 — Origen**: `dev-local.db` de la raíz (se aplica en C-07b, con `--origen` igualmente obligatorio).
- **Q3 — Entorno de prueba**: segundo proyecto Supabase en la nube.
- **Q4 — Tope del payload**: abortar si se supera (C-07b; base chica, ~55 productos).
- **Q5 — Esquema**: `schema.sql` aplicado a mano en el SQL Editor (sin Supabase CLI).
- **Q6 — Clave exclusiva para migrar**, revocada al terminar (C-07b).
- **Q7 — Sin `--reemplazar-destino`**: un destino con datos se resuelve recreando el proyecto (C-07b).
- **Q8 — Backups `.bak-*`**: no se migran (C-07b).
- **Q9 — Herramientas de operador**: se mantienen los comandos `python -m inventario.herramientas.*` (seed aquí, migración en C-07b). Decisión: son herramientas de mantenimiento que el dueño corre una vez, no una CLI de operación diaria, así que no contradicen "No hay CLI" (2026-11-19, que trata de no operar inventario/órdenes desde una terminal). Nota en KB 09 al archivar.

## UI Mockups

- Design system revision: 2
- Decision: no (no UI) (2026-11-30)
- Mockups: —
- Approval: —
- Preview: —
- Visual verify: —
