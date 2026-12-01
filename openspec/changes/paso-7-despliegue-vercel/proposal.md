# Proposal

## Why

La app ya corre contra la base Supabase de producción con los datos reales migrados (C-07b), pero solo desde la PC del usuario con `uvicorn`. Para usarla desde cualquier lugar hay que publicarla en Vercel (US-011, Fase 4). Es el último change del roadmap y toca configuración de despliegue y secretos (governance ALTO): un error acá expone la clave secreta de Supabase o deja la app de producción sobre una base efímera.

## What Changes

- **Entrypoint de producción para Vercel**: un archivo en la raíz que Vercel detecta sin configuración (FastAPI zero-config) y exporta `app`, armado con una fábrica de producción que **se niega a arrancar** si el backend no es `supabase` o si faltan `SECRET_KEY`, `SUPABASE_URL` o `SUPABASE_KEY`, con mensajes que nombran la variable y nunca su valor. En producción la cookie de sesión sale siempre con `Secure` (además de HttpOnly y SameSite=Lax), sin depender de `SESSION_HTTPS_ONLY`.
- **Estáticos**: `static/` se sigue sirviendo con el `StaticFiles` y las rutas de página que ya existen (mismas URLs, mismas redirecciones por sesión y cabeceras). Sin `public/` ni reescrituras.
- **`vercel.json` mínimo**: solo configuración de la función (excluir del paquete tests, OpenSpec, KB, design system y herramientas de operador). Sin variables de entorno ni secretos.
- **Versión de Python** fijada con `.python-version` (la misma con la que corre la suite local).
- **Dependencias**: `requirements.txt` ya tiene las cinco dependencias directas fijadas con `==` (C-07); este change lo valida con tests (todas fijadas, sin `httpx` declarado en producción) en vez de reescribirlo.
- **`.gitignore`**: suma `.vercel/` y los `.env.*` locales (p. ej. `.env.local` de `vercel env pull`), dejando versionado solo `.env.example`.
- **`.env.example`**: test que exige que declare todas las variables que lee `inventario/config.py`, sin valores.
- **Escaneo de secretos**: test que recorre los archivos versionados y falla si encuentra claves Supabase (`sb_secret_`, JWT `eyJ…`), URLs de proyectos `*.supabase.co` o `SECRET_KEY` con valor.
- **README — guía de despliegue** (US-011): requisitos previos (Supabase de producción ya con `schema.sql` y datos de C-07b), GitHub, proyecto Vercel, variables por entorno, regiones, verificación post-despliegue, rotación de claves y rollback. **Sin re-seed del admin**: los usuarios reales ya existen.
- **Pasos manuales del usuario** separados de las tareas del agente: el agente nunca ejecuta `vercel`, nunca conecta a la base de producción y nunca carga variables en el panel.
- Sin cambios de UI, de API ni de esquema. El arranque local (`uvicorn inventario.api.main:app`, SQLite por defecto) no cambia.

## Capabilities

### New Capabilities
- `despliegue-vercel`: cómo se publica y arranca el sistema en Vercel: entrypoint de producción y sus negativas a arrancar (backend, variables obligatorias), cookie segura, estáticos servidos por la app, configuración de despliegue sin secretos, dependencias y versión de Python fijadas, higiene de secretos en el repo (`.gitignore`, `.env.example`, escaneo) y guía de despliegue.

### Modified Capabilities
<!-- Ninguna: los requisitos de api-http, autenticacion e interfaz-web no cambian; la fábrica de producción reutiliza `crear_app` tal cual. -->

## Impact

- **Código nuevo**: `index.py` (raíz, entrypoint Vercel), `inventario/api/produccion.py` (fábrica de producción con las validaciones; sin FastAPI fuera de `api/`), `vercel.json`, `.python-version`.
- **Archivos modificados**: `.gitignore`, `README.md`, `tests/test_env_example.py` (o test nuevo), KB (`08`, `09`, `11`) y `CHANGES.md` al archivar.
- **Tests nuevos (`unittest`)**: guardia de producción, smoke del entrypoint (sin red; con el proyecto Supabase de prueba si hay credenciales), `vercel.json`, `.gitignore`, `.env.example` vs `config.py`, requirements fijados, escaneo de secretos.
- **Dependencias**: ninguna nueva (regla dura 1).
- **Sistemas externos**: GitHub y Vercel (cuenta del usuario) y el proyecto Supabase de producción; todo lo que toca cuentas o producción lo hace el usuario a mano.
- **Fuera de alcance**: dominio propio, rate limiting del login, alta de usuarios/cambio de contraseña (PA-03), CI/CD más allá de la integración Git de Vercel, monitoreo, dejar de soportar SQLite en local.
