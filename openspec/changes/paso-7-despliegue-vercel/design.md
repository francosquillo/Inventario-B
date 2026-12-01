# Design — paso-7-despliegue-vercel (C-08)

## Context

Ver `proposal.md` (Why) y `specs/despliegue-vercel/spec.md` (requisitos). Estado observado en el código (2026-12-01):

- `inventario/api/main.py` hace `load_dotenv()` y `app = crear_app()`. `inventario/api/app.py::crear_app(*, ruta_db, secret_key, password_admin, https_only, backend, supabase_url, supabase_key, ...)` ya valida `SECRET_KEY` y, con backend `supabase`, `SUPABASE_URL`/`SUPABASE_KEY` (mensaje sin valores). El lifespan con Supabase crea el cliente, llama `verificar_esquema` y **no siembra** (C-07, D6); al cerrar llama `cerrar_cliente`.
- `SessionMiddleware` (cookie `inventario_session`, 12 h, `same_site="lax"`, `https_only` desde `SESSION_HTTPS_ONLY`, por defecto `false`). HttpOnly lo pone Starlette siempre.
- Estáticos: `app.mount("/static", StaticFiles(directory=STATIC_DIR))` con `STATIC_DIR = <raíz>/static` resuelto desde `__file__` (no depende del cwd). Las páginas `/`, `/inventario`, `/ordenes`, `/reportes` son rutas FastAPI con redirección por sesión y cabeceras (`X-Frame-Options`, `Cache-Control: no-store`, ...).
- `inventario/config.py` lee: `INVENTARIO_DB_PATH`, `ADMIN_DEFAULT_PASSWORD`, `SECRET_KEY`, `SESSION_HTTPS_ONLY`, `INVENTARIO_BACKEND`, `SUPABASE_URL`, `SUPABASE_KEY`. `.env.example` ya las lista (más las `SUPABASE_TEST_*` de los tests); `tests/test_env_example.py` valida solo las de C-07 y que no haya valores.
- `requirements.txt` ya está fijado con `==` desde C-07: `fastapi==0.165.0`, `uvicorn==0.54.0`, `itsdangerous==2.2.0`, `python-dotenv==1.2.4`, `supabase==2.34.1`. `requirements-dev.txt` = `-r requirements.txt` + `httpx==0.28.1`. `.venv` local: **Python 3.14.7**, `starlette==1.10.0`, `pydantic==2.14.4`.
- `.gitignore`: `*.db`, `.env`, `__pycache__/`, `.venv/`, `.playwright-mcp/`. No cubre `.env.local` ni `.vercel/`.
- Datos reales ya en Supabase de producción (C-07b, 2026-11-30), con los usuarios del origen. El `.env` local del usuario apunta hoy a producción con la clave de la app (C-07b 5.5/5.6). El agente no lee `.env`.
- No hay `vercel.json`, `api/`, `pyproject.toml` ni `.python-version`.

### Fuentes de Vercel consultadas (2026-12-01)

- "Deploy a FastAPI app on Vercel" (`vercel.com/docs/frameworks/backend/fastapi`, actualizada 2026-11-14): FastAPI es **zero-config**; Vercel busca una instancia `app` en `app.py`, `index.py`, `server.py`, `main.py`, `wsgi.py` o `asgi.py` (raíz, `src/` o `app/`) o en `[tool.vercel] entrypoint` de `pyproject.toml`. Toda la app es **una sola función** (Fluid compute). Soporta lifespan (cleanup máx. 500 ms). `app.mount(StaticFiles)` se promueve al CDN **salvo** que haya middleware de nivel superior, en cuyo caso los estáticos quedan en la función. Límite de paquete: 500 MB.
- "Using the Python Runtime" (`vercel.com/docs/functions/runtimes/python`, 2026-08-12): Python **3.12 (default), 3.13, 3.14**; versión vía `.python-version`, `pyproject.toml` o `Pipfile.lock`; dependencias desde `requirements.txt`, `pyproject.toml` o Pipfile; `functions.<entrypoint>.excludeFiles` en `vercel.json`; el directorio `/api` es el modo **heredado** (file-based functions).
- "System environment variables" (2026-07-15): `VERCEL=1` y `VERCEL_ENV` existen en runtime **solo si** está activado "Enable access to System Environment Variables".

## Goals / Non-Goals

**Goals:**
- Desplegar sin tocar `crear_app`, los services ni los repositorios; la diferencia local/producción vive en un único punto de entrada.
- Que una configuración incompleta en Vercel falle **al arrancar**, con un mensaje claro y sin secretos, en lugar de caer en SQLite efímero o en una cookie sin `Secure`.
- Que todo lo verificable se verifique con `unittest` sin red; lo que necesita Supabase usa el proyecto **de prueba**.

**Non-Goals:**
- Ejecutar el despliegue, la CLI `vercel`, ni conectarse a producción (lo hace el usuario, grupo 7 de tasks).
- Servir estáticos desde el CDN (`public/`), dominio propio, rate limiting, CI propio, monitoreo.

## Decisions

### D1 — Entrypoint: `index.py` en la raíz (zero-config), en lugar de `api/index.py`

`index.py` en la raíz del repo, dos líneas útiles: `from inventario.api.produccion import crear_app_produccion` y `app = crear_app_produccion()`. Vercel lo detecta solo (FastAPI preset) y enruta **todas** las rutas a la app.

- *Alternativa A — `api/index.py` + `rewrites` a `/api/index` en `vercel.json`* (lo que dice el KB/CHANGES, escrito antes de que existiera el preset de FastAPI): es el modo heredado de funciones por archivo; obliga a mantener reescrituras para `/`, `/inventario`, `/static/...`, y una ruta mal escrita rompe páginas en silencio. Descartada; el KB (08, 09 DD-03, 11) y `CHANGES.md` se actualizan al archivar. **Q1**.
- *Alternativa B — `pyproject.toml` con `[tool.vercel] entrypoint = "index:app"` (formato `modulo:variable`, sin `.py`; `app` vive en el `index.py` de la raíz, no en `inventario/api/produccion.py`, que solo define `crear_app_produccion`; fuente: vercel.com/docs/frameworks/backend/fastapi y /docs/functions/runtimes/python)*: evita un archivo en la raíz, pero agrega un `pyproject.toml` que Vercel también usa como manifiesto de dependencias/versión y podría competir con `requirements.txt`. Queda como **plan B** si la detección por `index.py` fallara en el primer deploy (R2).
- `index.py` no llama `load_dotenv()`: en Vercel no hay `.env`, y así nunca se lee uno por accidente.

### D2 — Fábrica de producción `inventario/api/produccion.py`

`crear_app_produccion(entorno=None)` (`entorno` = mapeo, por defecto `os.environ`; los tests pasan un dict y no tocan `os.environ`):

1. Backend = `config.normalizar_backend(entorno.get("INVENTARIO_BACKEND"))`; si no es `supabase` → `RuntimeError("En producción INVENTARIO_BACKEND debe ser 'supabase' ...")`. Un valor inválido sigue dando el error de C-07.
2. Junta **todas** las faltantes entre `SECRET_KEY`, `SUPABASE_URL`, `SUPABASE_KEY` (vacía o solo espacios = faltante) y falla una sola vez nombrándolas (mejor que el fallo de a una de `crear_app` cuando el usuario carga variables en el panel).
3. Llama `crear_app(backend="supabase", secret_key=..., supabase_url=..., supabase_key=..., https_only=True, password_admin=None)`.

Vive en `inventario/api/` (único paquete que conoce FastAPI, regla dura 1). No depende de `VERCEL`/`VERCEL_ENV`: el entrypoint **es** la señal de producción (esas variables dependen de un checkbox del panel). `vercel dev` local también pasa por acá, lo cual es correcto.

- *Alternativa*: detectar `VERCEL=1` dentro de `crear_app`. Descartada: depende de una opción del panel y mezcla reglas de producción en la fábrica que usan 1700+ tests.

### D3 — Cookie `Secure` forzada en producción

`https_only=True` fijo en D2, ignorando `SESSION_HTTPS_ONLY`. Vercel sirve solo HTTPS (redirige HTTP→HTTPS), así que no hay caso de uso para `false` en producción y un olvido en el panel no degrada la cookie. `SESSION_HTTPS_ONLY` sigue sirviendo en local. `SameSite=Lax` y HttpOnly no cambian (RN-SE-03). Login/logout siguen con la revisión CSRF de C-06.

### D4 — Estáticos: el mismo `StaticFiles` dentro de la función

Sin `public/` ni reescrituras. Como la app tiene `SessionMiddleware` de nivel superior, Vercel **mantiene** los estáticos en la función (doc FastAPI, "Middleware"): las URLs, los `Content-Type` y las cabeceras de las páginas quedan idénticos a local, y las páginas protegidas siguen pasando por la verificación de sesión. Costo: cada CSS/JS es una invocación (volumen bajo, SU-04). No se fuerza `cdn = true` (requeriría `pyproject.toml`).

- *Alternativa*: mover `static/` a `public/` (CDN). Descartada: cambia rutas (`/static/...`), rompe tests de C-06 y expone los HTML sin la redirección por sesión.

### D5 — `vercel.json` mínimo

```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "regions": ["iad1"],
  "functions": {
    "index.py": {
      "excludeFiles": "{tests/**,openspec/**,knowledge-base/**,discovery/**,design-system/**,supabase/**,.agents/**,.claude/**,.atl/**,*.md}"
    }
  }
}
```

Sin `env`, `build.env` ni `rewrites`. `regions: ["iad1"]` queda explícito (Washington, D.C., cercano a Supabase `us-east-1`; Q4). No excluye `static/**` ni `inventario/**` (la app los lee en runtime). Las herramientas de operador (`inventario/herramientas/`) quedan en el paquete: pesan poco y excluirlas arriesga romper un import.

### D6 — Python y dependencias

- `.python-version` = `3.14` (la suite corre en 3.14.7 local; Vercel soporta 3.14). **Q5** si se prefiere el default 3.12.
- `requirements.txt` **no cambia**: ya cumple "fijadas en este paso" (C-07 las fijó). `uvicorn` queda (local); en Vercel es inofensivo. `httpx` llega igual como dependencia transitiva de `supabase`, pero no se declara (regla del roadmap).
- Las transitivas (`starlette`, `pydantic`, ...) no se fijan: **Q6** (recomendación: no fijarlas ahora; el riesgo se mitiga con el deploy de preview antes de producción).

### D7 — Higiene de secretos

- `.gitignore` agrega `.env.*`, `!.env.example`, `.vercel/` y `.engram/` (repo público, Q9). `*.db` ya cubre los backups `.bak-*.db`.
- Escáner de secretos **solo en tests** (`tests/escaner_secretos.py` + `tests/test_secretos_repo.py`): recorre `git ls-files` (nunca lee `.env`, que no está versionado; si `git` no está, `skipTest` — bloqueante en verify). Patrones con longitud mínima para evitar falsos positivos (p. ej. la cookie de prueba `eyJ...=.abc.def` de `tests/test_api_auth.py`): clave secreta/publicable Supabase (prefijo + ≥ 20 caracteres), JWT (3 segmentos ≥ 10), `https://<ref de 20>.supabase.co`, y líneas `NOMBRE=valor` para `SECRET_KEY`, `SUPABASE_KEY`, `SUPABASE_TEST_KEY`, `ADMIN_DEFAULT_PASSWORD`. Informa `(archivo, línea, tipo)`, nunca el valor. Los positivos de triangulación se arman concatenando en runtime (ningún secreto con formato real queda escrito en el repo).
- `.env.example`: test nuevo que extrae los nombres `ENV_*` de `inventario/config.py` (AST, sin importar módulos) y exige que todos estén en `.env.example`.
- `.gitignore`: test con `git check-ignore` sobre `.env`, `.env.local`, `dev-local.bak-6.db`, `.vercel/project.json` (ignorados) y `.env.example` (no ignorado). No crea los archivos.

### D8 — Admin y datos en producción

No se siembra ni se define `ADMIN_DEFAULT_PASSWORD` en Vercel: el backend `supabase` no siembra (C-07, D6) y los usuarios reales ya están (C-07b). La guía lo dice explícitamente; `sembrar_admin` no se menciona como paso.

### D9 — Clave de Supabase y `SECRET_KEY` de Vercel

Recomendación: crear una **clave secreta nueva y exclusiva para Vercel** (`sb_secret_…`, nombre "vercel") en vez de reusar la del `.env` local: se revoca una sin cortar la otra. `SECRET_KEY` de producción **distinta** de la local, generada con `secrets.token_urlsafe(32)`. Ambas solo en Environment Variables de Vercel, marcadas *Sensitive*, con alcance **solo Production**. **Q2**, **Q3**.

### D10 — Deployments de preview

Si las variables tienen alcance solo Production, un deploy de preview (cada push a otra rama o PR) **no arranca** (D2 lo rechaza con mensaje claro) en lugar de escribir en la base real. Recomendado: trabajar en `main` y aceptar previews caídos. **Q3**.

### D11 — `/docs` en producción

Se mantiene: es la única UI para administrar categorías y procesos (README). Las operaciones exigen sesión; `/docs` y `/openapi.json` solo exponen la forma de la API. **Q7**.

### D12 — Guía en el README

Sección nueva "Desplegar en Vercel": (1) requisitos: Supabase de producción con `schema.sql` y datos de C-07b (no volver a aplicar `schema.sql` ni migrar); (2) repo en GitHub (**público**, Q9: los secretos viven solo en las variables de Vercel; verificar `git status` sin `.env`); (3) Vercel → Add New Project → importar repo, preset FastAPI detectado, sin build command; (4) variables (tabla: nombre, de dónde sale, alcance; sin valores); (5) región (`iad1` fijada en `vercel.json`, Supabase `us-east-1`); (6) deploy y verificación (login, inventario, una orden de prueba **o** solo lectura — Q8 —, `/docs`, cookie `Secure` en DevTools, Runtime Logs sin errores); (7) rotación (`SECRET_KEY` cierra sesiones; clave Supabase: crear nueva → cargar → redeploy → revocar vieja); (8) vuelta atrás (Instant Rollback de Vercel; los datos no cambian). Tests verifican que nombra las variables y que dice que no se siembra.

### Tests (Strict TDD, `unittest`)

| Archivo | Qué | Red |
|---|---|---|
| `tests/test_produccion.py` | D2/D3: sqlite/ausente rechazado (sin crear `.db` en un tmp), faltantes nombradas todas, error sin valores, `supabase` en mayúsculas acepta, `https_only` forzado (Set-Cookie `Secure` vía `TestClient` contra el proyecto **de prueba**, `skip` sin credenciales), sin seed ni contraseñas en el log | No |
| `tests/test_entrypoint_vercel.py` | `index.py` importado con `importlib` y entorno controlado expone `app` FastAPI con `/api/login`, `/static`; con proyecto de prueba: `/` 200 + `X-Frame-Options`, `/static/js/login.js` 200, `/inventario` 303 | Parcial |
| `tests/test_config_despliegue.py` | `vercel.json` (JSON, clave `index.py` existente, sin `env`/`build`, sin patrones de secreto, `excludeFiles` no cubre `static/` ni `inventario/`), `.python-version` ∈ {3.12, 3.13, 3.14}, `requirements*.txt` (todo `==`, sin `httpx` en prod), `vercel.json` con `regions: ["iad1"]`, `.gitignore` con `git check-ignore`, `.env.example` vs `config.py`, README | No |
| `tests/test_secretos_repo.py` | escáner (triangulación) + repo limpio | No |

## Risks / Trade-offs

- [R1 — Clave secreta en el panel de Vercel: quien tenga acceso al proyecto la ve] → variables *Sensitive*, cuenta con 2FA, clave exclusiva revocable (D9).
- [R2 — El preset no detecta `app` si se construye con una función] → la doc pide "una instancia `app`" en el archivo; si el primer deploy no la detecta, plan B `pyproject.toml` `[tool.vercel] entrypoint` (D1-B), sin tocar código.
- [R3 — Latencia entre la función y Supabase] → función en `iad1` (Washington, D.C.), cercana a Supabase `us-east-1`; fijada explícita en `vercel.json` (Q4).
- [R4 — Arranque en frío: cada instancia nueva verifica el esquema (1 RPC)] → aceptado; volumen bajo (SU-04).
- [R5 — Sin rate limiting del login, ahora expuesto a internet] → contraseñas largas; fuera de alcance, se anota como pendiente en el KB.
- [R6 — Transitivas sin fijar pueden cambiar entre deploys] → Q6; preview/verificación antes de promover.
- [R7 — Concurrencia de Fluid compute: varias requests comparten instancia y cliente Supabase] → el cliente síncrono usa un `httpx.Client` (thread-safe); las operaciones multi-tabla son RPC atómicas (regla dura 3).
- [R8 — Previews contra la base real] → variables solo en Production (D10).

## Migration Plan

1. Apply (agente): grupos 1-6 de `tasks.md`; suite completa verde (SQLite + proyecto de prueba, sin skips).
2. Usuario (grupo 7): push a GitHub, proyecto Vercel, variables, región, deploy, verificación.
3. Rollback: Instant Rollback en Vercel o borrar el proyecto Vercel; la base y el uso local (`uvicorn` con `INVENTARIO_BACKEND=supabase` o `sqlite`) siguen funcionando igual. Si una clave quedó expuesta: revocarla en Supabase y generar otra.

## Open Questions

> Governance ALTO. Respuestas del usuario (2026-12-01, explícitas): "las recomendadas, región es us-east-1 y el repo es público".

- **Q1** — Resuelta (2026-12-01, usuario): `index.py` en la raíz (zero-config), en vez de `api/index.py` + `rewrites`.
- **Q2** — Resuelta (2026-12-01, usuario): clave secreta de Supabase **nueva y exclusiva para Vercel**.
- **Q3** — Resuelta (2026-12-01, usuario): variables solo en el entorno Production de Vercel (los previews no arrancan).
- **Q4** — Resuelta (2026-12-01, usuario): el proyecto Supabase de producción está en `us-east-1` → región de la función `iad1` (Washington, D.C.). Es el default de Vercel, pero se fija explícito con `"regions": ["iad1"]` en `vercel.json` para que no quede implícito.
- **Q5** — Resuelta (2026-12-01, usuario): `.python-version` = `3.14`.
- **Q6** — Resuelta (2026-12-01, usuario): no fijar las dependencias transitivas por ahora.
- **Q7** — Resuelta (2026-12-01, usuario): mantener `/docs` en producción.
- **Q8** — Resuelta (2026-12-01, usuario): verificación de solo lectura + un ingreso/egreso de 1 unidad que se revierte.
- **Q9** — Resuelta (2026-12-01, usuario): el repo de GitHub es **público** (`github.com/francosquillo/Inventario-B`, ya es `origin`). Consecuencias: `.engram/` se agrega a `.gitignore` y **no se versiona** (la memoria del proyecto no se publica); el README no recomienda repo privado sino que advierte que, al ser público, los secretos viven **solo** en las variables de Vercel; el escáner de secretos sobre `git ls-files` pasa a ser más importante. Ya verificado: ningún `.env` ni `*.db` estuvo en el historial.

## UI Mockups

- Design system revision: 2
- Decision: no (no UI) (2026-12-01)
- Mockups: —
- Approval: —
- Preview: —
- Visual verify: —
