# Proposal — paso-6b-migracion-datos-supabase (C-07b)

## Why

El usuario viene cargando datos reales (usuarios, unos 55 productos, órdenes, movimientos) en su SQLite local `dev-local.db`. Para operar en producción sobre Supabase (C-07) sin perder historial, pidió (2026-11-30) **migrar esos datos una única vez** a la base Supabase de producción. Se separó de C-07 a pedido del usuario (Q1, 2026-11-30): C-07 entrega el backend Supabase verificado; este change lo usa como destino.

Governance **CRÍTICO**: datos reales, hashes de contraseña, teléfonos de clientes y una clave secreta con acceso total. La ejecución real es un paso **manual del usuario** posterior a apply + verify, con aprobación explícita.

## What Changes

- **Herramienta de operador de un solo uso** `python -m inventario.herramientas.migrar_a_supabase --origen <ruta>` (`--origen` obligatorio y sin default; la base real es `dev-local.db`; los backups `.bak-*` no se migran).
- **Origen intocable**: se abre en solo lectura; se verifica que tenga el esquema vigente (C-06j); nunca se migra ni se modifica.
- **Validación previa** de todas las filas contra las restricciones de Postgres de C-07, con informe completo (tabla, id, motivo) y sin escribir si hay problemas: unicidad `lower()` más estricta que `NOCASE`, `created_at` legado en UTC sin offset (se convierte a `-03:00`), fechas no interpretables, caracteres NUL, FK huérfanas, `fecha_egreso < fecha_ingreso`.
- **`--simular`**: conteos por tabla y tamaño de los datos, sin escribir. Si el tamaño supera el tope (5 MB por defecto) se aborta, también en la ejecución real.
- **Destino vacío obligatorio**: se niega si hay usuarios, productos, órdenes o movimientos, o catálogos distintos del seed. **Sin opción de reemplazo**: si el destino tiene datos, se recrea el proyecto.
- **Copia todo-o-nada** con la RPC temporal `importar_datos` (`supabase/importacion.sql`): una transacción, ids conservados, secuencias ajustadas, hashes/salts tal cual, snapshots, precios, chequeo final e historial de movimientos. `resumen_datos()` para la verificación posterior (conteos, stock total, sumas, max id).
- **Confirmación** escribiendo el identificador del proyecto destino; salida sin clave, hashes ni salts.
- **Clave secreta exclusiva para la migración**, revocada al terminar; `importar_datos` se borra después de migrar.
- **Fuera de alcance**: esquema, RPC de la app, repositorios y selector (C-07); despliegue (C-08); migraciones incrementales o repetidas.

## Capabilities

### New Capabilities
- `migracion-datos-supabase`: copia única, validada y todo-o-nada de una base SQLite existente a una base Supabase vacía, con simulación, tope de tamaño, verificación posterior y protecciones contra duplicar o perder datos.

### Modified Capabilities
<!-- Ninguna: no cambia el comportamiento de la app. -->

## Impact

- **Código nuevo**: `inventario/herramientas/origen_sqlite.py` (lectura, conversión, validación y resumen; puro), `inventario/herramientas/migrar_a_supabase.py` (CLI de operador), `supabase/importacion.sql`.
- **Código modificado**: ninguno de la app (usa `config` y el cliente Supabase de C-07).
- **Tests**: `tests/test_migracion_origen.py` (SQLite `:memory:`), `tests/test_migracion_supabase.py` (proyecto Supabase de prueba de C-07; skip sin credenciales, bloqueante en verify).
- **Requisitos del usuario**: proyecto de producción con `schema.sql` (C-07) e `importacion.sql`; clave secreta temporal en `.env`; backup `dev-local.bak-6.db`.
- **Datos**: `dev-local.db` nunca se modifica; la base de producción recibe los datos una sola vez.
- **KB al archivar**: 04 (migración), 09 (DD nueva de migración y nota sobre herramientas de operador vs. "No hay CLI"), 11 (Paso 6b) y `CHANGES.md`.
