# Plan de Pasos y Despliegue

## Metodología

Cada paso se ejecuta de forma estricta y aislada con el ciclo OpenSpec:

```
propose → apply (TDD estricto) → verify → archive → PAUSA
```

Al terminar un paso se archiva el change y se pausa hasta que el usuario indique "Continuar". No se avanza al paso siguiente sin esa orden. Cada paso depende de los anteriores.

## Fase 1 — Backend API local (FastAPI + SQLite), verificado en /docs

Sin CLI (decisión del usuario 2026-11-19, DD-12). Cada paso se verifica en la Swagger UI `/docs` y con tests `unittest` (`TestClient`). Dependencias declaradas en `requirements.txt`/`requirements-dev.txt`, trabajo en `.venv`. El nombre del change `paso-1-base-cli` es histórico.

| Paso | Contenido | Historias | Reglas clave |
|------|-----------|-----------|--------------|
| 1 | Esqueleto FastAPI, SQLite, tablas e init idempotente + seed de `admin` en el lifespan, `POST /api/login`, `POST /api/logout`, `GET /api/me`, `GET /api/inventario`, estructura repositorio/services | US-001, US-002, US-003 | RN-AU, RN-PR-05, RN-SE-01 |
| 2 | `POST /api/stock/ingreso` (suma/alta/reactiva) y `POST /api/stock/egreso`, con registro en `movimientos` | US-004, US-005 | RN-ST, RN-PR-06 |
| 3 | `POST /api/ordenes`: validación de stock de todos los componentes y descuento atómico | US-006 | RN-OR-01..06 |
| 4 | `GET /api/ordenes?desde&hasta`, todas o por rango de fechas | US-007 | RN-OR-07 |
| 4b | `DELETE /api/ordenes/{id}?reintegrar=` (reintegro explícito) y `DELETE /api/productos/{codigo}` (lógico) | US-008, US-009 | RN-OR-08/09, RN-PR-03, RN-VA-05 |

## Fase 2 — Web local

Decisión del usuario (2026-11-20): la migración a Supabase sale del Paso 5 para poder correr backend y frontend en local sobre SQLite, sin internet ni claves, y cazar bugs antes de migrar.

| Paso | Contenido | Historias |
|------|-----------|-----------|
| 5 | Frontend HTML estático (`static/`) servido por la misma app FastAPI sobre los repositorios SQLite existentes (uvicorn en http://localhost:8000) + Tailwind CDN + JS vanilla con `fetch` a `/api/...` (login, inventario, modales de ingreso/egreso, órdenes, listado, borrados); cookie HttpOnly, SameSite=Lax, `SECRET_KEY` por entorno; revisión CSRF de login/logout | US-010 (y reexposición web de US-001 a US-009) |

Nota de diseño visual: el Paso 5 incluye UI nueva, por lo que aplica la política de design-system/mockups del proyecto antes de `apply`. El change se llama `paso-5-web-local` (nombre histórico: `paso-5-supabase-api-web`).

## Fase 3 — Supabase

| Paso | Contenido | Historias |
|------|-----------|-----------|
| 6 (C-07, archivado 2026-11-30) | Backend Supabase: `schema.sql` (13 tablas + funciones RPC para las operaciones atómicas), RLS sin políticas y privilegios revocados, paridad con SQLite (normalización, mensajes, `created_at` -03:00, ids identity nunca reutilizados), script de seed del admin, repositorios Supabase que reemplazan a SQLite sin tocar los services, tests de contrato compartidos, `supabase` en `requirements.txt` y selector `INVENTARIO_BACKEND=sqlite\|supabase` (por defecto `sqlite`) | Persistencia de US-001 a US-009 en Postgres |
| 6b (C-07b, archivado 2026-11-30) | Migración única de los datos reales de `dev-local.db` a la base Supabase de producción (ejecutada por el usuario; limpieza de `importar_datos`, secuencias y clave hecha) | Persistencia de datos existentes |

## Fase 4 — Despliegue en Vercel (completada 2026-12-01)

| Paso | Contenido | Historias |
|------|-----------|-----------|
| 7 (C-08, archivado 2026-12-01) | Entrada `index.py` en la raíz (zero-config FastAPI; fábrica `inventario/api/produccion.py`, DD-14/DD-15); `static/` servido por `StaticFiles` dentro de la función (sin CDN); `vercel.json` (`regions: ["iad1"]`, `excludeFiles`); `.python-version` 3.14; `requirements.txt` fijado (`fastapi`, `uvicorn`, `supabase`, `python-dotenv`, `itsdangerous`; `httpx` solo en `requirements-dev.txt`); `.env.example`; `.gitignore` (`.env.*`, `.vercel/`, `.engram/`); README con guía de despliegue. Despliegue manual hecho por el usuario el 2026-12-01 (variables solo en Production; cookie `Secure` verificada) | US-011 |

## Dependencias entre pasos

```
1 → 2 → 3 → 4 → 4b → 5 → 6 → 7
```

El Paso 5 reutiliza los services y la API de los pasos 1-4b sin modificarlos; solo agrega el frontend web local. El Paso 6 agrega la implementación Supabase del repositorio, también sin tocar los services. El Paso 7 despliega con el backend Supabase.

## Notas de TDD

Modo TDD estricto: cada tarea sigue safety net → RED → GREEN → TRIANGULATE → REFACTOR. Los services se testean con repositorios en memoria o SQLite `:memory:`; la implementación Supabase se valida con tests de contrato compartidos con la de SQLite.
