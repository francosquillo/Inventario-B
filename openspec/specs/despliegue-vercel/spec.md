# despliegue-vercel Specification

## Purpose
Define cómo se publica y arranca el sistema en Vercel con la base Supabase de producción: qué se niega a arrancar, cómo se protege la sesión, qué configuración y documentación acompañan al despliegue y cómo se evita que un secreto termine en el repositorio.

## Requirements

### Requirement: Producción solo con backend Supabase
El arranque de producción (el que usa Vercel) SHALL negarse a crear la aplicación si el backend configurado no es `supabase`, incluido el caso de `INVENTARIO_BACKEND` ausente o vacía (que en local significa `sqlite`). El mensaje SHALL nombrar `INVENTARIO_BACKEND` y el valor requerido `supabase`. En producción nunca SHALL crearse ni abrirse un archivo SQLite.

#### Scenario: Backend ausente en producción
- **GIVEN** `INVENTARIO_BACKEND` no definida y el resto de la configuración completa
- **WHEN** se carga el arranque de producción
- **THEN** falla con un error que menciona `INVENTARIO_BACKEND` y `supabase`
- **AND** no se crea ningún archivo de base SQLite

#### Scenario: Backend sqlite explícito en producción
- **GIVEN** `INVENTARIO_BACKEND=sqlite`
- **WHEN** se carga el arranque de producción
- **THEN** falla con el mismo error

#### Scenario: Backend supabase en producción
- **GIVEN** `INVENTARIO_BACKEND=supabase` (sin importar mayúsculas) y `SECRET_KEY`, `SUPABASE_URL` y `SUPABASE_KEY` definidas
- **WHEN** se carga el arranque de producción
- **THEN** expone la aplicación sin error y sin conectarse todavía a la base

### Requirement: Variables obligatorias de producción
El arranque de producción SHALL exigir `SECRET_KEY`, `SUPABASE_URL` y `SUPABASE_KEY` no vacías (solo espacios cuenta como vacía). Si falta alguna SHALL fallar con un mensaje que nombre cada variable faltante y nunca SHALL incluir el valor de ninguna variable. `ADMIN_DEFAULT_PASSWORD` e `INVENTARIO_DB_PATH` no SHALL ser necesarias en producción.

#### Scenario: Falta SECRET_KEY
- **GIVEN** backend `supabase`, URL y clave de Supabase definidas y `SECRET_KEY` vacía
- **WHEN** se carga el arranque de producción
- **THEN** falla con un error que menciona `SECRET_KEY`

#### Scenario: Faltan las dos variables de Supabase
- **GIVEN** backend `supabase`, `SECRET_KEY` definida y `SUPABASE_URL` y `SUPABASE_KEY` ausentes
- **WHEN** se carga el arranque de producción
- **THEN** falla con un error que menciona `SUPABASE_URL` y `SUPABASE_KEY`

#### Scenario: El error no filtra valores
- **GIVEN** `SECRET_KEY` y `SUPABASE_KEY` con valores conocidos y `SUPABASE_URL` vacía
- **WHEN** se carga el arranque de producción
- **THEN** el mensaje de error no contiene ninguno de esos valores

#### Scenario: Sin contraseña inicial del admin
- **GIVEN** la configuración de producción completa y `ADMIN_DEFAULT_PASSWORD` no definida
- **WHEN** la aplicación de producción arranca contra una base con el esquema aplicado
- **THEN** arranca sin crear usuarios ni generar contraseñas y el log no contiene ninguna contraseña

### Requirement: Cookie de sesión segura en producción
En producción la cookie de sesión SHALL emitirse siempre con los atributos `Secure`, `HttpOnly` y `SameSite=Lax`, aunque `SESSION_HTTPS_ONLY` esté ausente o en `false`. La vigencia y el nombre de la cookie SHALL ser los mismos que en local.

#### Scenario: Login en producción
- **GIVEN** la aplicación de producción con `SESSION_HTTPS_ONLY` no definida
- **WHEN** un usuario inicia sesión con credenciales válidas
- **THEN** la cabecera `Set-Cookie` de la sesión incluye `Secure`, `HttpOnly` y `SameSite=lax`

#### Scenario: Local sin cambios
- **GIVEN** el arranque local con `SESSION_HTTPS_ONLY=false`
- **WHEN** un usuario inicia sesión
- **THEN** la cookie de sesión no incluye `Secure`, como hasta ahora

### Requirement: Mismas URLs en producción que en local
La aplicación de producción SHALL atender las mismas rutas que la local: páginas (`/`, `/inventario`, `/ordenes`, `/reportes`) con sus redirecciones según la sesión y sus cabeceras de seguridad, archivos estáticos bajo `/static/`, la API bajo `/api/` y la documentación interactiva en `/docs`.

#### Scenario: Página de login y estáticos
- **GIVEN** la aplicación de producción sin sesión
- **WHEN** se pide `/` y luego `/static/js/login.js`
- **THEN** `/` responde 200 con el HTML del login y la cabecera `X-Frame-Options: DENY`
- **AND** el script responde 200 con su contenido

#### Scenario: Página protegida sin sesión
- **GIVEN** la aplicación de producción sin sesión
- **WHEN** se pide `/inventario`
- **THEN** responde 303 hacia `/`

### Requirement: Arranque local sin cambios
El arranque local existente (`inventario.api.main:app`) SHALL conservar su comportamiento: SQLite por defecto, lectura de `.env`, `SESSION_HTTPS_ONLY` respetada y sin exigir variables de Supabase cuando el backend es `sqlite`.

#### Scenario: Local con SQLite
- **GIVEN** `INVENTARIO_BACKEND` no definida y `SECRET_KEY` definida
- **WHEN** se arranca la aplicación local
- **THEN** arranca sobre SQLite sin pedir `SUPABASE_URL` ni `SUPABASE_KEY`

### Requirement: Configuración de despliegue sin secretos
Los archivos de configuración de despliegue versionados SHALL contener solo configuración no sensible: no SHALL declarar valores de variables de entorno, claves ni URLs de proyectos Supabase. Las variables SHALL cargarse únicamente en el panel del proveedor de hosting.

#### Scenario: Configuración válida y sin variables
- **WHEN** se inspecciona la configuración de despliegue versionada
- **THEN** es JSON válido, no tiene sección de variables de entorno ni de build con valores, y no contiene `supabase.co`, `sb_secret_` ni `eyJ`

#### Scenario: Región de la función fijada
- **WHEN** se inspecciona la configuración de despliegue versionada
- **THEN** declara explícitamente la región `iad1`

#### Scenario: El paquete conserva lo que la app necesita
- **WHEN** se inspeccionan las exclusiones del paquete de la función
- **THEN** excluyen tests y documentación de planificación
- **AND** no excluyen `static/` ni el paquete `inventario/`

### Requirement: Repositorio sin secretos versionados
Ningún archivo versionado SHALL contener una clave de Supabase (secreta `sb_secret_…`, publicable `sb_publishable_…` o JWT `eyJ…`), una URL de proyecto `https://<ref>.supabase.co` real ni una asignación con valor de `SECRET_KEY`, `SUPABASE_KEY`, `SUPABASE_TEST_KEY` o `ADMIN_DEFAULT_PASSWORD`. La verificación SHALL informar archivo y línea sin imprimir el valor encontrado.

#### Scenario: Repositorio limpio
- **WHEN** se escanean los archivos versionados
- **THEN** no hay hallazgos

#### Scenario: El escáner detecta un secreto
- **GIVEN** un texto con una línea que contiene una clave secreta de Supabase con el formato real (armada en tiempo de ejecución, nunca escrita literal en el repo)
- **WHEN** se lo escanea
- **THEN** informa esa línea y el tipo de hallazgo, sin el valor de la clave

#### Scenario: Valores de ejemplo cortos no son hallazgos
- **GIVEN** un texto con el prefijo `sb_secret_` seguido de un valor corto de ejemplo o una cookie de test `eyJ…` con segmentos cortos
- **WHEN** se lo escanea
- **THEN** no hay hallazgos

### Requirement: Archivos locales sensibles ignorados por git
El repositorio SHALL ignorar `.env` y cualquier otro `.env.*` local salvo `.env.example`, las bases SQLite (`*.db`, incluidas sus copias de respaldo), la carpeta local de vinculación con el hosting (`.vercel/`) y la memoria local del agente (`.engram/`, que no se publica en un repositorio público).

#### Scenario: Archivos ignorados
- **WHEN** se consulta a git por `.env`, `.env.local`, `dev-local.bak-6.db`, `.vercel/project.json` y `.engram/chunks/x.jsonl.gz`
- **THEN** todos figuran como ignorados

#### Scenario: Plantilla versionable
- **WHEN** se consulta a git por `.env.example`
- **THEN** no figura como ignorado

### Requirement: Plantilla de variables completa
`.env.example` SHALL declarar, sin valores, cada variable de entorno que lee la configuración de la aplicación.

#### Scenario: Variable nueva en la configuración
- **GIVEN** que la configuración de la aplicación lee una variable
- **WHEN** se compara con `.env.example`
- **THEN** la variable figura en `.env.example` con valor vacío

### Requirement: Dependencias y versión de Python fijadas
Las dependencias de producción SHALL declararse con versión exacta (`==`) y sin las herramientas de test (`httpx` solo en las dependencias de desarrollo). La versión de Python del despliegue SHALL declararse en el repositorio y coincidir con una versión soportada por el hosting.

#### Scenario: Dependencias de producción
- **WHEN** se inspecciona el archivo de dependencias de producción
- **THEN** cada línea de paquete usa `==`, incluye `fastapi` y `supabase` y no declara `httpx`

#### Scenario: Versión de Python declarada
- **WHEN** se inspecciona la versión de Python declarada
- **THEN** es una versión `3.x` soportada por el hosting

### Requirement: Guía de despliegue documentada
El README SHALL incluir una guía de despliegue que cubra, en orden: requisitos previos, publicación en GitHub, proyecto en Vercel, variables requeridas por nombre (sin valores), verificación, rotación de claves y vuelta atrás. La guía SHALL indicar que el admin no se siembra en producción y que el repositorio es público, por lo que los secretos viven solo en las variables del hosting.

#### Scenario: Variables documentadas
- **WHEN** se lee la guía de despliegue
- **THEN** nombra `INVENTARIO_BACKEND`, `SECRET_KEY`, `SUPABASE_URL` y `SUPABASE_KEY` y no contiene valores reales

#### Scenario: Repositorio público
- **WHEN** se lee la guía de despliegue
- **THEN** indica que el repositorio es público y no recomienda hacerlo privado

#### Scenario: Sin re-seed
- **WHEN** se lee la guía de despliegue
- **THEN** indica que no se ejecuta el seed del admin ni se define `ADMIN_DEFAULT_PASSWORD` en producción
