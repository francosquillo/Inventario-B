# Spec Delta — backend-supabase

## Purpose

Permite que el sistema persista en Supabase (PostgreSQL gestionado) en lugar del archivo SQLite local, con el mismo comportamiento observable, las mismas reglas de atomicidad y la clave de servicio protegida, para poder desplegarse en un servidor.

## ADDED Requirements

### Requirement: Selección del backend de datos por entorno
El sistema SHALL elegir el backend de datos según la variable de entorno `INVENTARIO_BACKEND`, que admite `sqlite` y `supabase`; si no está definida o está vacía SHALL usar `sqlite`. Un valor distinto SHALL impedir el arranque con un mensaje que nombre los valores admitidos.

#### Scenario: Variable ausente
- **GIVEN** `INVENTARIO_BACKEND` no definida
- **WHEN** la aplicación arranca
- **THEN** usa la base SQLite local como hasta ahora

#### Scenario: Backend Supabase
- **GIVEN** `INVENTARIO_BACKEND=supabase` y la configuración de Supabase completa
- **WHEN** la aplicación atiende un request
- **THEN** lee y escribe en la base Supabase y no crea ni abre ningún archivo SQLite

#### Scenario: Valor inválido
- **GIVEN** `INVENTARIO_BACKEND=postgres`
- **WHEN** la aplicación arranca
- **THEN** no arranca y el error indica que los valores válidos son `sqlite` y `supabase`

### Requirement: Configuración de Supabase obligatoria
Con backend `supabase`, el sistema SHALL exigir `SUPABASE_URL` y `SUPABASE_KEY` no vacías al arrancar; si falta alguna SHALL impedir el arranque con un mensaje que nombre la variable faltante y nunca SHALL mostrar el valor de ninguna de ellas.

#### Scenario: Falta la clave
- **GIVEN** `INVENTARIO_BACKEND=supabase` y `SUPABASE_KEY` no definida
- **WHEN** la aplicación arranca
- **THEN** no arranca y el error menciona `SUPABASE_KEY`

#### Scenario: Valores nunca expuestos
- **GIVEN** `INVENTARIO_BACKEND=supabase` con URL y clave definidas
- **WHEN** la aplicación arranca, atiende requests o falla
- **THEN** ni los logs ni las respuestas HTTP contienen el valor de `SUPABASE_KEY`

### Requirement: Esquema Postgres equivalente al de SQLite
La base Supabase SHALL tener las trece tablas del modelo de datos vigente con las mismas claves primarias, claves foráneas, borrados en cascada, unicidades (los nombres de catálogo únicos sin distinguir mayúsculas) y restricciones CHECK que la base SQLite, de modo que un dato que SQLite rechaza también sea rechazado por Postgres.

#### Scenario: Restricción de stock
- **GIVEN** la base Supabase inicializada con el esquema
- **WHEN** se intenta guardar un producto con stock -1
- **THEN** la base lo rechaza

#### Scenario: Nombre de categoría repetido con otra capitalización
- **GIVEN** una categoría "Motor"
- **WHEN** se intenta crear otra categoría con nombre "motor"
- **THEN** la base la rechaza por duplicada

#### Scenario: Catálogos sembrados al crear las tablas
- **WHEN** se aplica el esquema sobre una base vacía
- **THEN** existen las categorías `motor`, `aceite` y `filtro`, los procesos `cambio-motor`, `cambio-filtro` y `limpieza` y el servicio `servicio-20-hs` con sus tres chequeos

### Requirement: Identificadores que nunca se reutilizan
Los identificadores numéricos de las tablas en Supabase SHALL generarse automáticamente y nunca SHALL reutilizar un valor ya asignado, aunque la fila se borre.

#### Scenario: Orden borrada y creada otra
- **GIVEN** una orden con id 7 que es la de id más alto y luego se borra
- **WHEN** se crea una orden nueva
- **THEN** su id es mayor que 7

### Requirement: Operaciones multi-tabla atómicas en Supabase
Con backend `supabase`, cada operación que en SQLite es una transacción (ingreso, egreso, alta de producto, modificación de stock en lote, crear, editar y borrar orden, alta y modificación de servicio general) SHALL ejecutarse como una única unidad todo-o-nada en la base: ante cualquier rechazo o error no SHALL quedar ningún cambio parcial.

#### Scenario: Orden con un faltante de stock
- **GIVEN** los productos `P-1` con stock 5 y `P-2` con stock 1
- **WHEN** se crea una orden con 2 de `P-1` y 3 de `P-2`
- **THEN** la orden se rechaza por stock insuficiente de `P-2`
- **AND** el stock de `P-1` sigue en 5 y no existe la orden

#### Scenario: Edición con faltante
- **GIVEN** una orden existente y un producto con stock 0
- **WHEN** se edita la orden agregando 1 unidad de ese producto
- **THEN** la edición se rechaza y la orden y todos los stocks quedan como estaban

#### Scenario: Operaciones concurrentes sobre el mismo stock
- **GIVEN** un producto con stock 3
- **WHEN** se procesan al mismo tiempo dos egresos de 2 unidades
- **THEN** exactamente uno se confirma, el otro se rechaza por stock insuficiente y el stock final es 1

### Requirement: Paridad de comportamiento entre backends
Para una misma secuencia de operaciones, el backend `supabase` SHALL producir los mismos resultados que el backend `sqlite`: mismos datos devueltos y en el mismo orden, mismas excepciones de dominio y por lo tanto los mismos códigos HTTP y mensajes en español.

#### Scenario: Mismo rechazo
- **GIVEN** una orden `OT-1` existente en cualquiera de los dos backends
- **WHEN** se intenta crear otra orden `OT-1`
- **THEN** ambos backends responden 409 con el mismo mensaje

#### Scenario: Mismo orden de listado
- **GIVEN** las categorías "aceite", "Bujías" y "Zinc" cargadas en ambos backends
- **WHEN** se listan las categorías
- **THEN** ambos backends devuelven la misma secuencia

### Requirement: Fechas y horas en hora de Argentina
Con backend `supabase`, los instantes guardados (fecha de movimientos y de creación de órdenes y usuarios) SHALL conservar el instante exacto y SHALL devolverse con offset `-03:00`; los filtros por fecha (`desde`/`hasta`) SHALL interpretarse como días completos en hora de Argentina, igual que en SQLite.

#### Scenario: Movimiento cerca de medianoche
- **GIVEN** un movimiento registrado el 2026-11-30 a las 23:30 hora de Argentina
- **WHEN** se consultan los movimientos con `desde=2026-11-30` y `hasta=2026-11-30`
- **THEN** el movimiento aparece con fecha `2026-11-30T23:30:00-03:00`

### Requirement: Acceso a la base solo desde el backend
La base Supabase SHALL negar toda lectura, escritura y ejecución de funciones con las claves públicas (`anon`/publishable o usuarios de Supabase Auth); solo la clave secreta de servicio, usada exclusivamente por el backend, SHALL poder operar. El navegador nunca SHALL recibir la URL de Supabase ni ninguna clave.

#### Scenario: Clave pública contra una tabla
- **GIVEN** el esquema aplicado
- **WHEN** alguien consulta `usuarios` por la API de Supabase con la clave pública del proyecto
- **THEN** no obtiene ninguna fila

#### Scenario: Clave pública contra una función
- **GIVEN** el esquema aplicado
- **WHEN** alguien invoca la función de crear orden con la clave pública
- **THEN** la llamada se rechaza por falta de permiso y nada cambia

#### Scenario: Páginas y JavaScript servidos
- **WHEN** se descargan las páginas y los archivos estáticos de la app
- **THEN** no contienen la URL de Supabase ni ninguna clave

### Requirement: Seed del admin en Supabase por script explícito
Con backend `supabase`, el usuario `admin` SHALL crearse con un comando explícito que exige `ADMIN_DEFAULT_PASSWORD` no vacía, guarda solo el hash PBKDF2 con salt (mismo formato que SQLite) y no hace nada si `admin` ya existe. El arranque de la aplicación no SHALL crear usuarios en Supabase.

#### Scenario: Seed sin variable
- **GIVEN** `ADMIN_DEFAULT_PASSWORD` no definida
- **WHEN** se ejecuta el comando de seed contra Supabase
- **THEN** termina con error que pide la variable y no crea usuarios

#### Scenario: Seed repetido
- **GIVEN** `admin` ya existe en Supabase
- **WHEN** se ejecuta el comando de seed de nuevo
- **THEN** informa que ya existe y la contraseña de `admin` no cambia
