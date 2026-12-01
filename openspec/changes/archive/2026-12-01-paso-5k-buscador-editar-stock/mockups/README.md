# Mockups — paso-5k-buscador-editar-stock (C-06k)

Solo lo que cambia (pedido del usuario: mockups mínimos): la **fila del inventario** (lápiz) y el modal **"Modificar stock"** (buscador por línea y apertura desde el lápiz). Usan los estilos reales — `design-system/tokens.css` + `ui.css` (Revision 2, tema oscuro único) y `static/css/app.css` — y solo lo nuevo en `assets/mockup-5k.css`; `assets/mockup.js` es el selector de estados de C-06h2 (`?captura` oculta la barra, `?largo` muestra el modal entero). Sin `brand.js`: el proyecto no tiene marca (cabecera de texto "Inventario").

Datos de ejemplo: categorías Aceite, Filtro, Hélices y Motor; activos `A-01`, `ACE-01`, `ACE-02`, `FIL-01`, `FIL-02`, `MOT-01` (stock 0), `MOT-02`; dados de baja `C-99` "Junta tórica" y `D-05`.

| ID | Archivo | Estado |
|----|---------|--------|
| T1 | `inventario-fila.html#T1` | Cada fila con el **lápiz** (SVG inline, cuadrado del alto de "Eliminar", `aria-label` "Modificar stock de <nombre>", tooltip "Modificar stock") a la izquierda de "Eliminar". El lápiz de `FIL-01` muestra el foco visible (congelado para la captura) |
| S1 | `modificar-stock.html#S1` | Cada línea con **"Buscar"** (placeholder "Código o nombre") entre "Filtrar por categoría" y "Producto"; el producto baja a su propia fila, más ancho. Línea 1: `FIL-01` elegido. Línea 2: "fil" → el producto (desplegado como ilustración) ofrece solo `FIL-01` (deshabilitado, ya está en la línea 1) y `FIL-02`, sin "Dados de baja" |
| S2 | `modificar-stock.html#S2` | Línea 2 con "xyz": el producto ofrece solo "Elegí un producto…" y la ayuda **"Ningún producto coincide con «xyz»"** |
| S3 | `modificar-stock.html#S3` | Abierto desde el lápiz de `FIL-01`: **una línea** con `FIL-01`, "Fijar en" 9 (stock actual) con el foco y el número seleccionado, Categoría "Filtro"; "Quitar" deshabilitado (única línea) y "Agregar producto" disponible |

**Omitidos a propósito** (no agregan un estado visual nuevo):
- Producto elegido conservado al escribir un texto que no coincide (D3): el selector cerrado se ve igual que la línea 1 de S1, con texto en "Buscar".
- Buscador combinado con categoría y su ayuda "… en la categoría «Motor»": mismos controles que S1/S2 con otro texto.
- Escape que limpia el buscador: comportamiento, sin estado visual propio.
- Errores de línea, resumen tras guardar, "Nuevo ingreso", "Nueva orden": sin cambios.

Notas de la captura: en 390 px el desplegable ilustrado de S1 recorta "— ya está en otra línea" (el `<select>` nativo muestra la lista completa del sistema al abrirse). En la tabla a 390 px los nombres se parten en más líneas por el botón extra; sin scroll horizontal.

## Cómo verlos

Desde la raíz del repo: `python -m http.server 8771 --bind 127.0.0.1` y abrir `http://127.0.0.1:8771/openspec/changes/paso-5k-buscador-editar-stock/mockups/modificar-stock.html#S1` o `.../inventario-fila.html`. Detener el servidor al terminar.

Capturas en `previews/` (390x844 y 1440x900, página completa con `?captura&largo`): `inventario-fila-T1-{mobile,desktop}.png`, `modificar-stock-S1-{mobile,desktop}.png`, `modificar-stock-S2-{mobile,desktop}.png`, `modificar-stock-S3-{mobile,desktop}.png`.

Approval: approved (2026-12-01, by user)
