# Spec Delta — migracion-datos-supabase

## Purpose

Permite pasar una única vez todos los datos reales de una base SQLite del sistema a una base Supabase vacía, sin pérdidas, sin duplicados y sin cambios parciales, para empezar a operar en producción con el historial completo.

## ADDED Requirements

### Requirement: Origen leído en solo lectura
La migración SHALL recibir la ruta del archivo SQLite de origen de forma explícita y SHALL abrirlo en modo solo lectura; nunca SHALL modificar, migrar ni crear el archivo de origen. Si el archivo no existe SHALL terminar con error sin crearlo.

#### Scenario: Archivo inexistente
- **WHEN** se ejecuta la migración con una ruta de origen que no existe
- **THEN** termina con error que nombra la ruta y no se crea ningún archivo

#### Scenario: Origen intacto
- **GIVEN** un archivo de origen con datos
- **WHEN** se ejecuta la migración (simulada o real, exitosa o fallida)
- **THEN** el contenido del archivo de origen no cambia

### Requirement: Origen con el esquema vigente
La migración SHALL verificar que el origen tenga todas las tablas y columnas del esquema vigente (hasta el chequeo final de órdenes) y, si falta alguna, SHALL terminar sin escribir indicando qué falta y que se arranque la app local sobre esa base para actualizarla.

#### Scenario: Origen de una versión anterior
- **GIVEN** un archivo SQLite sin la tabla `orden_chequeo_final`
- **WHEN** se ejecuta la migración
- **THEN** termina sin escribir y el mensaje nombra `orden_chequeo_final`

### Requirement: Validación previa contra las restricciones de Postgres
Antes de escribir nada, la migración SHALL validar cada fila del origen contra las restricciones del esquema Postgres (tipos, CHECK, unicidades sin distinguir mayúsculas, claves foráneas, fechas interpretables, texto sin caracteres nulos) y, si encuentra problemas, SHALL listarlos todos (tabla, id y motivo) y terminar sin escribir.

#### Scenario: Nombres que solo difieren en acentos y mayúsculas
- **GIVEN** un origen con las categorías "Ñandú" y "ñandú"
- **WHEN** se ejecuta la migración
- **THEN** reporta ambas filas como nombre duplicado y no escribe nada en el destino

#### Scenario: Fecha no interpretable
- **GIVEN** un movimiento del origen con fecha `ayer`
- **WHEN** se ejecuta la migración
- **THEN** reporta ese movimiento por id con el motivo y no escribe nada

#### Scenario: Origen válido
- **GIVEN** un origen sin problemas
- **WHEN** se ejecuta la validación
- **THEN** informa cero problemas y la migración puede continuar

### Requirement: Modo simulación
La migración SHALL ofrecer un modo simulación que lee y valida el origen, consulta el estado del destino y reporta la cantidad de filas por tabla que se copiarían y los problemas encontrados, sin escribir nada en el destino.

#### Scenario: Simulación
- **GIVEN** un origen con 120 productos y 45 órdenes y un destino vacío
- **WHEN** se ejecuta la migración en modo simulación
- **THEN** informa 120 en `productos` y 45 en `ordenes` (y el resto de las tablas)
- **AND** el destino sigue vacío

### Requirement: Destino vacío obligatorio
La migración SHALL negarse a escribir si el destino tiene alguna fila en `usuarios`, `productos`, `ordenes` o `movimientos`, o si sus catálogos difieren de los sembrados por el esquema. No SHALL existir ninguna opción para vaciar o reemplazar el destino: un destino con datos se resuelve recreando el proyecto.

#### Scenario: Destino con datos
- **GIVEN** un destino que ya tiene un producto
- **WHEN** se ejecuta la migración
- **THEN** termina sin escribir, informa que el destino no está vacío y que hay que usar un proyecto recién creado

#### Scenario: Destino recién creado
- **GIVEN** un destino con el esquema aplicado y solo los catálogos sembrados
- **WHEN** se ejecuta la migración
- **THEN** los catálogos sembrados se reemplazan por los del origen

#### Scenario: Segunda ejecución
- **GIVEN** una migración que ya se completó con éxito
- **WHEN** se ejecuta otra vez
- **THEN** termina sin escribir y no hay filas duplicadas

### Requirement: Tope de tamaño de la copia
La migración SHALL calcular el tamaño de los datos a enviar y, si supera el tope configurado (5 MB por defecto), SHALL terminar sin escribir informando el tamaño y el tope; nunca SHALL dividir la copia en partes.

#### Scenario: Datos por encima del tope
- **GIVEN** un origen cuyos datos ocupan más que el tope
- **WHEN** se ejecuta la migración (simulada o real)
- **THEN** informa el tamaño y el tope y el destino no recibe ninguna fila

#### Scenario: Base chica
- **GIVEN** un origen con unos 55 productos y su historial
- **WHEN** se ejecuta la simulación
- **THEN** informa un tamaño por debajo del tope y la migración puede continuar

### Requirement: Copia todo o nada
La migración SHALL copiar todas las tablas en una única transacción en la base destino, respetando el orden de las claves foráneas; si cualquier fila falla, el destino SHALL quedar exactamente como estaba antes de la ejecución.

#### Scenario: Falla a mitad de la copia
- **GIVEN** un destino vacío y un origen cuya última fila de `orden_items` es rechazada por la base
- **WHEN** se ejecuta la migración
- **THEN** termina con error y el destino no tiene ninguna fila nueva en ninguna tabla

### Requirement: Fidelidad de los datos copiados
La migración SHALL conservar los ids de todas las filas, los hashes y salts de contraseña tal cual (los usuarios entran con su misma contraseña), los instantes de `created_at` y de los movimientos con offset `-03:00`, los snapshots de procesos, servicio y chequeos de cada orden, los precios, los datos del cliente, el chequeo final y todo el historial de movimientos.

#### Scenario: Login con la contraseña de siempre
- **GIVEN** un usuario del origen con contraseña conocida
- **WHEN** la migración termina y la app corre con backend `supabase`
- **THEN** ese usuario inicia sesión con la misma contraseña

#### Scenario: Orden idéntica
- **GIVEN** una orden del origen con ítems con precio, procesos, servicio con chequeos, datos del cliente y chequeo final
- **WHEN** la migración termina
- **THEN** la API con backend `supabase` devuelve esa orden igual que la API con backend `sqlite` sobre el origen

#### Scenario: Fecha de creación sin offset en el origen
- **GIVEN** un usuario cuyo `created_at` en el origen es `2026-11-19 15:00:00` (UTC, sin offset)
- **WHEN** la migración termina
- **THEN** su `created_at` en el destino es el instante `2026-11-19T12:00:00-03:00`

### Requirement: Secuencias ajustadas después de copiar
Después de copiar con ids explícitos, la migración SHALL ajustar el generador de ids de cada tabla para que el próximo id sea mayor que el máximo copiado.

#### Scenario: Primera orden después de migrar
- **GIVEN** un origen cuyo mayor id de orden es 45
- **WHEN** la migración termina y se crea una orden nueva
- **THEN** la orden nueva tiene id mayor que 45 y se crea sin error

### Requirement: Verificación posterior
Al terminar la copia, la migración SHALL comparar origen y destino (cantidad de filas por tabla, suma de stock de productos, suma de cantidades de ítems y de movimientos) y SHALL informar el resultado; cualquier diferencia SHALL reportarse como error.

#### Scenario: Copia correcta
- **WHEN** la migración termina sin errores
- **THEN** informa que todas las tablas coinciden en cantidad de filas y que el stock total coincide

### Requirement: Salida sin secretos
La salida de la migración (simulación, errores y verificación) nunca SHALL incluir la clave de Supabase, hashes, salts ni contraseñas; para identificar el destino SHALL mostrar solo el identificador del proyecto y SHALL pedir confirmación antes de escribir.

#### Scenario: Confirmación del destino
- **WHEN** se ejecuta la migración real
- **THEN** muestra el identificador del proyecto destino y las cantidades a copiar y no escribe hasta que el operador confirma
