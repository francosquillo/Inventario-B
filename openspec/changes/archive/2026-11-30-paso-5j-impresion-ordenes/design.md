# Design — paso-5j-impresion-ordenes (C-06j)

## Context

Ver `proposal.md` (Why). Estado actual observado en el código:

- **Tres salidas imprimibles**, todas por el diálogo del navegador (`window.print`) vía `static/js/exportar.js` (`Exportar.imprimir({titulo, linea, base|archivo, modo, alRestaurar})`), que llena `#print-head`, pone `body[data-exportando=<modo>]`, cambia `document.title` (nombre de archivo) y restaura al cerrar:
  - Inventario (`static/js/inventario.js`, modo `inventario`), línea `Busqueda.lineaInventario(n, categoría, AAAA-MM-DD)`.
  - Reporte por fechas (`static/js/reportes.js`, modo `reporte`), línea `lineaEncabezado(filas, desde, hasta, etiqueta)`.
  - Una orden (`static/js/ordenes.js` `exportarOrden`, modo `orden`): imprime el `<article class="ord">` de pantalla reordenado por CSS (`static/css/app.css` secciones C, E: `.chips`, `.ord-datos`, `.ord-foot`, `.chk-print` con los seis ítems de C-06i).
- **No hay endpoints de PDF/impresión** en el backend (verificado en `inventario/api/`). `GET /api/ordenes` (`OrdenOut`) ya trae todo lo que la hoja necesita: `numero`, `fecha`, `cliente`, `celular`, `casco`, `motor`, `trailer`, `fecha_ingreso`, `fecha_egreso`, `componentes[{codigo, nombre, cantidad, precio}]`, `servicio{nombre, chequeos[], precio}|null`, `procesos[{nombre, personalizado, precio}]`, `chequeo_final[{clave, nombre, precio}]` (solo los hechos), `subtotal_servicios`, `subtotal_items`, `total` (centavos).
- Módulos puros ya existentes y testeados con Node desde `unittest`: `precios.js` (`Precios.formatear` → `$ 12.500,50`), `chequeo-final.js` (`ChequeoFinal.ITEMS`, igual a `CHEQUEO_FINAL` del backend). Patrón de test: `tests/test_chequeo_final_js.py` (puente `node -e`, `skipUnless(NODE)`), más guardas estáticas sobre el texto de los `.js`/`.html` (`tests/test_frontend_*.py`).
- Pantalla: tema oscuro único (design system Revision 2). Papel: claro, `@media print` en `app.css` sobrescribe tokens a blanco/negro.

## Goals / Non-Goals

**Goals:**
- Hoja de una orden que replica la estructura de la referencia con los campos que existen, generada en el navegador y testeable como función pura.
- Un único estilo de impresión compartido (CSS + encabezado) para inventario, reporte y orden.
- Cero cambios de backend, esquema y dependencias.

**Non-Goals:**
- PDF generado en el servidor, plantillas, numeración "Original/Duplicado", impresión masiva de órdenes.
- Campos nuevos (horas, N° casco/tráiler, modelo/serie/año del motor, recepción, trámites).
- Cambiar el formato de importes o fechas en pantalla.

## Decisions

### D1 — Vista imprimible en el navegador (`@media print`), no PDF por orden en el servidor
Se mantiene el mecanismo de C-06c: el diálogo del navegador imprime o guarda como PDF.
- *Alternativa*: PDF en el servidor (reportlab/weasyprint): dependencia nueva (regla dura 1), peso en Vercel serverless, endpoint y tests nuevos. Descartada.
- *Alternativa*: página aparte `/ordenes/{numero}/imprimir`: ruta nueva, otro pedido a la API y otra página a mantener. Descartada (más superficie, mismo resultado).

### D2 — El botón "Exportar PDF" de cada orden se conserva y produce la hoja nueva (decisión del usuario, 2026-11-30)
Los textos de los botones no cambian ("Exportar PDF" en inventario, reporte y cada orden; `data-exportar-orden` y nombre accesible "Exportar PDF de la orden OT-XXXX" se mantienen). No hay conflicto: el botón de la orden ya existe con ese texto; solo cambia lo que imprime. Un solo formato de orden: se retira el código de la hoja anterior (`exportarOrden` sobre el `<article>`, `chequeoParaPapel`, spans `lbl-print`, reglas `@media print` de `.chips`/`.ord-datos`/`.ord-foot`/`.chk-print` y del modo `orden`). El diálogo sigue ofreciendo "Guardar como PDF" y el nombre `orden-<número>-AAAA-MM-DD` no cambia (`Exportar.nombreArchivo`).
- *Alternativa*: botón "Imprimir" nuevo (o en reemplazo): descartada por el usuario.

### D3 — Hoja armada por un módulo puro `static/js/hoja-orden.js`
`HojaOrden.armar(orden)` (sin DOM ni red) devuelve un modelo plano:
`{numero, datos: {izq: [[etiqueta, valor]], der: [[etiqueta, valor]]}, filas: [{tipo: "seccion"|"item"|"subtotal"|"total", n, descripcion, sino, servicio, cantidad, insumo, codigo, span}]}` (solo en las filas del chequeo final, el campo `sino` lleva "SI"/"NO" y `codigo` queda vacío; ver D10) con los textos **ya formateados**. `HojaOrden.pintar(contenedor, modelo)` crea los nodos solo con `textContent`/`createElement` (regla de la spec "Datos mostrados como texto"; nunca `innerHTML`). `ordenes.js` (al pulsar "Exportar PDF" de la orden) llama `pintar` sobre `#hoja-orden` y luego `Exportar.imprimir({... modo: "hoja-orden"})`; al restaurar vacía el contenedor.
- *Por qué*: el mapeo referencia → datos es la lógica con más casos (servicio sí/no, precios vacíos, chequeo parcial, adicionales sí/no); como función pura se cubre con tests de Node en `unittest` (Strict TDD) sin navegador.
- *Alternativa*: reestilar el `<article>` de pantalla con más CSS: el orden y la forma de la tabla de la referencia (secciones como filas dentro de una única tabla, celda combinada de precio) no se logran con el DOM de la tarjeta. Descartada.

### D4 — Formatos impresos en `static/js/formato.js` (puro) (Q2 y Q3 decididas por el usuario, 2026-11-30)
- `Formato.importe(centavos)`: `null` → `—`; si no, `$ ` + pesos con punto de miles + `,` + decimales: un dígito si los centavos terminan en 0 (`7380000` → `$ 73.800,0`, `1250050` → `$ 12.500,5`), dos si no (`1250055` → `$ 12.500,55`). Exacto (aritmética entera) y fiel a la referencia. La pantalla sigue con `Precios.formatear`.
- `Formato.fecha(AAAA-MM-DD)`: `DD-mmm-AA` con meses `ene feb mar abr may jun jul ago sep oct nov dic` (`2026-11-20` → `20-nov-26`); vacío/`null` → `""`. Solo para papel; nombres de archivo siguen con `Exportar.fecha` (`AAAA-MM-DD`).
- Inventario y reporte pasan su fecha por `Formato.fecha` antes de armar la línea (`Busqueda.lineaInventario` y `lineaEncabezado` reciben ya la fecha formateada; sus firmas no cambian).

### D5 — Estilo de impresión común en `static/css/print.css`
Hoja nueva cargada por `index.html`, `ordenes.html` y `reportes.html` después de `app.css`. Contiene: `@page { size: A4; margin: 12mm }`, tokens de papel (blanco/negro), cabecera común `#print-head` (fila "Inventario" pequeña en mayúsculas; título a la izquierda; línea/meta a la derecha; regla inferior de 2 px), tabla común (`.tbl` en papel y `.hoja-tabla`): bordes de 0.75 pt negros, encabezado de columnas y filas-sección con fondo `#e6e6e6` + **mayúsculas y negrita** (se distinguen aunque el navegador no imprima fondos), `print-color-adjust: exact`, `thead { display: table-header-group }`, `tr { break-inside: avoid }`, cifras alineadas a la derecha con `tabular-nums`. Las reglas de impresión C-06c que hoy están en `app.css` (sección C) se mudan a `print.css`; las de la tarjeta de orden (secciones E y C-06h/C-06i) se borran (D2).
`Exportar.llenarEncabezado` suma la línea "Inventario" antes del título (mismo encabezado para los tres documentos). En la orden, el título es "ORDEN DE SERVICIO" y la línea "Orden N°: <número>".

### D6 — Mapeo referencia → modelo

| Referencia (OS 257-26) | Hoja C-06j | Campo |
|---|---|---|
| Marca/logo del taller | "Inventario" (sin logo, decisión del proyecto) | — |
| "PRESUPUESTO / OS SERVICIO" | "ORDEN DE SERVICIO" | fijo |
| "Orden N°: 257-26" | "Orden N°: OT-0043" | `numero` |
| "Original" | omitido | sin campo (Q5) |
| Cliente | Cliente | `cliente` |
| Celular | Celular | `celular` |
| Casco + N° | Casco (el N° se escribe dentro del texto) | `casco` |
| Motor + Mod / Serie / Año | Motor (ídem) | `motor` |
| Tráiler + N° | Tráiler | `trailer` |
| Fecha | Fecha | `fecha` |
| Ingreso | Ingreso | `fecha_ingreso` |
| EGRESO | Egreso | `fecha_egreso` |
| Columna N° | N° (numeración por sección) | calculado |
| SITUACIÓN / OBSERVACIONES / TAREAS | Descripción | nombre del chequeo / componente / proceso / ítem |
| SERVICIOS / MO: HORAS | columna "SI/NO" (vacía salvo en el chequeo final) | sin campo de horas (Q5); SI/NO del chequeo (D10) |
| SERVICIOS / MO: PRECIO | Servicio | `servicio.precio`, `procesos[].precio`, `chequeo_final[].precio` |
| INSUMOS: CANTIDAD · PRECIO | Cant. · Insumo | `componentes[].cantidad`, `componentes[].precio` (importe de la línea) |
| OK (código, p. ej. 9013) | "Código" | `componentes[].codigo` |
| RECEPCIÓN (1 Embarcación) | omitida | sin campo (Q5) |
| SERVICIO 20 hs + tareas 1–8, precio único combinado | "SERVICIO: <nombre>" + chequeos 1..n, precio en celda combinada (`rowspan`) | `servicio.nombre`, `servicio.chequeos`, `servicio.precio` |
| Filas de insumos (incl. cantidad 0 "N/A") | "INSUMOS" + componentes (cantidad siempre > 0 en nuestro modelo) | `componentes` |
| SUB TOTAL SERVICIO BÁSICO | ídem: servicio · subtotal ítems | `servicio.precio`, `subtotal_items` |
| SERVICIOS ADICIONALES / OPCIONALES | "SERVICIOS ADICIONALES" (solo si hay) | `procesos` |
| CHEQUEO FINAL 1–6 SI/NO (Lavado con precio) | "CHEQUEO FINAL" 1–6, "SI"/"NO" en la columna "SI/NO" del grupo Servicio, precio del hecho en Servicio · Precio (D10) | `ChequeoFinal.ITEMS` + `chequeo_final` |
| TRÁMITES ADMINISTRATIVOS | omitida | sin campo (Q5) |
| SUBTOTAL servicios · insumos; SUB TOTAL; TOTAL | "SUBTOTAL" (servicios · ítems) y "TOTAL" | `subtotal_servicios`, `subtotal_items`, `total` |
| "PRECIOS … IVA INCLUIDO", notas (****) | iguales, al pie, solo en la orden | constante `HojaOrden.LEYENDAS` (D9) |
| `$ 73.800,0` | `$ 73.800,0` | D4 |
| `20-nov-26` | `20-nov-26` | D4 |

Nota: la referencia suma el lavado del chequeo final a "SUBTOTAL servicios"; nuestro `subtotal_servicios` ya lo hace (C-06i), así que los totales de la API coinciden con la lógica de la referencia.

### D7 — Datos siempre con etiqueta (Q4 decidida por el usuario, 2026-11-30)
Como formulario de taller, la hoja imprime las ocho etiquetas aunque el valor esté vacío (se completa a mano). La pantalla no cambia (sigue omitiendo los vacíos).

### D8 — Sin cambios de backend
Todo sale de la orden ya cargada en `ordenes` (`exportacion-pdf`: "sin pedidos a la API"). No se tocan `inventario/`, `requirements*.txt` ni la base.

### D9 — Leyendas al pie como constante del frontend (decisión del usuario, 2026-11-30)
`HojaOrden.LEYENDAS` (array de textos fijos, tal cual los dictó el usuario) se pinta después de "TOTAL", en cuerpo 8.5 pt. Sin esquema ni configuración: si el texto cambia, se edita la constante (un test fija el texto exacto). No aparece en inventario ni reporte.
- *Alternativa*: guardarlas en la base o en `.env`: superficie innecesaria para un texto que cambia rara vez.

### D10 — Chequeo final impreso con "SI" / "NO" (decisión del usuario, 2026-11-30)
En la hoja, cada uno de los seis ítems fijos lleva "SI" (hecho) o "NO" (no hecho) en la columna "SI/NO", ubicada después de "Descripción / tareas" y antes de "Precio" dentro del grupo SERVICIO (el lugar donde la referencia tiene HORAS; revisión del usuario, 2026-11-30), y el precio del ítem hecho en Servicio · Precio. En las demás secciones esa columna queda vacía (no hay campo de horas) y la columna "Código" lleva solo códigos de producto. Columnas: N° · Descripción / tareas · SI/NO · Precio (servicio) · Cant. · Precio (insumo) · Código. **Reemplaza en papel** la regla "[✓] … Hecho" / "[ ] … No se hizo" que venía de C-06i (y que figura en la entrada C-06j de `CHANGES.md` y en KB 06/07): el usuario la anuló explícitamente para el formato impreso. Se mantiene que los seis ítems se listan siempre y que la marca es texto (legible en blanco y negro). La pantalla de `/ordenes` no cambia.
- *Alternativa*: "[✓] … Hecho" / "[ ] … No se hizo" (regla anterior): descartada por el usuario.

### D11 — PDF del inventario agrupado por categoría (Q7, decisión del usuario, 2026-11-30)
- **Función pura** `Busqueda.agruparPorCategoria(productos, mapa)` en `static/js/busqueda.js` (junto a `porCategoria`/`nombreCategoria`, ya testeadas con Node): recibe las filas **ya filtradas** (`Busqueda.filtrar(productos, texto, categoria)`: lo visible por el buscador de C-06c y el filtro de categoría de C-06e/C-06h2) y devuelve `[{titulo, productos}]`.
- **Orden de grupos**: alfabético por nombre visible de la categoría (`nombreCategoria`), con `localeCompare(…, "es", {sensitivity: "base"})` (sin distinguir mayúsculas ni acentos); el código no tiene otro criterio de orden de categorías. "Sin categoría" (categoría `null`) va **al final**; una clave que el catálogo no conoce se agrupa por su clave cruda, como ya se muestra en pantalla. Grupos vacíos no salen.
- **Dentro de cada grupo**: el orden de la tabla (el de la API), sin reordenar.
- **Con filtro de categoría**: sale un solo grupo (la línea del encabezado ya nombra la categoría). **Con búsqueda**: solo los grupos con coincidencias. La cantidad del encabezado sigue siendo el total de filas exportadas.
- **Papel**: al pulsar "Exportar PDF", `inventario.js` arma una tabla solo de papel (`#inv-papel`, `print-only`, columnas Código · Nombre · Stock, una fila-sección gris por grupo con `colspan`, "0 (sin stock)" como hoy) solo con `textContent`, y la vacía al restaurar; en modo `inventario` la tabla de pantalla no se imprime. La pantalla no cambia.
- *Alternativa*: reordenar la tabla de pantalla con CSS: no permite insertar filas de grupo. Descartada.

## Risks / Trade-offs

- [El navegador no imprime fondos por defecto → las filas grises salen blancas] → `print-color-adjust: exact` y, además, las secciones se distinguen por mayúsculas, negrita y bordes (spec "Hoja legible en blanco y negro").
- [Celdas combinadas (`rowspan`) partidas entre páginas] → `break-inside: avoid` en el `tbody` de la sección de servicio (máx. 30 chequeos); si no entra, el navegador la pasa entera a la página siguiente.
- [Retirar la hoja anterior rompe guardas estáticas de C-06c/C-06f..C-06i] → el grupo de retiro actualiza esas guardas primero (RED) y deja trazado qué requisito las reemplaza.
- [Cambiar la fecha del encabezado rompe tests de `busqueda.js`/`reportes.js`] → las funciones no cambian de firma; los tests nuevos van en `test_formato_js.py` y las guardas verifican que los llamadores pasan la fecha por `Formato.fecha`.
- [Formato `$ 73.800,0` puede leerse raro con centavos (`$ 12.500,5`)] → es exacto; el usuario lo eligió (Q2).
- [Una orden muy larga (100 componentes) ocupa varias páginas] → encabezado de columnas repetido (`thead`), sin filas partidas.

## Migration Plan

Sin migración de datos. Despliegue: archivos estáticos. Rollback: revertir los archivos de `static/` del change.

## Open Questions

Q1–Q7 quedaron decididas por el usuario (2026-11-30); Q7 en D11. No quedan preguntas abiertas. Las ★ son el comportamiento especificado si el usuario las acepta.

## UI Mockups

- Design system revision: 2
- Decision: provided (2026-11-30) — referencia del usuario "OS 257-26 UBEIRA (SAFARI).pdf" (orden de servicio de un taller náutico; se replica la estructura sin su marca ni logo) + mockup HTML local obligatorio
- Mockups: openspec/changes/paso-5j-impresion-ordenes/mockups/ (`hoja-orden.html` H1/H2, `ordenes-boton.html` L1, `otras-impresiones.html` I1/I2/R1, `assets/print-mockup.css`, `README.md`)
- Approval: approved (2026-11-30, by user)
- Preview: rendered (2026-11-30, re-renderizado tras la revisión del usuario: columna SI/NO antes del precio de servicio, recorte del borde derecho corregido (`max-width: 186mm`, `table-layout: fixed`; verificado sin recorte a 794 px), inventario agrupado por categoría; Playwright vía http local; 390x844 y 1440x900 más emulación `print` a 794 px (A4); `mockups/previews/hoja-orden-{desktop,mobile,print}.png`, `ordenes-boton-{desktop,mobile}.png`, `otras-impresiones-{desktop,mobile,print}.png`; sin scroll horizontal de página a 390 px; consola solo con el 404 de favicon del servidor de prueba)
- Visual verify: passed (2026-11-30, re-verificado en /opsx verify) — app real (uvicorn en puerto 8011, base descartable), Playwright con emulación `print` a 794 px: hoja de orden completa (OT-0043) y mínima (OT-0041), inventario agrupado, inventario con filtro "Aceite" y reporte coinciden con los mockups aprobados (incluidos los dos ajustes de CSS posteriores al apply: número de orden en negrita y fechas en sans); 0 pedidos a la API al exportar, título restaurado, consola sin errores ni pedidos fallidos; 390x844 y 1440x900 sin scroll horizontal en /inventario, /ordenes y /reportes. Diferencias minores: en el mockup la etiqueta "Orden N°:" va en peso normal y solo el número en negrita (en la app todo el meta va en negrita); el borde izquierdo de la cabecera aparece sin margen solo en la captura (en papel rige @page 12 mm). Capturas en `mockups/verify/`.

| ID | Pantalla / documento | Estado |
|----|----------------------|--------|
| H1 | Hoja de una orden ("Exportar PDF") | Orden completa: datos, servicio con precio combinado, insumos, subtotal servicio básico, adicionales, chequeo final con SI/NO en su columna (antes del precio), subtotal, total y leyendas |
| H2 | Hoja de una orden | Orden mínima: etiquetas vacías, sin servicio ni adicionales, "$ 0,0", seis "NO" |
| L1 | `/ordenes` (pantalla) | Botón "Exportar PDF" conservado en cada orden (sin otros cambios) |
| I1 | PDF del inventario | Estilo común, agrupado por categoría (D11), fecha `24-nov-26` |
| I2 | PDF del inventario filtrado | Filtro "Aceite": un solo grupo |
| R1 | PDF del reporte | Estilo común, rango `01-nov-26 a 24-nov-26` |
