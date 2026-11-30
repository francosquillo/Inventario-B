# Spec Delta — exportacion-pdf

## MODIFIED Requirements

### Requirement: Encabezado del documento exportado
El documento exportado SHALL empezar con un encabezado mínimo común a todos los documentos (revisión pedida por el usuario, 2026-11-24; estilo común de C-06j, 2026-11-30): la línea "Inventario", el título de lo exportado y, a la derecha, una línea con la cantidad de elementos exportados y la fecha en formato `DD-mmm-AA` (productos del inventario; en una orden, "Orden N°: <número>" según `impresion-ordenes`). El encabezado SHALL NOT incluir el criterio de búsqueda ni de filtros, el usuario de la sesión, la hora de generación ni "Creada por". Este encabezado SHALL NOT verse en pantalla.

#### Scenario: Encabezado del inventario con búsqueda
- **GIVEN** el usuario `admin` buscó `tor` y se ven 2 de 12 productos, el 2026-11-24
- **WHEN** exporta el inventario
- **THEN** el documento empieza con "Inventario", el título "Inventario" y la línea "2 productos · 24-nov-26"
- **AND** no muestra la búsqueda `tor`, el usuario `admin` ni la hora

#### Scenario: Encabezado del inventario completo
- **GIVEN** no hay búsqueda aplicada y hay 64 productos, el 2026-11-24
- **WHEN** el usuario exporta
- **THEN** el encabezado dice "Inventario" y "64 productos · 24-nov-26", sin línea de criterio

#### Scenario: Oculto en pantalla
- **WHEN** se ve `/inventario`, `/ordenes` o `/reportes` en pantalla
- **THEN** el encabezado de exportación no es visible

### Requirement: Hoja de impresión clara
El documento exportado SHALL usar fondo blanco y texto oscuro (independiente del tema oscuro de pantalla), en A4, y SHALL ocultar la cabecera de la app, la navegación, los botones, los campos de búsqueda y filtros, las alertas, los modales y la columna de acciones. Los datos de la tabla SHALL conservarse completos, sin recortes ni scroll horizontal. Todos los documentos (inventario, reporte y orden) SHALL compartir el mismo estilo: tipografía, tablas con bordes finos y encabezado de columnas en una fila gris en mayúsculas y negrita, legible también en blanco y negro.

#### Scenario: Sin controles en el papel
- **WHEN** se exporta el inventario
- **THEN** el documento no muestra "Cerrar sesión", "Nuevo ingreso", "Exportar PDF", el campo de búsqueda ni la columna "Eliminar"

#### Scenario: Colores para papel
- **GIVEN** la pantalla con el tema oscuro
- **WHEN** se exporta cualquier vista
- **THEN** el documento tiene fondo blanco y texto oscuro

#### Scenario: Marcas sin depender del color
- **GIVEN** un producto con stock 0
- **WHEN** se exporta el inventario
- **THEN** su stock se lee "0 (sin stock)" en el documento

#### Scenario: Mismo estilo en todos los documentos
- **GIVEN** el inventario, un reporte generado y una orden
- **WHEN** el usuario exporta o imprime cada uno
- **THEN** los tres documentos empiezan con "Inventario" y su título, y sus tablas tienen el encabezado de columnas en una fila gris en mayúsculas y negrita
