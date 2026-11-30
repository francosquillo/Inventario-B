# Mockups — paso-5j-impresion-ordenes (C-06j)

- Design system revision: 2 (`design-system/README.md`, aprobado 2026-11-20)
- Decision: provided (2026-11-30) — referencia del usuario "OS 257-26 UBEIRA (SAFARI).pdf" (orden de servicio de un taller náutico); se replica su estructura sin marca ni logo de terceros. Cabecera de texto "Inventario".
- Approval: approved (2026-11-30, by user)
- Preview: rendered (2026-11-30, re-renderizado tras la revisión: columna SI/NO, recorte derecho corregido con `max-width: 186mm` y `table-layout: fixed`, inventario agrupado; Playwright, 390x844 y 1440x900 + emulación `print` a 794 px; capturas en `previews/`)

Solo las pantallas/estados que cambian (datos ficticios). La pantalla sigue en tema oscuro; el papel es blanco y negro, A4.

| Archivo | ID | Qué muestra |
|---|---|---|
| `hoja-orden.html` | H1 | Hoja de una orden completa ("Exportar PDF" de la orden): cabecera, datos del cliente y la embarcación, tabla N° · Descripción / tareas · Servicio (SI/NO, precio) · Insumos (cant., precio) · Código con secciones grises SERVICIO (precio único combinado), INSUMOS, SUBTOTAL SERVICIO BÁSICO, SERVICIOS ADICIONALES, CHEQUEO FINAL (seis ítems con SI / NO en la columna SI/NO, antes del precio, donde la referencia tiene HORAS), SUBTOTAL y TOTAL; leyendas de IVA y notas `****` al pie |
| `hoja-orden.html` | H2 | Orden mínima: datos vacíos con su etiqueta (para completar a mano), sin servicio ni adicionales, importes "—" / "$ 0,0", chequeo con seis "NO" |
| `ordenes-boton.html` | L1 | `/ordenes` en pantalla: el botón "Exportar PDF" de cada orden se conserva (mismo texto y lugar; borde punteado solo de maqueta). Sin otros cambios de pantalla |
| `otras-impresiones.html` | I1 | PDF del inventario completo con el estilo común, **agrupado por categoría** (fila gris por categoría, orden alfabético, "Sin categoría" al final, columnas Código · Nombre · Stock; fecha `24-nov-26`). Sin leyendas |
| `otras-impresiones.html` | I2 | PDF del inventario con filtro de categoría "Aceite": un solo grupo |
| `otras-impresiones.html` | R1 | PDF del reporte de productos en órdenes con el mismo estilo (rango `01-nov-26 a 24-nov-26`) |

Estilo de impresión propuesto: `assets/print-mockup.css` (base de `static/css/print.css`).

## Capturas (`previews/`)

- `hoja-orden-desktop.png`, `hoja-orden-mobile.png`, `hoja-orden-print.png`
- `ordenes-boton-desktop.png`, `ordenes-boton-mobile.png`
- `otras-impresiones-desktop.png`, `otras-impresiones-mobile.png`, `otras-impresiones-print.png`

En móvil la hoja A4 se desplaza dentro de su marco (la página no tiene scroll horizontal: medido 375 = 375 px); el papel siempre sale en A4. Consola: solo el 404 de `favicon.ico` del servidor de prueba (y el aviso de Tailwind CDN en `ordenes-boton.html`).

## Cómo verlas

Desde la raíz del repo: `python -m http.server 8765 --bind 127.0.0.1` y abrir `http://127.0.0.1:8765/openspec/changes/paso-5j-impresion-ordenes/mockups/hoja-orden.html` (ídem `otras-impresiones.html`, `ordenes-boton.html`). Para ver el papel: Ctrl+P (vista previa) o DevTools → Rendering → Emulate CSS media type: print.

## Notas

- El proyecto no tiene `design-system/brand.js` ni logo (decisión del usuario: sin marca, cabecera de texto "Inventario"); las maquetas importan `design-system/tokens.css` (hojas) y los CSS reales de `static/` (pantalla L1).
- Formatos impresos decididos por el usuario (Q2/Q3, 2026-11-30): importes `$ 73.800,0` (sin perder centavos) y fechas `20-nov-26`.
- Decisiones del usuario incorporadas (2026-11-30): botones "Exportar PDF" sin renombrar; leyendas de IVA y notas `****` al pie de la orden; chequeo final impreso con SI / NO en una columna SI/NO antes del precio de servicio; Q2–Q5 y Q7 (inventario agrupado por categoría) decididas.
