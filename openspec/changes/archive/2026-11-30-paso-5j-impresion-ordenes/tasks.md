# Tasks — paso-5j-impresion-ordenes (C-06j)

Strict TDD: en cada tarea con lógica, primero el test que falla (RED, ejecutado), después el mínimo código (GREEN, ejecutado), triangulación y refactor con la suite en verde. Tests con `unittest` (`python -m unittest`), los de JS puro con el puente de Node (patrón `tests/test_chequeo_final_js.py`, `skipUnless(NODE)`), las guardas de estructura sobre el texto de `static/` (patrón `tests/test_frontend_*.py`). Sin pytest, sin mocks de base. Sin cambios de backend ni dependencias.

## 0. Mockup gate (antes de apply)

- [x] 0.1 Mockups mínimos en `openspec/changes/paso-5j-impresion-ordenes/mockups/` (hoja de la orden H1/H2, botón "Exportar PDF" en el detalle de la orden L1, inventario agrupado I1/I2 y reporte R1 con el estilo común) con `README.md`, importando `design-system/tokens.css` y `design-system/brand.js`; verificar que existen y abren en el navegador
- [x] 0.2 Renderizar a 390x844 y 1440x900 (más emulación `print`) en `mockups/previews/`, inspeccionar y registrar `Preview:` en `design.md` → `## UI Mockups`; verificar que las capturas existen
- [x] 0.3 Resolver con el usuario las preguntas de `proposal.md` (Q1–Q7 decididas el 2026-11-30) y ajustar specs/design/tasks/mockups si cambia algo; verificar con `openspec validate paso-5j-impresion-ordenes --strict`
- [x] 0.4 Aprobación explícita del usuario de los mockups → `Approval: approved (<fecha>, by user)` en `design.md` y `mockups/README.md`; verificar que ambos lo dicen antes de empezar el grupo 1

## 1. Formatos impresos (`static/js/formato.js`, puro)

- [x] 1.1 Safety net: correr `python -m unittest` completo y anotar el baseline (N tests en verde); verificar que no hay fallas previas (si las hay, reportarlas sin arreglarlas)
- [x] 1.2 RED → GREEN `Formato.importe`: `tests/test_formato_js.py` con 7380000 → "$ 73.800,0", 1250050 → "$ 12.500,5", 1250055 → "$ 12.500,55", 5 → "$ 0,05", 0 → "$ 0,0", 99999999999 → "$ 999.999.999,99", `null` → "—" (spec "Formato de importes impresos"); verificar con `python -m unittest tests.test_formato_js`
- [x] 1.3 RED → GREEN `Formato.fecha`: "2026-11-20" → "20-nov-26", "2026-01-05" → "05-ene-26", "2027-09-30" → "30-sep-27", los doce meses, `null`/"" → "" (spec "Formato de fechas impresas"); verificar con el mismo test
- [x] 1.4 Refactor (constantes de meses, aritmética entera, comentario de cabecera como los demás módulos); suite completa en verde

## 2. Hoja de la orden (`static/js/hoja-orden.js`, `armar` puro)

- [x] 2.1 RED → GREEN cabecera y datos: `tests/test_hoja_orden_js.py` (carga `precios.js`, `chequeo-final.js`, `formato.js`, `hoja-orden.js`) — `armar(orden)` devuelve `numero` y los ocho datos con etiqueta (Cliente, Celular, Casco, Motor, Tráiler | Fecha, Ingreso, Egreso), fechas `DD-mmm-AA`, vacíos como "" y sin usuario (escenarios "Orden con todos los datos" y "Orden sin datos del cliente"); verificar con `python -m unittest tests.test_hoja_orden_js`
- [x] 2.2 RED → GREEN servicio general e insumos: sección "SERVICIO: <nombre>" con chequeos 1..n y precio único (`span` = cantidad de chequeos), sección "INSUMOS" con nombre/cantidad/importe/código, fila "SUBTOTAL SERVICIO BÁSICO" (servicio · `subtotal_items`); triangular con orden sin servicio ("—" en servicio, sin fila "SERVICIO:") y con componente dado de baja; verificar con el mismo test
- [x] 2.3 RED → GREEN servicios adicionales: sección "SERVICIOS ADICIONALES" en el orden de la API con precio o "—"; ausente sin procesos; verificar con el mismo test
- [x] 2.4 RED → GREEN chequeo final: siempre seis filas 1..6 en el orden de `ChequeoFinal.ITEMS`; hecho → "SI" en la columna "SI/NO" (antes del precio de Servicio) y precio o "—" en Servicio · Precio; no hecho → "NO", sin precio; la columna "Código" queda vacía y la "SI/NO" está vacía en las otras secciones; ningún texto "[✓]", "Hecho" ni "No se hizo" en el modelo (decisión del usuario 2026-11-30; escenarios "Chequeo parcial" y "Orden sin chequeo"); verificar con el mismo test
- [x] 2.5 RED → GREEN totales y leyendas: filas "SUBTOTAL" (`subtotal_servicios` · `subtotal_items`) y "TOTAL" (`total`) tomadas de la orden sin recalcular (test con totales que no coinciden con la suma para probarlo), "$ 0,0" en orden sin precios; `HojaOrden.LEYENDAS` igual, carácter por carácter, a los dos textos de IVA y las tres notas "****" de la spec "Leyendas al pie de la hoja"; verificar con el mismo test
- [x] 2.6 Refactor de `armar` (helpers por sección); suite completa en verde

## 3. Estilo de impresión común (inventario y reporte)

- [x] 3.1 RED → GREEN guardas en `tests/test_frontend_impresion.py`: `static/css/print.css` existe y lo cargan `index.html`, `ordenes.html` y `reportes.html` después de `app.css`; contiene `@page` A4, `print-color-adjust: exact`, encabezado de columnas en mayúsculas/negrita con fondo gris, `thead { display: table-header-group }` y `break-inside: avoid`; las reglas C-06c de `#print-head` y tablas ya no están en `app.css`; verificar con `python -m unittest tests.test_frontend_impresion`
- [x] 3.2 RED → GREEN encabezado común: guarda que `Exportar.llenarEncabezado` agrega la línea "Inventario" antes del título usando solo `textContent`/`createElement` (sin `innerHTML`); implementar en `static/js/exportar.js`; verificar con `tests.test_frontend_impresion` y `tests.test_exportar_js`
- [x] 3.3a RED → GREEN `Busqueda.agruparPorCategoria(productos, mapa)` en `tests/test_busqueda_js.py`: grupos en orden alfabético sin distinguir mayúsculas/acentos ("aceite", "Filtros", "Repuestos"), "Sin categoría" al final, clave desconocida agrupada por su clave cruda, productos en el orden de entrada, grupos vacíos ausentes, lista vacía → `[]`, un solo grupo cuando todas las filas son de una categoría (escenarios de "Exportar el inventario a PDF"); verificar con `python -m unittest tests.test_busqueda_js`
- [x] 3.3b RED → GREEN tabla de papel del inventario: guardas de que `index.html` tiene `#inv-papel` (`print-only`) y de que `inventario.js` la arma al exportar con `Busqueda.agruparPorCategoria(Busqueda.filtrar(...), mapa)` (lo visible), columnas Código · Nombre · Stock, filas-sección con `colspan`, solo `textContent`/`createElement`, y la vacía en `alRestaurar`; `print.css` oculta la tabla de pantalla en modo `inventario`; verificar con `python -m unittest tests.test_frontend_impresion`
- [x] 3.3 RED → GREEN fechas `DD-mmm-AA` en los encabezados: guardas de que `inventario.js` arma la línea con `Formato.fecha(Exportar.fecha(...))` y `reportes.js` pasa `desde`/`hasta` por `Formato.fecha` (y que `formato.js` se carga antes en `index.html` y `reportes.html`); actualizar en `tests/test_busqueda_js.py`/`tests/test_reportes_js.py` los ejemplos de línea si cambian; el nombre de archivo sigue con `AAAA-MM-DD` (test existente en verde); verificar con `python -m unittest tests.test_frontend_impresion tests.test_busqueda_js tests.test_reportes_js tests.test_exportar_js`
- [x] 3.4 Verificar en el navegador (uvicorn local) que "Exportar PDF" del inventario (agrupado por categoría, también con búsqueda y con filtro de categoría) y del reporte abre la vista previa con el estilo del mockup aprobado y sin leyendas de IVA; suite completa en verde

## 4. Exportar PDF de una orden con la hoja nueva

- [x] 4.1 RED → GREEN `HojaOrden.pintar` y contenedor: guardas de que `ordenes.html` tiene `#hoja-orden` (`print-only`, `aria-hidden`) y carga `formato.js` y `hoja-orden.js` antes de `ordenes.js`, y de que `hoja-orden.js` pinta solo con `textContent`/`createElement` (sin `innerHTML`), una tabla de siete columnas (N° · Descripción · SI/NO · Precio servicio · Cant. · Precio insumo · Código) con `thead` y `rowspan` para el precio del servicio, `max-width: 186mm` en papel (sin recorte a la derecha); verificar con `python -m unittest tests.test_frontend_impresion`
- [x] 4.2 RED → GREEN cableado: guarda de que el botón conserva el texto "Exportar PDF", `data-exportar-orden` y el nombre accesible "Exportar PDF de la orden " + número, y de que `exportarOrden` usa `HojaOrden.armar`/`pintar` sobre `#hoja-orden`, `modo: "hoja-orden"`, `base: "orden-" + o.numero` y vacía la hoja en `alRestaurar`; CSS de `print.css`: con `body[data-exportando="hoja-orden"]` solo se ve `#hoja-orden`; verificar con `tests.test_frontend_impresion`
- [x] 4.3 Retiro de la hoja anterior (D2): primero actualizar/retirar las guardas de C-06c/C-06f..C-06i que fijan el PDF anterior (`tests/test_frontend_ordenes_precios.py`, `tests/test_frontend_ordenes_edicion.py`, `tests/test_frontend_procesos.py`, `tests/test_frontend_servicios.py` u otras que fallen), dejando constancia en cada una del requisito de `impresion-ordenes` que la reemplaza; luego borrar `chequeoParaPapel`, spans `lbl-print` y las reglas `@media print` de `.chips`, `.ord-datos`, `.ord-foot`, `.chk-print` y del modo `orden`; la pantalla de `/ordenes` no cambia; verificar con `python -m unittest` completo en verde
- [x] 4.4 Verificar en el navegador (uvicorn local sobre una base descartable con una orden completa y otra vacía) que "Exportar PDF" de una orden muestra la hoja del mockup aprobado, en A4 y blanco y negro, sin pedidos a la API (pestaña Red), y que al cerrar el diálogo la lista y el título quedan iguales

## 5. Verificación integral

- [x] 5.1 `python -m unittest` completo en verde (baseline del 1.1 + tests nuevos) y `openspec validate paso-5j-impresion-ordenes --strict` válido
- [x] 5.2 Verify visual contra los mockups aprobados (inventario, reporte, orden completa y orden vacía) a 390x844 y 1440x900 y emulación `print`, capturas en `mockups/verify/`, consola sin errores; registrar `Visual verify:` en `design.md`
- [x] 5.3 Reglas duras: sin `innerHTML` con datos, sin dependencias nuevas, sin cambios en `inventario/` ni en la base; verificar con `git diff --stat` (solo `static/`, `tests/` y el change)

## Workflow follow-up

- [x] Al archivar (`/opsx:archive paso-5j-impresion-ordenes`): sincronizar los deltas a `openspec/specs/` (`impresion-ordenes` nueva; `exportacion-pdf` e `interfaz-web` modificadas).
- Al archivar: actualizar `knowledge-base/06_funcionalidades.md` (US-013: estilo común, fechas `DD-mmm-AA` e inventario agrupado por categoría; nueva US de la hoja de orden de servicio con su mapeo y leyendas) y `knowledge-base/07_flujos_principales.md` (Flujo 5c: la orden se exporta con la hoja nueva; quitar las notas del PDF anterior en Flujos 5f/5g/5h).
- Al archivar: marcar C-06j `[x]` en `CHANGES.md` y corregir el texto de su entrada: el chequeo final impreso se marca "SI" / "NO" (decisión del usuario 2026-11-30), no "[✓] … Hecho" / "[ ] … No se hizo"; lo mismo en KB 06 (historias de C-06i/C-06j que citen el formato impreso) y KB 07 (flujos de edición/chequeo y Flujo 5c) donde se cite el formato [✓]/[ ] para el papel.
- Esperar "Continuar" del usuario antes de C-07.
