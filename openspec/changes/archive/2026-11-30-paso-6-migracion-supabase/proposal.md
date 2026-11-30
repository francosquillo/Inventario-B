# Proposal — paso-6-migracion-supabase (C-07)

> Nombre histórico: el change entrega el **backend Supabase**. La migración de los datos reales se separó a **C-07b** (`paso-6b-migracion-datos-supabase`) a pedido del usuario (Q1, 2026-11-30).

## Why

Hoy toda la app (C-01..C-06j) persiste en un archivo SQLite local; para desplegar en Vercel (C-08) la base tiene que vivir en un servidor gestionado. Este change agrega **Supabase (PostgreSQL)** como segundo backend de datos detrás de los mismos contratos de repositorio, con paridad de comportamiento con SQLite y las operaciones multi-tabla atómicas como funciones RPC (regla dura 3, DD-06). Es la base sobre la que C-07b migra los datos reales del usuario.

Governance **CRÍTICO**: maneja la clave secreta (`service_role`) de Supabase y define quién puede leer y escribir la base. Las decisiones de seguridad S1-S9 (`design.md` D9) fueron aprobadas por el usuario el 2026-11-30.

## What Changes

- **Esquema Postgres** (`supabase/schema.sql`, aplicado a mano por el usuario en el SQL Editor): las **13** tablas actuales (`usuarios`, `categorias`, `productos`, `ordenes`, `orden_items`, `movimientos`, `procesos`, `orden_procesos`, `servicios_generales`, `servicio_chequeos`, `orden_servicio`, `orden_servicio_chequeos`, `orden_chequeo_final`) con las mismas PK, FK, UNIQUE y CHECK que SQLite (ids `bigint` identity que nunca se reutilizan, `timestamptz`, `boolean`, `date`, precios `bigint` en centavos), índices sobre FK y seed de catálogos (`motor`/`aceite`/`filtro`, tres procesos, `servicio-20-hs` con sus chequeos) solo al crear las tablas.
- **Funciones RPC PL/pgSQL** para todo lo que hoy es una transacción SQLite: ingreso, egreso, alta de producto, modificación de stock en lote, crear orden, editar orden (ajuste por diferencia con `SELECT … FOR UPDATE`), borrar orden con/sin reintegro, guardar servicio general (catálogo + chequeos), y lecturas compuestas (listar órdenes, listar movimientos, reporte `productos_en_ordenes`, `productos_usados`). Una fila sola (crear/renombrar/borrar categoría o proceso, borrar servicio, baja de producto) va directa por la API de tablas con mapeo `23505`/`23503` → 409.
- **Seguridad de la base** (aprobada): RLS habilitado **sin políticas** en todas las tablas, `REVOKE` de tablas y funciones a `anon`/`authenticated`/`PUBLIC`, `EXECUTE` solo para `service_role`; funciones `SECURITY INVOKER` con `search_path` vacío. La clave secreta vive solo en `.env` local y en Vercel; el navegador nunca habla con Supabase (RN-SE-02).
- **Repositorios Supabase** (`inventario/repositories/supabase_repo.py`) que implementan los 8 contratos de `repositories/base.py` **sin tocar los services**, mapeando los errores de las RPC a las mismas excepciones de dominio y mensajes.
- **Selector de backend** `INVENTARIO_BACKEND=sqlite|supabase` (por defecto `sqlite`); con `supabase` la app no crea esquema ni siembra al arrancar, solo verifica la conexión y el esquema. `supabase` se agrega a `requirements.txt` (versión fijada).
- **Tests de contrato compartidos**: la misma batería corre contra SQLite (siempre) y contra un **segundo proyecto Supabase en la nube, de prueba** (solo si están `SUPABASE_TEST_URL`/`SUPABASE_TEST_KEY`; si no, se omite con aviso y el verify lo bloquea). Sin mocks de base.
- **Seed del admin para Supabase**: herramienta de operador (`python -m inventario.herramientas.sembrar_admin`) con `ADMIN_DEFAULT_PASSWORD` obligatoria, PBKDF2 en Python (KB 04, DD-07). No se usa en producción si se van a migrar datos (C-07b).
- `.env.example` con los nombres nuevos (`INVENTARIO_BACKEND`, `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_TEST_URL`, `SUPABASE_TEST_KEY`, `SUPABASE_TEST_ANON_KEY`), sin valores.
- **Fuera de alcance**: migración de los datos de `dev-local.db` (C-07b); despliegue en Vercel y `api/index.py` (C-08); Supabase Auth; cambios de UI; dejar de soportar SQLite (sigue siendo el backend por defecto en local).

## Capabilities

### New Capabilities
- `backend-supabase`: persistencia en Supabase/Postgres detrás de los contratos de repositorio — esquema y restricciones equivalentes, atomicidad por RPC, paridad de resultados y errores con SQLite, selector de backend, endurecimiento de acceso (RLS, privilegios, clave solo en backend) y seed del admin por script.

### Modified Capabilities
- `api-http`: el arranque inicializa la base solo con backend SQLite; con backend Supabase verifica configuración y esquema y no siembra el admin.

## Impact

- **Código nuevo**: `supabase/schema.sql`, `supabase/test_reset.sql` (solo proyecto de prueba), `inventario/repositories/supabase_repo.py`, `inventario/repositories/fabrica.py`, `inventario/herramientas/sembrar_admin.py`.
- **Código modificado** (sin tocar `services/` ni `domain/`): `inventario/config.py` (`INVENTARIO_BACKEND`, `SUPABASE_*`), `inventario/api/dependencies.py` y `inventario/api/app.py` (composition root por backend), `requirements.txt` (`supabase`), `.env.example`.
- **Tests**: contrato de repositorios compartido (`tests/contrato_repositorios.py` + `test_contrato_sqlite.py` + `test_contrato_supabase.py`), helper `tests/supabase_prueba.py`, esquema SQL estático, selector y arranque con `TestClient`.
- **Requisitos del usuario**: crear el proyecto Supabase de prueba, aplicar `schema.sql` y `test_reset.sql`, cargar `SUPABASE_TEST_*` en `.env`.
- **Datos**: ningún dato real se toca en este change (`dev-local.db` intacto; producción vacía).
- **KB al archivar**: 02 (stack Fase 3), 04 (paridad, tipos, RLS), 08 (seguridad, env vars), 09 (DD-05 actualizado por RLS sin políticas; herramientas de operador ≠ CLI), 10 (PA-07 resuelta), 11 (Paso 6); `CHANGES.md` (C-07 `[x]`); sincronizar el resumen del roadmap de `CLAUDE.md`/`AGENTS.md` (19 changes, C-07b).
