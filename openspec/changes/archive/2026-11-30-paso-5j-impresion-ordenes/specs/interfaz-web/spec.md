# Spec Delta — interfaz-web

## MODIFIED Requirements

### Requirement: Exportar el inventario a PDF
"Exportar PDF" en `/inventario` SHALL exportar, según `exportacion-pdf`, exactamente las filas visibles (todas o el resultado de la búsqueda y del filtro de categoría), agrupadas por categoría (decisión del usuario, 2026-11-30): una fila-encabezado gris por categoría con su nombre, en orden alfabético, y el grupo "Sin categoría" al final; dentro de cada grupo, los productos en el orden de la tabla, con columnas Código, Nombre y Stock (sin columna Categoría). Un grupo sin productos visibles SHALL NOT imprimirse. El documento SHALL llevar el título "Inventario", la cantidad de filas exportadas y la fecha de exportación en formato `DD-mmm-AA`; con una categoría elegida, la línea del encabezado SHALL empezar con el nombre de esa categoría ("Sin categoría" incluido). El texto de búsqueda y el usuario no se imprimen (revisión pedida por el usuario, 2026-11-24).

#### Scenario: Exportar el resultado de una búsqueda
- **GIVEN** la búsqueda `tor` que muestra `A-01` (sin categoría) y `D-07` (categoría "Tornillería") y el filtro en "Todas las categorías"
- **WHEN** el usuario pulsa "Exportar PDF"
- **THEN** el documento muestra el grupo "Tornillería" con `D-07` y después el grupo "Sin categoría" con `A-01`, con "2 productos" y sin mostrar «tor»
- **AND** no muestra grupos de otras categorías

#### Scenario: Exportar una categoría
- **GIVEN** el filtro en "Aceite" que muestra 3 productos
- **WHEN** el usuario pulsa "Exportar PDF" el 2026-11-24
- **THEN** el documento muestra un único grupo "Aceite" con esos 3 productos y la línea "Aceite · 3 productos · 24-nov-26"

#### Scenario: Exportar todo el inventario
- **GIVEN** 12 productos, el campo "Buscar" vacío y el filtro en "Todas las categorías"
- **WHEN** el usuario pulsa "Exportar PDF"
- **THEN** el documento lista los 12 productos con "12 productos", agrupados por categoría

#### Scenario: Orden de los grupos
- **GIVEN** productos visibles de las categorías "Repuestos", "aceite" y "Filtros" y dos productos sin categoría
- **WHEN** el usuario exporta el inventario
- **THEN** los grupos salen en el orden "aceite", "Filtros", "Repuestos" y "Sin categoría", sin distinguir mayúsculas ni acentos al ordenar
- **AND** cada producto aparece una sola vez, bajo su categoría, en el orden en que estaba en la tabla

#### Scenario: Sin columna Categoría en el papel
- **WHEN** el usuario exporta el inventario
- **THEN** la tabla impresa tiene las columnas Código, Nombre y Stock, y la categoría se lee solo en la fila-encabezado del grupo

### Requirement: Encabezado del PDF del reporte
El documento exportado del reporte SHALL empezar, según el encabezado común de `exportacion-pdf`, con el título "Reporte de productos en órdenes" y una sola línea "DD-mmm-AA a DD-mmm-AA · N productos" con el `hasta` efectivo del reporte generado, precedida de "CÓDIGO · Nombre · " cuando se filtró por un producto; sin usuario ni hora.

#### Scenario: Encabezado del reporte del mes
- **GIVEN** un reporte generado del 2026-11-01 al 2026-11-24 con 5 productos
- **WHEN** el usuario exporta
- **THEN** el documento empieza con "Reporte de productos en órdenes" y "01-nov-26 a 24-nov-26 · 5 productos"

#### Scenario: Encabezado con Hasta vacío
- **GIVEN** un reporte generado el 2026-11-24 con Desde `2026-11-01` y Hasta vacío, con 3 productos
- **WHEN** el usuario exporta
- **THEN** la línea del encabezado es "01-nov-26 a 24-nov-26 · 3 productos"

#### Scenario: Encabezado de un producto
- **GIVEN** un reporte generado de `A-01 · Tornillo` del 2026-11-01 al 2026-11-24
- **WHEN** el usuario exporta
- **THEN** la línea del encabezado es "A-01 · Tornillo · 01-nov-26 a 24-nov-26 · 1 producto"

## REMOVED Requirements

### Requirement: Exportar una orden a PDF
**Reason**: C-06j reemplaza el contenido del PDF de una orden (tarjeta de pantalla reordenada para papel) por la hoja con formato de orden de servicio, a pedido del usuario (2026-11-30). El botón "Exportar PDF" de cada orden se conserva con el mismo texto.
**Migration**: el mismo botón "Exportar PDF" de la orden produce la hoja nueva, con el mismo nombre de archivo; su comportamiento y contenido pasan a la capability `impresion-ordenes` (requisito "Exportar PDF de una orden" y siguientes).

### Requirement: Chequeo final completo en el PDF de una orden
**Reason**: el chequeo final completo pasa a la hoja de la orden de C-06j y, por decisión del usuario (2026-11-30), en papel cada uno de los seis ítems se marca "SI" / "NO" como la referencia, en lugar de "[✓] … Hecho" / "[ ] … No se hizo".
**Migration**: ver el requisito "Chequeo final en la hoja" de `impresion-ordenes`; los seis ítems siguen listándose siempre. La pantalla no cambia.
