# Tasks

> **GATE: el apply NO empieza hasta que** (a) el usuario responda Q1-Q9 de `design.md` (governance ALTO: configuración de despliegue y secretos) y diga "Continuar"; (b) el proyecto Supabase **de prueba** siga disponible con `SUPABASE_TEST_URL`/`SUPABASE_TEST_KEY` en `.env`. Las tareas están escritas con las recomendaciones (Q1 `index.py` en la raíz, Q5 Python 3.14); si una respuesta difiere, se ajusta `tasks.md` con `/opsx:update` antes del apply. Sin UI: `Decision: no (no UI)`.
>
> **Strict TDD**: RED → GREEN → TRIANGULATE → REFACTOR, cada test visto en rojo antes del código. Los tests que usan Supabase se omiten sin credenciales de prueba, pero **en verify un skip es bloqueante**.
>
> **Comando** (desde la raíz): `.venv/Scripts/python -m unittest discover -s tests -t .`; un módulo: `.venv/Scripts/python -m unittest tests.test_<modulo> -v`.
>
> **Reglas duras**:
> - `unittest` + `TestClient`, sin mocks de base ni del cliente Supabase (regla dura 4); sin dependencias nuevas; FastAPI solo en `inventario/api/` y en `index.py` (regla dura 1).
> - **Nunca** leer, imprimir ni escribir `.env` ni valores de claves; ningún secreto con formato real escrito en código, tests, artefactos o logs; los positivos del escáner se arman en runtime (regla dura 2).
> - **Los agentes nunca ejecutan `vercel` (ni `vercel dev`/`build`/`deploy`), nunca conectan a la base de producción, nunca cargan variables en paneles y nunca hacen commit ni push** (el grupo 7 es del usuario; regla dura 6).

## 0. Gate

- [x] 0.1 Respuestas del usuario a Q1-Q9 registradas en `design.md` (sección Open Questions, 2026-12-01)
- [x] 0.2 "Continuar" del usuario para el apply de C-08
- [x] 0.3 Proyecto Supabase de prueba disponible (lo confirma el usuario; el agente no lee `.env`)

## 1. Red de seguridad

- [x] 1.1 Correr la suite completa (SQLite y proyecto de prueba) y anotar el baseline (tests, skips); si algo falla, detenerse y reportarlo como falla preexistente

## 2. Fábrica de producción — spec `despliegue-vercel` (Producción solo con backend Supabase, Variables obligatorias, Cookie segura) (design D2, D3, D8)

- [x] 2.1 RED (`tests/test_produccion.py`, sin red): `crear_app_produccion(entorno={...})` con backend ausente y con `sqlite` → `RuntimeError` que menciona `INVENTARIO_BACKEND` y `supabase`, y no se crea ningún `.db` (cwd temporal / `INVENTARIO_DB_PATH` en un tmp inexistente); verificar rojo (el módulo no existe)
- [x] 2.2 GREEN: `inventario/api/produccion.py` con la validación de backend; verde
- [x] 2.3 RED→GREEN: faltantes de `SECRET_KEY`, `SUPABASE_URL`, `SUPABASE_KEY` (ausente, vacía, solo espacios) → un solo error que nombra **todas** las faltantes; con valores conocidos en las otras, el mensaje no contiene ningún valor; `INVENTARIO_BACKEND=SUPABASE` con todo completo → devuelve una app FastAPI sin conectarse (sin entrar al lifespan); no exige `ADMIN_DEFAULT_PASSWORD` ni `INVENTARIO_DB_PATH`
- [x] 2.4 RED→GREEN (proyecto de prueba, skip sin credenciales): con `SESSION_HTTPS_ONLY` ausente y también con `false` en `entorno`, login por `TestClient` (`base_url="https://testserver"`) → `Set-Cookie` de `inventario_session` con `Secure`, `HttpOnly` y `SameSite=lax`; arranque sin `ADMIN_DEFAULT_PASSWORD` no crea usuarios ni loguea contraseñas (`assertLogs`/captura del logger `inventario`)
- [x] 2.5 TRIANGULATE: `tests/test_api_app.py`/`test_api_auth.py` existentes siguen verdes (el arranque local con `SESSION_HTTPS_ONLY=false` no emite `Secure`; con SQLite no pide variables de Supabase) — spec "Arranque local sin cambios"
- [x] 2.6 REFACTOR (sin duplicar la validación de `crear_app` más de lo necesario); suite verde

## 3. Entrypoint Vercel — spec `despliegue-vercel` (Mismas URLs en producción) (design D1, D4)

- [x] 3.1 RED (`tests/test_entrypoint_vercel.py`): cargar `index.py` de la raíz con `importlib` bajo un entorno controlado (`unittest.mock.patch.dict(os.environ, ..., clear=True)` solo para variables, no para la base) → expone `app` FastAPI con las rutas `/api/login`, `/inventario` y el mount `/static`; con backend `sqlite` la carga falla con el error de 2.1; verificar rojo (no existe `index.py`)
- [x] 3.2 GREEN: `index.py` (sin `load_dotenv`, solo `app = crear_app_produccion()`); verde
- [x] 3.3 RED→GREEN (proyecto de prueba, skip sin credenciales): con `TestClient(app)` como context manager → `/` 200 con HTML del login y `X-Frame-Options: DENY`; `/static/js/login.js` 200; `/inventario` sin sesión → 303 a `/`; `/docs` 200
- [x] 3.4 Comprobar que `uvicorn inventario.api.main:app` sigue igual (sin tocar `main.py`) y que `index.py` no rompe `unittest discover` (no es un módulo de test); suite verde

## 4. Configuración de despliegue — spec `despliegue-vercel` (Configuración sin secretos, Dependencias y versión de Python) (design D5, D6)

- [x] 4.1 RED (`tests/test_config_despliegue.py`): `vercel.json` existe y es JSON válido; `functions` tiene la clave `index.py` y ese archivo existe; sin claves `env`, `build`, `rewrites`; `excludeFiles` incluye `tests/**` y `openspec/**` y no cubre `static/` ni `inventario/` (comprobado con `fnmatch` sobre rutas reales como `static/js/login.js` e `inventario/api/app.py`); sin `supabase.co`, `sb_secret_`, `eyJ`; verificar rojo
- [x] 4.2 GREEN: `vercel.json` según design D5 con `"regions": ["iad1"]` (Q4); el test de 4.1 exige `regions == ["iad1"]` (rojo antes de agregarlo); verde
- [x] 4.3 RED→GREEN: `.python-version` existe con una versión en {3.12, 3.13, 3.14} (valor según Q5) y coincide en major.minor con el intérprete de la suite (`sys.version_info`) para que lo testeado sea lo desplegado
- [x] 4.4 RED→GREEN (caracterización: ver rojo rompiendo a propósito una línea y revertir): cada línea de paquete de `requirements.txt` usa `==`; incluye `fastapi`, `supabase`, `itsdangerous`, `python-dotenv`; no declara `httpx`; `requirements-dev.txt` incluye `-r requirements.txt` y `httpx==`

## 5. Higiene de secretos — spec `despliegue-vercel` (Repositorio sin secretos, Archivos ignorados, Plantilla completa) (design D7)

- [x] 5.1 RED (`tests/test_secretos_repo.py`): el escáner (`tests/escaner_secretos.py`, `escanear(texto) -> [(linea, tipo)]`) detecta una clave `sb_secret_` y `sb_publishable_` de longitud real, un JWT de tres segmentos largos, una URL `https://<20 caracteres>.supabase.co` y `SECRET_KEY=algo`, todos **armados por concatenación**; el resultado no contiene el valor; verificar rojo
- [x] 5.2 GREEN: escáner; TRIANGULATE: no reporta `sb_secret_` con valor corto, la cookie de `tests/test_api_auth.py` (`eyJ...=.abc.def`), `SUPABASE_KEY=` vacía, `https://ejemplo.supabase.co` ni comentarios `# SECRET_KEY=`
- [x] 5.3 RED→GREEN: escaneo de `git ls-files` (archivos de texto; binarios saltados) → cero hallazgos, informando `(archivo, línea, tipo)`; `skipTest` si `git` no está. Si aparece un hallazgo real: **detenerse y avisar al usuario** (no "arreglarlo" reescribiendo historia)
- [x] 5.4 RED→GREEN: `.gitignore` agrega `.env.*`, `!.env.example`, `.vercel/` y `.engram/` (repo público, Q9); test con `git check-ignore -q` (sin crear archivos): `.env`, `.env.local`, `dev-local.bak-6.db`, `.vercel/project.json` y `.engram/chunks/x.jsonl.gz` ignorados; `.env.example` no ignorado; verificar rojo antes de editar `.gitignore`
- [x] 5.5 RED→GREEN: `tests/test_env_example.py` suma un test que extrae con `ast` las constantes `ENV_*` de `inventario/config.py` y exige cada nombre en `.env.example` (triangular con un texto de config sintético que agrega una variable ausente → la reporta). Ajustar el comentario de `.env.example` si hace falta (solo comentarios, sin valores)

## 6. Guía de despliegue y KB — spec `despliegue-vercel` (Guía de despliegue documentada) (design D9-D12)

- [x] 6.1 RED (`tests/test_config_despliegue.py`): el README tiene la sección "Desplegar en Vercel", dice que el repo es público (y no recomienda privado), nombra `INVENTARIO_BACKEND`, `SECRET_KEY`, `SUPABASE_URL`, `SUPABASE_KEY`, dice que no se siembra el admin ni se define `ADMIN_DEFAULT_PASSWORD` en producción, y el escáner de 5.1 no encuentra nada en ella; verificar rojo
- [x] 6.2 GREEN: escribir la guía (design D12) con las respuestas de Q2-Q4, Q8, Q9: requisitos, GitHub, proyecto Vercel, variables (tabla sin valores, *Sensitive*, alcance), región, verificación, rotación, rollback; actualizar el párrafo inicial del README (ya no es solo local); verde
- [x] 6.3 Actualizar KB (hecho 2026-12-01): `08_arquitectura_propuesta.md` (estructura: `index.py` raíz en vez de `api/index.py`, `vercel.json`, `.python-version`), `09_decisiones_y_supuestos.md` (DD nueva: entrypoint zero-config + fábrica de producción + cookie `Secure` forzada; aclarar DD-03 estáticos), `11_plan_de_pasos_y_despliegue.md` (Paso 7), `10_preguntas_abiertas.md` (pendiente: rate limiting del login si el usuario lo quiere registrar); verificar con `git diff --stat` que solo cambian esos archivos
- [x] 6.4 Integración: suite completa verde con SQLite **y** el proyecto de prueba (0 skips, `-W error::ResourceWarning`); `openspec validate paso-7-despliegue-vercel --strict` OK; verify

## 7. Despliegue real — MANUAL, lo ejecuta el usuario (solo tras apply + verify y su aprobación explícita)

> Ningún agente ejecuta estos pasos, ni la CLI `vercel`, ni conecta a producción. El agente puede acompañar leyendo la salida o capturas que el usuario pegue (nunca valores de claves).

- [x] 7.1 Usuario: commit de C-08 y push de `main`; el repo de GitHub es **público** (Q9; `.engram/` no se versiona) (hecho por el usuario, 2026-12-01)
- [x] 7.2 Usuario: en Supabase de producción crear una **clave secreta exclusiva** "vercel" (según Q2); generar una `SECRET_KEY` nueva con `python -c "import secrets; print(secrets.token_urlsafe(32))"` (hecho por el usuario, 2026-12-01)
- [x] 7.3 Usuario: Vercel → Add New Project → importar el repo; comprobar que detecta FastAPI y `index.py`; cargar `INVENTARIO_BACKEND=supabase`, `SECRET_KEY`, `SUPABASE_URL`, `SUPABASE_KEY` como *Sensitive* con alcance según Q3; fijar la región según Q4; **no** cargar `ADMIN_DEFAULT_PASSWORD` (hecho por el usuario, 2026-12-01: preset FastAPI y `index.py` detectados, sin build command; 4 variables cargadas solo en Production)
- [x] 7.4 Usuario: deploy; si el build no detecta el entrypoint, avisar al agente (plan B design D1-B vía `/opsx:update`) (hecho por el usuario, 2026-12-01: deploy OK, no hizo falta el plan B)
- [x] 7.5 Usuario: verificación (según Q8) (hecho por el usuario, 2026-12-01: login con contraseña real, pantallas cargan, cookie `inventario_session` con Secure + HttpOnly + SameSite=Lax, Runtime Logs sin errores; el ingreso/egreso de 1 unidad es opcional y no fue confirmado explícitamente): login con su contraseña real, inventario, `/ordenes`, `/reportes`, `/docs`; cookie `inventario_session` con `Secure` en DevTools; Runtime Logs sin errores ni valores de claves
- [x] 7.6 Usuario: confirmar al agente el resultado (OK / falla con el mensaje del log, sin secretos) (hecho por el usuario, 2026-12-01: "todo bien")

## Workflow follow-up

- Archive (tras "Continuar"): marcar C-08 `[x]` en `CHANGES.md`, sincronizar el estado del roadmap en `CLAUDE.md`/`AGENTS.md` (19 changes, todos archivados), sync de `specs/despliegue-vercel` a `openspec/specs/`.
