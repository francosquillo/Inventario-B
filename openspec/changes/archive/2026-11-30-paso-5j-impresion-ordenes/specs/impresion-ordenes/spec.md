# Spec Delta — impresion-ordenes

## Purpose

Define cómo la web imprime una orden de trabajo con el formato de orden de servicio del taller (referencia provista por el usuario), con todos sus datos, legible en blanco y negro y en A4.

## ADDED Requirements

### Requirement: Exportar PDF de una orden
En `/ordenes`, cada orden SHALL conservar su botón "Exportar PDF" (nombre accesible "Exportar PDF de la orden OT-XXXX"), que abre el diálogo de impresión del navegador con la hoja de esa orden, desde el que se puede imprimir o "Guardar como PDF". No SHALL haber un botón que exporte la lista completa. La exportación SHALL NOT llamar a la API ni modificar datos y SHALL usar la orden ya cargada en la lista.

#### Scenario: Exportar una orden
- **GIVEN** `/ordenes` con `OT-0043` y `OT-0042` listadas
- **WHEN** el usuario pulsa "Exportar PDF" en `OT-0043`
- **THEN** se abre el diálogo de impresión con la hoja de `OT-0043`
- **AND** la hoja no muestra `OT-0042` ni los botones "Editar", "Exportar PDF" o "Eliminar"
- **AND** no se envía ninguna petición a la API

#### Scenario: Lista intacta tras exportar
- **GIVEN** la lista filtrada con Desde `2026-11-16`
- **WHEN** el usuario exporta una orden y cierra el diálogo
- **THEN** la pantalla muestra la misma lista filtrada, con todas sus órdenes, y el título de la pestaña original

#### Scenario: Nombre de archivo sugerido
- **GIVEN** la fecha local 2026-11-30
- **WHEN** el usuario exporta `OT-0043`
- **THEN** el nombre propuesto es `orden-OT-0043-2026-11-30`

#### Scenario: Sin órdenes no hay exportación
- **WHEN** la lista muestra "No hay órdenes" o "No hay órdenes en ese período"
- **THEN** no se ve ningún botón "Exportar PDF"

### Requirement: Cabecera y datos de la hoja de una orden
La hoja SHALL empezar con "Inventario", el título "ORDEN DE SERVICIO" y, a la derecha, "Orden N°: <número>". Debajo SHALL mostrar Cliente, Celular, Casco, Motor y Tráiler a la izquierda y Fecha, Ingreso y Egreso a la derecha, siempre con su etiqueta; un dato vacío SHALL quedar en blanco. No SHALL imprimirse el usuario creador.

#### Scenario: Orden con todos los datos
- **GIVEN** `OT-0043` con fecha 2026-11-20, cliente "UBEIRA, Fernando", celular "11 5555-1234", casco "SAFARI 550", motor "Mercury 60", tráiler "Tráiler 1 eje", ingreso 2026-11-20 y egreso 2026-11-29
- **WHEN** se exporta `OT-0043`
- **THEN** la hoja muestra "ORDEN DE SERVICIO", "Orden N°: OT-0043", "Cliente: UBEIRA, Fernando", "Celular: 11 5555-1234", "Casco: SAFARI 550", "Motor: Mercury 60", "Tráiler: Tráiler 1 eje", "Fecha: 20-nov-26", "Ingreso: 20-nov-26" y "Egreso: 29-nov-26"

#### Scenario: Orden sin datos del cliente
- **GIVEN** `OT-0041` con fecha 2026-11-15 y sin cliente, celular, casco, motor, tráiler, ingreso ni egreso
- **WHEN** se exporta `OT-0041`
- **THEN** la hoja muestra las etiquetas Cliente, Celular, Casco, Motor, Tráiler, Ingreso y Egreso con el valor en blanco, y "Fecha: 15-nov-26"
- **AND** no muestra el usuario que creó la orden

### Requirement: Servicio general e insumos en la hoja
La tabla de la hoja SHALL tener las columnas N°, Descripción, SI/NO, Precio de servicio, Cantidad, Precio de insumo y Código. Si la orden tiene servicio general, SHALL mostrar la fila-encabezado "SERVICIO: <nombre>" y sus chequeos numerados desde 1 con un único precio para todo el servicio. Luego SHALL mostrar la fila-encabezado "INSUMOS" con cada componente (nombre, cantidad, importe y código) y la fila "SUBTOTAL SERVICIO BÁSICO" con el precio del servicio general y el subtotal de ítems.

#### Scenario: Orden con servicio general e insumos
- **GIVEN** `OT-0043` con el servicio "Servicio 20 hs" a 29250000 con los chequeos "Inspección motor" y "Cambio de aceite", y los componentes `9013` "Aceite Motor x Galón" x 1 a 7380000 y `B-02` "Filtro" x 2 sin importe
- **WHEN** se exporta `OT-0043`
- **THEN** la hoja muestra "SERVICIO: Servicio 20 hs", "1 Inspección motor" y "2 Cambio de aceite" con un solo precio "$ 292.500,0"
- **AND** bajo "INSUMOS" muestra "Aceite Motor x Galón", "1", "$ 73.800,0", "9013" y "Filtro", "2", "—", "B-02"
- **AND** la fila "SUBTOTAL SERVICIO BÁSICO" muestra "$ 292.500,0" y "$ 73.800,0"

#### Scenario: Orden sin servicio general
- **GIVEN** `OT-0041` sin servicio general y con el componente `A-01` x 2 a 1200000
- **WHEN** se exporta `OT-0041`
- **THEN** la hoja no muestra ninguna fila "SERVICIO:"
- **AND** la fila "SUBTOTAL SERVICIO BÁSICO" muestra "—" en servicio y "$ 12.000,0" en insumos

#### Scenario: Componente dado de baja
- **GIVEN** la orden `OT-0001` con el componente `C-99` cuyo producto quedó dado de baja
- **WHEN** se exporta `OT-0001`
- **THEN** la hoja incluye `C-99` con su nombre y cantidad

### Requirement: Servicios adicionales en la hoja
Si la orden tiene servicios adicionales, la hoja SHALL mostrar después del subtotal del servicio básico la fila-encabezado "SERVICIOS ADICIONALES" y cada uno, en el orden de la API, con su precio en la columna Servicio ("—" si no tiene). Sin servicios adicionales, la sección SHALL NOT mostrarse.

#### Scenario: Orden con servicios adicionales
- **GIVEN** `OT-0043` con "Cambio preventivo del rotor" a 1500000 y "Pulido" sin precio
- **WHEN** se exporta `OT-0043`
- **THEN** bajo "SERVICIOS ADICIONALES" se ven "Cambio preventivo del rotor" con "$ 15.000,0" y "Pulido" con "—"

#### Scenario: Orden sin servicios adicionales
- **GIVEN** `OT-0041` sin servicios adicionales
- **WHEN** se exporta `OT-0041`
- **THEN** la hoja no muestra "SERVICIOS ADICIONALES"

### Requirement: Chequeo final en la hoja
La hoja SHALL mostrar siempre la fila-encabezado "CHEQUEO FINAL" con los seis ítems de la lista fija, numerados 1 a 6 en su orden, y en la columna "SI/NO" (antes del precio de servicio, donde la referencia tiene HORAS) el texto "SI" si el ítem se hizo o "NO" si no se hizo (decisión del usuario, 2026-11-30; reemplaza en papel el formato "[✓] … Hecho" / "[ ] … No se hizo" de C-06i). Un ítem hecho SHALL mostrar su precio en la columna Servicio ("—" si no tiene); uno no hecho, sin precio.

#### Scenario: Chequeo parcial
- **GIVEN** `OT-0043` con el chequeo "Limpieza de cortesía" a 15000000 y "Entrega" sin precio
- **WHEN** se exporta `OT-0043`
- **THEN** bajo "CHEQUEO FINAL" se ven, en orden y con el SI/NO antes del precio, "1 Combustible NO", "2 Puesta en marcha NO", "3 Check-list y verificación final NO", "4 Prueba en el lago NO", "5 Limpieza de cortesía SI $ 150.000,0" y "6 Entrega SI —"
- **AND** la columna Código de esos seis ítems queda vacía
- **AND** la hoja no muestra "[✓]", "Hecho" ni "No se hizo"

#### Scenario: Orden sin chequeo
- **GIVEN** `OT-0041` sin ítems de chequeo marcados
- **WHEN** se exporta `OT-0041`
- **THEN** "CHEQUEO FINAL" lista los seis ítems, cada uno con "NO" y sin precio

#### Scenario: Marca legible sin color
- **GIVEN** la hoja de `OT-0043` impresa en blanco y negro
- **WHEN** se lee "CHEQUEO FINAL"
- **THEN** cada ítem se distingue como hecho o no hecho por el texto "SI" o "NO", sin depender del color

### Requirement: Totales de la hoja
Al final de la tabla la hoja SHALL mostrar la fila "SUBTOTAL" con el subtotal de servicios y el subtotal de ítems, y la fila "TOTAL" con el total, con los valores que devuelve la API para esa orden (no recalculados en el navegador).

#### Scenario: Totales con chequeo y adicionales
- **GIVEN** `OT-0043` con subtotal de servicios 45750000, subtotal de ítems 7380000 y total 53130000 según la API
- **WHEN** se exporta `OT-0043`
- **THEN** la fila "SUBTOTAL" muestra "$ 457.500,0" y "$ 73.800,0" y la fila "TOTAL" muestra "$ 531.300,0"

#### Scenario: Orden sin precios
- **GIVEN** `OT-0041` creada antes de existir los precios
- **WHEN** se exporta `OT-0041`
- **THEN** "SUBTOTAL" muestra "$ 0,0" y "$ 0,0" y "TOTAL" muestra "$ 0,0"

### Requirement: Leyendas al pie de la hoja
Después de los totales, la hoja de una orden SHALL imprimir siempre el mismo texto fijo de la referencia (decisión del usuario, 2026-11-30): "PRECIOS DE INSUMOS IVA INCLUIDO", "PRECIOS DE MANO DE OBRA IVA INCLUIDO" y las tres notas "****" sobre el filtro RAMA, los filtros de combustible y el aceite de pata. Las leyendas SHALL NOT imprimirse en el inventario ni en el reporte.

#### Scenario: Leyendas en la hoja de una orden
- **WHEN** se exporta cualquier orden
- **THEN** debajo de "TOTAL" se leen "PRECIOS DE INSUMOS IVA INCLUIDO" y "PRECIOS DE MANO DE OBRA IVA INCLUIDO"
- **AND** las notas "**** Repuesto filtro RAMA: se cotiza en base a la presunción que tiene este tipo de repuesto externo. En caso de tener otro filtro se re cotizara o en caso de no tener no se cobra. En el caso que la embarcación no posea filtro externo, se recomienda su instalación (No Incluida en este presupuesto).", "**** Los filtros de combustible serán reemplazados según el chequeo del técnico. En caso de no ser necesario, se descuenta el valor del insumo del presupuesto. NO alterando el valor del svs." y "**** El aceite de Pata se controla y el técnico evalúa la necesidad del cambio o no."

#### Scenario: Sin leyendas en otros documentos
- **WHEN** se exporta el inventario o un reporte
- **THEN** el documento no muestra "IVA INCLUIDO" ni las notas "****"

### Requirement: Formato de importes impresos
En los documentos impresos los importes SHALL mostrarse como "$ " seguido de los pesos con punto de miles y coma decimal, con un decimal cuando los centavos terminan en 0 y dos en otro caso, sin perder centavos; un importe vacío SHALL mostrarse "—". La pantalla SHALL NOT cambiar su formato.

#### Scenario: Importes con y sin centavos
- **WHEN** se exportan los importes 7380000, 1250050, 1250055, 5 y 0
- **THEN** se leen "$ 73.800,0", "$ 12.500,5", "$ 12.500,55", "$ 0,05" y "$ 0,0"

#### Scenario: Importe vacío
- **WHEN** se exporta un ítem sin importe
- **THEN** su importe se lee "—"

### Requirement: Formato de fechas impresas
En los documentos impresos las fechas SHALL mostrarse como día de dos dígitos, mes abreviado en minúsculas en español y año de dos dígitos, separados por guiones (`DD-mmm-AA`). Los nombres de archivo sugeridos SHALL seguir usando `AAAA-MM-DD`.

#### Scenario: Fechas impresas
- **WHEN** se exportan las fechas 2026-11-20, 2026-01-05 y 2027-09-30
- **THEN** se leen "20-nov-26", "05-ene-26" y "30-sep-27"

### Requirement: Hoja legible en blanco y negro y en A4
La hoja de la orden SHALL imprimirse en A4 con fondo blanco y texto negro, sin controles de la app, con filas-encabezado grises que también se distinguen sin color (mayúsculas y negrita), y SHALL repetir el encabezado de columnas y evitar partir una fila al pasar de página.

#### Scenario: Impresión en blanco y negro
- **GIVEN** la pantalla con el tema oscuro
- **WHEN** se exporta `OT-0043` en una impresora en blanco y negro
- **THEN** la hoja tiene fondo blanco y texto negro, sin botones, y cada sección se distingue por su título en mayúsculas y negrita

#### Scenario: Orden larga
- **GIVEN** una orden con 60 componentes
- **WHEN** se exporta
- **THEN** la tabla continúa en la página siguiente con el encabezado de columnas repetido y ninguna fila partida
