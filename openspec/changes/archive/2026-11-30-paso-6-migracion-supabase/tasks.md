# Tasks

> **GATE: el apply NO empieza hasta que** (a) las decisiones de seguridad S1-S9 (`design.md` D9) estén aprobadas (cumplido el 2026-11-30) y Q1-Q9 respondidas (cumplido el 2026-11-30; split en C-07a/C-07b hecho); (b) exista el **proyecto Supabase de prueba** (segundo proyecto en la nube) y `SUPABASE_TEST_URL`/`SUPABASE_TEST_KEY` estén en `.env` (lo hace el usuario; ver 0.1-0.2). Sin UI: `Decision: no (no UI)`.
>
> La migración de datos reales (lectura de `dev-local.db`, `importacion.sql`, `migrar_a_supabase` y su ejecución manual) está en **C-07b** (`paso-6b-migracion-datos-supabase`), no en este change.
>
> **Strict TDD**: RED (test que falla por la razón correcta, ejecutado y visto en rojo) → GREEN (mínimo código) → TRIANGULATE (cada caso nuevo primero) → REFACTOR (verde tras cada paso). Los tests de Supabase se omiten sin credenciales de prueba, pero **en verify un skip es bloqueante**.
>
> **Comando** (desde la raíz): `.venv/Scripts/python -m unittest discover -s tests -t .`; un módulo: `.venv/Scripts/python -m unittest tests.test_<modulo> -v`.
>
> **Reglas duras**:
> - `unittest` solamente; **sin mocks de base ni del cliente Supabase**: SQLite real (`:memory:`/temporal) y el proyecto Supabase **de prueba** (regla dura 4).
> - Solo se agrega `supabase` (versión fijada) a `requirements.txt`; sin imports de FastAPI en `domain/`, `services/`, `repositories/`, `herramientas/`; **`domain/` y `services/` no se modifican** (regla dura 1).
> - Toda operación multi-tabla es una RPC todo-o-nada (regla dura 3).
> - **Nunca** leer, imprimir ni escribir `.env` ni valores de claves; nunca URLs/claves en código, tests, artefactos o logs; `.env.example` solo nombres (regla dura 2).
> - **Los agentes nunca conectan a la base Supabase de producción**; **nunca** abren ni modifican `dev-local.db`. Sin commits (regla dura 6).

## 0. Prerrequisitos del usuario (antes del apply)

- [x] 0.1 Crear el **segundo proyecto Supabase en la nube, de prueba** (sin datos reales) y, cuando se pida en 2.x, aplicar `supabase/schema.sql` y `supabase/test_reset.sql` en su SQL Editor
- [x] 0.2 Cargar en `.env` (a mano, el agente no lo lee) `SUPABASE_TEST_URL`, `SUPABASE_TEST_KEY` (clave secreta del proyecto de prueba) y opcional `SUPABASE_TEST_ANON_KEY` (clave pública, para el test de acceso)
- [x] 0.3 Q1-Q9 respondidas y S1-S9 aprobadas por el usuario (2026-11-30)

## 1. Red de seguridad

- [x] 1.1 Correr la suite completa y anotar el baseline (`Ran N tests … OK`, omitidos por Node); si algo falla, detenerse y reportarlo como falla preexistente
- [x] 1.2 Verificar con context7 la API vigente de supabase-py (versión a fijar, `create_client`, `rpc`, `APIError`) y anotar la versión elegida en `design.md` D10

## 2. Esquema Postgres — spec `backend-supabase` (Esquema, Identificadores, Acceso) (design D1, D9)

- [x] 2.1 RED (`tests/test_esquema_supabase_sql.py`, sin red): el texto de `supabase/schema.sql` declara las 13 tablas, `enable row level security` en las 13, `revoke` a `anon`/`authenticated`/`public`, ninguna `security definer`, `set search_path = ''` en cada función y el CHECK de `orden_chequeo_final.clave` con exactamente las claves de `CHEQUEO_FINAL`; verificar rojo
- [x] 2.2 GREEN: escribir `supabase/schema.sql` (tablas, CHECK, FK, índices, seed de catálogos, `esquema_version()`, RLS, revokes/grants) y `supabase/test_reset.sql` (`_test_reiniciar()`). Verificar verde
- [x] 2.3 Usuario aplica ambos scripts en el proyecto de prueba (0.1)
- [x] 2.4 RED→GREEN (`tests/test_contrato_supabase.py`, grupo esquema; skip sin credenciales): catálogos sembrados; la base rechaza stock -1, precio `100000000000`, categoría duplicada por mayúsculas, clave `Motor`, chequeo final `lavado`; ids no reutilizados tras borrar; con `SUPABASE_TEST_ANON_KEY` la clave pública no lee `usuarios` ni ejecuta `crear_orden`
- [x] 2.5 Helper de tests `tests/supabase_prueba.py`: cliente de prueba, `_test_reiniciar()` en `setUp`, negativa si `SUPABASE_TEST_URL == SUPABASE_URL`; test de esa negativa (sin red)

## 3. Selector de backend y configuración — spec `backend-supabase` (Selección, Configuración) (design D4)

- [x] 3.1 RED (`tests/test_config.py`): `backend()` → `sqlite` sin variable o vacía, `supabase` con `supabase`, error con los valores válidos para `postgres`; `supabase_url()`/`supabase_key()` → `None` si faltan o vacías
- [x] 3.2 GREEN en `inventario/config.py`; TRIANGULATE (espacios, mayúsculas `SQLite` → decidir y documentar: se normaliza a minúsculas); REFACTOR
- [x] 3.3 `.env.example`: agregar `INVENTARIO_BACKEND`, `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_TEST_URL`, `SUPABASE_TEST_KEY`, `SUPABASE_TEST_ANON_KEY` **sin valores**; test estático que falla si alguna línea de `.env.example` tiene valor no vacío

## 4. Contrato compartido y fábrica — spec `backend-supabase` (Paridad) (design D4, D7)

- [x] 4.1 RED (`tests/contrato_repositorios.py` + `tests/test_contrato_sqlite.py`): mixins por contrato con una fábrica abstracta de repositorios; arrancar con Usuario y Categoría; correr contra SQLite `:memory:` → rojo porque no existe `repositorios_sqlite`
- [x] 4.2 GREEN: `inventario/repositories/fabrica.py` (`Repositorios`, `repositorios_sqlite(conn)`); verde con SQLite
- [x] 4.3 TRIANGULATE: completar los mixins con los escenarios observables de los `test_sqlite_*` existentes (stock, alta, modificación en lote, movimientos con filtros y orden, órdenes crear/listar/editar/borrar con procesos, servicio, datos, precios y chequeo, reportes, catálogos y orden de listado "aceite"/"Bujías"/"Zinc"); todos verdes con SQLite (no se borran los tests SQLite existentes)

## 5. Repositorios Supabase de una fila — spec `backend-supabase` (Paridad) (design D3)

- [x] 5.1 Agregar `supabase==<versión 1.2>` a `requirements.txt` e instalar en `.venv`
- [x] 5.2 RED: `tests/test_contrato_supabase.py` instancia los mixins de Usuario, Categoría, Proceso y Producto (baja) con `repositorios_supabase` → rojo
- [x] 5.3 GREEN: `SupabaseUsuarioRepository`, `SupabaseCategoriaRepository` (23505 clave/nombre, 23503 + conteo → `CategoriaEnUso`), `SupabaseProcesoRepository`, `SupabaseProductoRepository` (listar activos/inactivos, baja); orden en Python (D3). Verde contra el proyecto de prueba
- [x] 5.4 TRIANGULATE: renombrar a nombre existente, borrar inexistente, baja de inactivo, orden BINARY de listados

## 6. RPC de stock — spec `backend-supabase` (Atomicidad, Paridad, Fechas) (design D2, D5)

- [x] 6.1 RED: mixins de Stock y Movimientos contra Supabase → rojo
- [x] 6.2 GREEN: RPC `ingresar_stock`, `egresar_stock`, `alta_producto`, `modificar_stock`, `listar_movimientos` en `schema.sql` (usuario re-aplica en prueba) + `SupabaseStockRepository`/`SupabaseMovimientoRepository` con traducción de errores `P0001`. Verde
- [x] 6.3 TRIANGULATE: lote con un código inexistente → nada cambia; reactivación con ajuste; movimiento a las 23:30 -03:00 filtrado por día; `"10"` como cantidad en jsonb rechazado; **dos egresos concurrentes** de 2 sobre stock 3 → uno solo confirma

## 7. RPC de órdenes y servicios — spec `backend-supabase` (Atomicidad, Paridad) (design D2)

- [x] 7.1 RED: mixins de Orden y ServicioGeneral contra Supabase → rojo
- [x] 7.2 GREEN: `crear_orden`, `listar_ordenes`, `editar_orden` (`for update` ordenado por id), `borrar_orden`, `productos_en_ordenes`, `productos_usados`, `guardar_servicio_general` + `SupabaseOrdenRepository`/`SupabaseServicioGeneralRepository`. Verde
- [x] 7.3 TRIANGULATE: faltantes múltiples reportados juntos; edición con delta > 0 sobre inactivo → no encontrado; conservar servicio inexistente → `DatosInvalidos`; borrado con reintegro reactiva; ids nuevos > borrados; snapshots intactos al borrar un proceso/servicio del catálogo
- [x] 7.4 REFACTOR: un solo traductor de errores RPC → dominio; suite completa verde en ambos backends

## 8. Composition root y arranque — specs `backend-supabase` (Selección, Seed), `api-http` (Arranque) (design D4, D6)

- [x] 8.1 RED (`tests/test_api_backend.py`, sin red): `crear_app(backend="postgres")` falla con los valores válidos; backend `supabase` sin `SUPABASE_KEY` falla nombrando la variable y sin valores en el mensaje; backend `sqlite` sigue igual (suite de API existente verde)
- [x] 8.2 GREEN: `dependencies.py` (`get_repositorios`, services desde el bundle, `usuario_de_sesion` con `repos.usuarios`) y `app.py` (lifespan por backend, `esquema_version()`, sin seed en Supabase)
- [x] 8.3 TRIANGULATE (con proyecto de prueba): arranque cuya verificación de esquema no encuentra la función (se simula pasando un nombre de función inexistente a la verificación, que es un parámetro interno) → error "falta aplicar el esquema" sin la clave; recorrido `TestClient` login → ingreso → orden → edición → borrado → movimientos con backend `supabase`; ningún log ni respuesta contiene la clave (captura de logs)
- [x] 8.4 RED→GREEN `inventario/herramientas/sembrar_admin.py`: sin `ADMIN_DEFAULT_PASSWORD` → error sin crear; con variable crea `admin` con hash PBKDF2; segunda vez no cambia la contraseña (contra proyecto de prueba)
- [x] 8.5 Guarda estática: `static/` no contiene `supabase`, `SUPABASE_` ni `sb_` (test)

## 9. Cierre técnico

- [x] 9.1 Suite completa verde con SQLite **y** con el proyecto de prueba (sin skips de Supabase); anotar conteos
- [x] 9.2 `openspec validate paso-6-migracion-supabase --strict`
- [x] 9.3 Verify (`openspec-verify`): specs vs. implementación, paridad, revokes/RLS revisados en el proyecto de prueba, `git status` sin `.env` ni bases; checklist de seguridad S1-S4, S7, S9 (S5/S6/S8 se verifican en C-07b)

## 10. Archive (tras "Continuar")

- [x] 10.1 Actualizar KB 02, 04 (paridad, tipos), 08 (seguridad, variables), 09 (DD-05: RLS sin políticas; aclaración "herramientas de operador ≠ CLI", Q9), 10 (PA-07 resuelta), 11 (Paso 6) y `CHANGES.md` (C-07 `[x]`); sincronizar el resumen del roadmap de `CLAUDE.md`/`AGENTS.md` (19 changes, C-07b)
