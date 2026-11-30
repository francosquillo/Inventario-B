# Proposal — paso-5j-impresion-ordenes (C-06j)

## Why

Hoy una orden solo sale en papel con "Exportar PDF" (C-06c), que imprime la tarjeta de pantalla reordenada: no se parece a la orden de servicio que el taller entrega al cliente. El usuario pasó como referencia obligatoria una orden real ("OS 257-26 UBEIRA (SAFARI).pdf", formato presupuesto / orden de servicio de un taller náutico) y pidió (2026-11-30) que **una orden se imprima con ese formato** y que **las demás impresiones** (inventario y reporte por fechas) **pasen a un estilo visual similar**. Va último en la Fase 2 porque imprime todo lo que agregaron C-06g..C-06i (servicio general, precios, datos del cliente, chequeo final).

Governance **BAJO/MEDIO**: solo lectura y presentación en el navegador; sin cambios de esquema, de API ni de datos. Componente visual con mockup gate (`system-and-mockups`, design system Revision 2, referencia `provided`).

## What Changes

Todas las preguntas quedaron decididas por el usuario el 2026-11-30 (ver "Preguntas para el usuario").

- **El botón "Exportar PDF" de cada orden se conserva** (mismo texto, mismo lugar en el detalle de la orden en `/ordenes`; decisión del usuario, 2026-11-30) y pasa a producir la hoja nueva: el diálogo del navegador permite imprimir o "Guardar como PDF"; nombre de archivo sugerido `orden-<número>-AAAA-MM-DD`, sin cambios. Los botones "Exportar PDF" del inventario y del reporte tampoco cambian. Sin pedidos a la API: usa la orden ya cargada en la lista.
- **Hoja de la orden** (formato de la referencia, adaptado a nuestros datos, sin marca ni logo de terceros; cabecera de texto "Inventario"), A4, legible en blanco y negro:
  - Cabecera: "Inventario", título "ORDEN DE SERVICIO" y, arriba a la derecha, "Orden N°: <número>".
  - Bloque de datos: Cliente, Celular, Casco, Motor, Tráiler a la izquierda; Fecha, Ingreso, Egreso a la derecha (siempre con su etiqueta; vacíos quedan en blanco para completar a mano — Q4 decidida).
  - Tabla principal con columnas **N° · Descripción · Servicio (SI/NO · precio) · Insumos (cant. · precio) · Código**, con filas-encabezado de sección grises:
    - **SERVICIO: <nombre del servicio general>** (si tiene): sus chequeos numerados 1..n y **un único precio** para todo el servicio (celda combinada).
    - **INSUMOS**: cada componente con nombre, cantidad, importe y código.
    - Fila **SUBTOTAL SERVICIO BÁSICO**: precio del servicio general · subtotal de ítems.
    - **SERVICIOS ADICIONALES** (si tiene): cada uno con su precio.
    - **CHEQUEO FINAL**: siempre los seis ítems fijos numerados, cada uno con **"SI"** (hecho, con su precio) o **"NO"** (no hecho) en la columna "SI/NO" del grupo Servicio, antes del precio (el lugar de HORAS en la referencia), como la referencia (decisión del usuario, 2026-11-30: reemplaza en papel el formato "[✓] … Hecho" / "[ ] … No se hizo" de C-06i).
    - Totales: **SUBTOTAL** (subtotal servicios · subtotal ítems) y **TOTAL**, tal como vienen de la API (no se recalculan).
  - **Leyendas al pie** (texto fijo de la referencia, constante en el frontend, sin esquema nuevo; decisión del usuario, 2026-11-30): "PRECIOS DE INSUMOS IVA INCLUIDO", "PRECIOS DE MANO DE OBRA IVA INCLUIDO" y las tres notas "****" (filtro RAMA, filtros de combustible, aceite de pata). Solo en la hoja de la orden.
  - Importes impresos con el formato de la referencia `$ 73.800,0` (sin perder centavos: `$ 12.500,55`) y fechas `20-nov-26` (Q2 y Q3 decididas).
- **Estilo de impresión común** para todas las salidas imprimibles: inventario (`/inventario`, C-06c), reporte de productos en órdenes (`/reportes`, C-06d) y la hoja de la orden comparten cabecera ("Inventario" + título + línea a la derecha), tipografía, tablas con bordes finos y filas-encabezado grises, fechas `24-nov-26` en el encabezado, blanco y negro, A4. El reporte conserva su contenido; el **inventario se imprime agrupado por categoría** (Q7): una fila gris por categoría en orden alfabético, "Sin categoría" al final, columnas Código · Nombre · Stock, solo las filas visibles (búsqueda y filtro de categoría aplicados). Los nombres de archivo siguen con `AAAA-MM-DD`.
- **Se retira** la hoja anterior de una orden (tarjeta de pantalla reordenada para papel: bloques "Servicio general", "Servicios adicionales", "Chequeo final" y resumen del C-06c/C-06f..C-06i), reemplazada por la nueva hoja.
- **Sin cambios de backend**: `GET /api/ordenes` ya devuelve todos los campos (verificado en `OrdenOut`).
- **Fuera de alcance** (sin campo en el modelo; ver preguntas): horas de mano de obra, N° de casco/tráiler, modelo/serie/año del motor, "RECEPCIÓN", "TRÁMITES ADMINISTRATIVOS", "Original"/"Duplicado"; PDF generado en el servidor; impresión de varias órdenes juntas.

## Preguntas para el usuario (decidir antes de los mockups / apply)

- ~~Q1~~ **Decidida (2026-11-30)**: los botones siguen diciendo "Exportar PDF" (también el de cada orden, que ahora produce la hoja nueva). No choca con nada: el botón ya existe con ese texto y nombre accesible.
- ~~Q2~~ **Decidida (2026-11-30)**: importes impresos como la referencia (`$ 73.800,0`; con centavos `$ 12.500,5` / `$ 12.500,55`); la pantalla sigue con `$ 73.800,00`.
- ~~Q3~~ **Decidida (2026-11-30)**: fechas impresas `20-nov-26` (hoja de la orden y encabezados de inventario y reporte).
- ~~Q4~~ **Decidida (2026-11-30)**: datos del cliente siempre impresos con su etiqueta (vacíos en blanco, para completar a mano).
- ~~Q5~~ **Decidida (2026-11-30)**: se omite lo que no tiene campo (horas, N° casco/tráiler, mod/serie/año del motor, Recepción, Trámites); la columna HORAS de la referencia se usa para el SI/NO del chequeo final. Si se quieren esos datos, se escriben dentro de Casco/Motor o van en un change aparte con esquema nuevo.
- ~~Q6~~ **Decidida (2026-11-30)**: la hoja de la orden lleva las leyendas de IVA y las tres notas "****" de la referencia, como texto fijo.
- ~~Q7~~ **Decidida (2026-11-30)**: el PDF del inventario se agrupa por categoría (fila gris por categoría, orden alfabético, "Sin categoría" al final, sin columna Categoría; se imprime lo filtrado por búsqueda y categoría, agrupado).

## Capabilities

### New Capabilities
- `impresion-ordenes`: impresión de una orden de trabajo con el formato de orden de servicio (botón "Exportar PDF" de la orden, cabecera, datos, tabla de servicio e insumos, servicios adicionales, chequeo final, totales, leyendas al pie y formatos de importe y fecha impresos).

### Modified Capabilities
- `exportacion-pdf`: encabezado común con "Inventario" y fecha `DD-mmm-AA`; estilo de impresión común (tablas con filas-encabezado grises, blanco y negro, A4) para todos los documentos.
- `interfaz-web`: se retiran los requisitos del contenido anterior del PDF de una orden (pasan a `impresion-ordenes`); PDF del inventario agrupado por categoría; encabezados del PDF del inventario y del reporte con fecha `DD-mmm-AA`.

## Impact

- **Frontend**: `static/ordenes.html` (contenedor de la hoja, scripts), `static/js/ordenes.js` ("Exportar PDF" de la orden pinta la hoja nueva; retiro de la hoja anterior), nuevos módulos puros `static/js/formato.js` (fecha e importe impresos) y `static/js/hoja-orden.js` (arma y pinta la hoja), `static/js/exportar.js` (encabezado común), `static/js/busqueda.js` (agrupado por categoría para papel, función pura), `static/js/inventario.js` (tabla de papel agrupada, fecha) y `static/js/reportes.js` (fecha del encabezado), `static/index.html` y `static/reportes.html` (hoja de estilo), nueva `static/css/print.css` (estilo de impresión común) y limpieza de `static/css/app.css`.
- **Tests**: nuevos `tests/test_formato_js.py`, `tests/test_hoja_orden_js.py` (Node) y guardas estáticas; se ajustan `tests/test_busqueda_js.py`, `tests/test_reportes_js.py`, `tests/test_frontend_ordenes_precios.py` y las guardas del PDF de una orden de C-06f..C-06i.
- **Backend / API / datos**: sin cambios. Sin dependencias nuevas.
- **Docs al archivar**: KB `06_funcionalidades.md` (US-013 y nueva US de impresión) y `07_flujos_principales.md` (Flujo 5c), `CHANGES.md` (C-06j `[x]`).
