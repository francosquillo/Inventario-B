# Design — paso-5k-buscador-editar-stock (C-06k)

## Context

Ver `proposal.md` (Why) y `specs/interfaz-web/spec.md`. Estado actual del código:

- `static/index.html` → plantilla `tpl-mline`: `.mline-head` = número · `.mh-fil` ("Filtrar por categoría", `select[data-filtro]`) · `.mh-prod` ("Producto", `select[data-producto]`) · "Quitar". La tabla del inventario tiene una última columna de acciones (`<th>` con "Acciones" solo para lectores) con el botón "Eliminar" (`data-baja`, `aria-label` "Eliminar CÓDIGO").
- `static/js/inventario.js`:
  - `pintarTabla()` arma cada fila con `UI.el` (sin `innerHTML`); los clics de `#inv-cuerpo` se delegan por `[data-baja]`.
  - `llenarSelectMod(select, ocupados, conservar, categoria)` arma "Activos"/"Dados de baja" con `Busqueda.porCategoria`, oculta grupos vacíos, deshabilita lo ocupado y conserva el previo con `Busqueda.productoSigueVisible`.
  - `refrescarSelectsMod(conservar)` calcula los ocupados con los valores **previos** y rellena todas las líneas; luego `actualizarAyudaMod` y `actualizarLineaMod`.
  - `alCambiarLineaMod` (evento `change` delegado en `#mod-lineas`) maneja producto / filtro / categoría / modo.
  - `abrirModificar()` resetea el form, deja una línea vacía, `UI.abrir` (enfoca el primer `input`/`select`: hoy el filtro de la línea 1) y recarga el catálogo (`cargarCatalogo` → `refrescarSelectsMod(false)`). Se registra con `addEventListener("click", abrirModificar)`, o sea que hoy recibe el evento como argumento.
  - `ui.js` cierra el modal abierto con `Escape` desde un `keydown` en `document`.
- `static/js/busqueda.js` ya tiene `normalizar`, `filtrar(productos, texto, categoria)` (subcadena en código o nombre, AND con categoría), `porCategoria`, `productoSigueVisible` y `mensajeSinCoincidencias(texto, nombreCategoria)`.
- Tests: guardas estáticas (`tests/test_frontend_*.py`, p. ej. `test_frontend_filtro_modificar.py`) y lógica pura con Node (`tests/test_busqueda_js.py`, se omite sin Node).

## Goals / Non-Goals

**Goals:** buscador por línea que reutiliza `Busqueda.filtrar` sin duplicar la regla de coincidencia; acceso directo desde la fila; ningún cambio de backend (vale igual para `sqlite` y `supabase`); el cuerpo del POST no cambia.

**Non-Goals:** buscador en "Nuevo ingreso"/"Nueva orden"; combobox propio (se sigue usando el `<select>` nativo); recordar búsqueda o filtro; cambiar el foco inicial del botón general "Modificar stock"; tokens nuevos.

## Decisions

### D1 — Un buscador por línea (no uno para todo el modal) — **recomendado**
Cada línea tiene su buscador, igual que su filtro por categoría.
- *Por qué*: el filtro de C-06h2 ya es por línea y el pedido es que sean combinables; un buscador global mezclado con filtros por línea produce combinaciones difíciles de leer ("¿por qué la línea 3 no me muestra nada?"). Cada línea es "acoto y elijo un producto": el texto que la acota vive al lado del selector que acota. Al buscar el segundo producto no hay que borrar el texto del primero.
- *Alternativa*: un único buscador arriba de la lista → descartada: afectaría a todas las líneas a la vez (incluidas las ya resueltas), y cada producto distinto obliga a reescribirlo; además rompe la simetría con el filtro por línea.
- *Costo*: una fila más en la cabecera de la línea (ver D2).

### D2 — Ubicación y etiquetas (mockups S1–S3)
Orden de lectura y tabulación: **filtro → buscador → producto → Quitar** (acoto, acoto, elijo). Cabecera de la línea:
- ≥ 640 px: fila 1 `n | Filtrar por categoría (12rem) | Buscar (1fr) | Quitar`; fila 2 `· | Producto` ocupando filtro + buscador. El producto queda con todo el ancho útil (≈ 32rem dentro del modal de 44rem), mejor que hoy para nombres largos.
- < 640 px: `n | filtro | Quitar` / `· | buscar` / `· | producto` (390 px sin scroll horizontal).
- Buscador: `<input type="search" class="field" data-buscar>` con etiqueta visible **"Buscar"** (`.mlabel`, `for` por línea), placeholder "Código o nombre", `autocomplete="off"`, `aria-label` "Buscar por código o nombre, línea N" (puesto por `renumerarMod`, `id` `mod-<k>-bus`).
- *Por qué "Buscar" y no "Buscar por código o nombre" como etiqueta*: en la columna de 1fr y en móvil la etiqueta larga compite con la del filtro; el placeholder y el nombre accesible completan el sentido. Mismo patrón que el buscador del inventario (placeholder "Buscar por código o nombre").
- El ancho del modal no cambia (44rem, de C-06h2). Sin tokens nuevos.

### D3 — Producto elegido que deja de coincidir: **se conserva** (diferente del filtro, a propósito)
Si la línea ya tiene un producto y el texto deja de coincidir con él, el producto **sigue elegido** y se sigue ofreciendo en su grupo (en su posición de siempre); el resto de la lista sí se acota.
- *Por qué no seguir el precedente de C-06h2 (resetear)*: el filtro por categoría es un cambio discreto y deliberado (un clic); la búsqueda cambia **en cada tecla**. Con reseteo, una letra de más mientras se busca el próximo producto, o tipear en la línea equivocada, borraría el producto, el valor ya contado en "Fijar en" y la Categoría precargada. Conservar evita perder trabajo y no tiene costo: el producto visible en el selector cerrado es justamente el elegido.
- *El filtro por categoría no cambia*: sigue reseteando según C-06h2 (D4 de ese change), y el producto conservado por la búsqueda debe seguir perteneciendo a la categoría para quedar.
- *Alternativa*: resetear como el filtro → descartada por lo anterior; queda anotada como pregunta al usuario por si prefiere la consistencia estricta.
- Implementación: función pura nueva `Busqueda.filtrarConElegido(productos, texto, categoria, elegido)` = `filtrar(productos, texto, categoria)` más `elegido` si está en `porCategoria(productos, categoria)` y no quedó en el resultado, insertado respetando el orden original. `llenarSelectMod` la usa para cada grupo ("Activos" con `productos`, "Dados de baja" con `inactivos`) pasando el previo; el resto (grupos vacíos ocultos, ocupados deshabilitados, "(ya no existe)" con `conservar`) no cambia.

### D4 — Ayuda de lista vacía
`actualizarAyudaMod(li)` calcula si `filtrar(productos, texto, cat)` y `filtrar(inactivos, texto, cat)` quedan vacíos (sin contar el elegido conservado):
- con texto: `Busqueda.mensajeSinCoincidencias(texto, nombre de la categoría o "")` → "Ningún producto coincide con «xyz»" / "… «aceite» en la categoría «Motor»" (mismo mensaje que el inventario);
- sin texto y con categoría: "No hay productos en esta categoría." (C-06h2, sin cambios).
Mismo `<p class="help" id="mod-<k>-vacio">` y `aria-describedby` que hoy. Si queda un producto conservado y nada más coincide, la ayuda igual se muestra (informa que no hay **otros**).

### D5 — Eventos del buscador
- `input` delegado en `#mod-lineas` sobre `[data-buscar]` → `refrescarSelectsMod(false)` (no toca valor ni Categoría por D3). Con 100 líneas y unos cientos de productos el rellenado de todas las líneas es barato; si en verify se nota lento, se rellena solo la línea afectada (`llenarSelectMod` de esa línea + su ayuda), sin cambiar comportamiento.
- `keydown` `Escape` en `[data-buscar]` con texto → `preventDefault()` + `stopPropagation()`, vacía y refresca; vacío → no se intercepta y `ui.js` cierra el modal. El handler se registra en `#mod-lineas`, que recibe el evento antes que `document`.
- `leerLineasMod` no lee el buscador (guarda estática).

### D6 — Botón lápiz en la fila
- En `pintarTabla`, la celda de acciones pasa a `<td class="r acc">` con dos botones: **lápiz** (`button.btn.btn-secondary.btn-sm.btn-icon`, `data-editar=<código>`, `aria-label` "Modificar stock de " + nombre, `title` "Modificar stock") y "Eliminar" (sin cambios). El lápiz va **a la izquierda** de "Eliminar": la acción frecuente y no destructiva primero, la destructiva en el borde.
- Ícono: SVG inline de 16 px (trazo `currentColor`, `aria-hidden="true"`, `focusable="false"`), creado con `document.createElementNS` (sin `innerHTML`, sin librerías). Path de lápiz simple (2 segmentos), heredando el color del texto del botón.
- Tamaño: cuadrado del mismo alto que "Eliminar" en cada breakpoint (2rem desde 640 px; 2.5rem en móvil, por `.tbl-fit .btn-sm`). Estados hover/foco/active de `.btn-secondary` (design system); sin tokens nuevos. CSS nuevo en `app.css`: `.btn-icon { padding:0; width:<alto> }` y `.acc` con `white-space:nowrap` y separación `.375rem`.
- *Nombre accesible por nombre y no por código*: es lo que pidió el usuario y lo que se lee en la fila; "Eliminar" conserva "Eliminar CÓDIGO" (no se toca para no romper guardas ni verify previos).
- Delegación: el listener de `#inv-cuerpo` agrega la rama `[data-editar]` → `abrirModificar(codigo)`.

### D7 — Modal abierto desde el lápiz
`abrirModificar(codigo)` (el listener del botón general pasa a `() => abrirModificar()` para no recibir el evento):
1. Mismo reseteo de hoy y una línea nueva; `renumerarMod`; `refrescarSelectsMod(false)` (llena opciones).
2. Si hay `codigo` y existe (`buscarProducto`): `select.value = codigo`, `aplicarProductoMod(li)` (propone "Fijar en" = stock actual y precarga la Categoría), `actualizarLineaMod(li)`. Filtro en "Todas las categorías" y buscador vacío.
3. `UI.abrir(...)`; luego foco en el valor (`[data-valor]`) con `select()` del contenido, para tipear el número contado directamente. Sin `codigo`, el foco queda como hoy.
4. `cargarCatalogo()` → `refrescarSelectsMod(false)` conserva el producto (existe y está en el filtro). No se vuelve a llamar `aplicarProductoMod`, así no se pisa lo que el usuario ya haya escrito.
- *Por qué una sola línea y foco en el valor*: el gesto es "corregir el stock de este producto"; lo siguiente es escribir el número. Se mantiene "Agregar producto" para seguir con otros; el producto precargado queda ocupado (deshabilitado en las líneas nuevas).
- *Alternativas*: foco en el selector de producto (obliga a un Tab extra para lo único que falta), o abrir con el producto en el buscador (más pasos y ambiguo si el texto coincide con varios).
- Si el producto ya no existe (borrado desde otra pestaña antes de abrir), se abre con la línea vacía, como el botón general.

### D8 — Tests (Strict TDD, `unittest`)
- `tests/test_busqueda_js.py` (Node, RED reales): `filtrarConElegido` — sin elegido = `filtrar`; elegido que coincide no se duplica; elegido que no coincide con el texto se agrega en su posición original; elegido fuera de la categoría no se agrega; elegido inexistente se ignora; texto vacío devuelve el filtro por categoría. Triangulación de `filtrar` sobre dados de baja con tildes ("TORICA" → `C-99`) y de `mensajeSinCoincidencias` con texto y categoría (comportamiento ya existente: red de seguridad).
- `tests/test_frontend_buscador_modificar.py` (guardas estáticas, RED reales): plantilla con `input[type=search][data-buscar]` entre `data-filtro` y `data-producto` y etiqueta `data-buscar-etiqueta` "Buscar"; `renumerarMod` con `"Buscar por código o nombre, línea "` e id `-bus`; `llenarSelectMod` usa `Busqueda.filtrarConElegido` y no hay `.indexOf(`/`normalizar(` de búsqueda propios en `inventario.js`; ayuda con `Busqueda.mensajeSinCoincidencias`; listener `input` y `Escape` con `stopPropagation` sobre `data-buscar`; `leerLineasMod` sin `data-buscar`; `pintarTabla` crea `data-editar` con `"Modificar stock de "` y SVG por `createElementNS`, lápiz antes de `data-baja`; `abrirModificar(codigo)` y listener del botón general envuelto; CSS `.btn-icon`/`.acc` y grilla de `.mline-head` con el área del buscador; sin `innerHTML`.
- Guardas existentes de C-06h2 (`test_frontend_filtro_modificar.py`) deben seguir verdes; si alguna fija la grilla vieja de `.mline-head`, se actualiza en el mismo paso RED dejando constancia.
- Comportamiento en el navegador: verify con Playwright sobre una copia de `dev-local.db`, comparado con los mockups.

## UI Mockups

- Design system revision: 2
- Decision: yes (2026-12-01)
- Mockups: openspec/changes/paso-5k-buscador-editar-stock/mockups/ (`inventario-fila.html`, `modificar-stock.html`, `README.md`)
- Approval: approved (2026-12-01, by user)
- Preview: rendered (2026-12-01, 390x844 y 1440x900 vía http local, página completa con `?captura&largo`; `mockups/previews/inventario-fila-T1-{mobile,desktop}.png`, `modificar-stock-S1..S3-{mobile,desktop}.png`; sin scroll horizontal a 390 px, consola sin errores)
- Visual verify: passed (2026-12-01; capturas en `mockups/verify/`, 1440x900 y 390x844, sin diferencias relevantes, consola sin errores, red sin fallos)

Base: modal "Modificar stock" de `static/index.html` (44rem) y tabla de inventario actual, con los estilos reales (`design-system/tokens.css` + `ui.css` + `static/css/app.css`) y solo lo nuevo en `mockups/assets/mockup-5k.css`. Tema oscuro único, cabecera de texto "Inventario", sin marca. Solo los estados que cambian:

| ID | Archivo | Estado |
|----|---------|--------|
| T1 | `inventario-fila.html` | Tabla de inventario con el lápiz a la izquierda de "Eliminar" en cada fila; en desktop, foco visible en un lápiz |
| S1 | `modificar-stock.html#S1` | Línea 1 con `FIL-01` elegido; línea 2 con "fil" en el buscador y el selector desplegado (ilustración) con `FIL-01` deshabilitado y `FIL-02` |
| S2 | `modificar-stock.html#S2` | Línea 2 con "xyz": producto solo "Elegí un producto…" + ayuda "Ningún producto coincide con «xyz»" |
| S3 | `modificar-stock.html#S3` | Abierto desde el lápiz de `FIL-01`: una línea, "Fijar en" 9 seleccionado con foco, Categoría "Filtro" |

## Risks / Trade-offs

- [La cabecera de la línea gana una fila (el producto baja)] → el producto gana ancho; el modal ya scrollea; validado a 390 px en los mockups.
- [Producto conservado que no coincide con el texto puede sorprender] → es el que está elegido y se ve en el selector cerrado; la ayuda de lista vacía aclara cuando no hay otros.
- [Rellenar todas las líneas en cada tecla] → barato a esta escala; plan B en D5 sin cambiar comportamiento.
- [Celda de acciones más ancha en 390 px] → lápiz cuadrado de 40 px; el nombre se sigue partiendo (`.tbl-fit`); validado en T1 móvil.
- [El lápiz usa el stock de la tabla, que puede estar viejo si otra pestaña cambió el stock] → igual que elegir el producto hoy; `cargarCatalogo` actualiza la lista, y la API valida al guardar.

## Migration Plan

Sin migración ni cambios de API: solo `static/` y `tests/`. Rollback = revertir `index.html`, `busqueda.js`, `inventario.js` y `app.css`.

## Open Questions

- Ninguna que bloquee: D1 (por línea), D3 (conservar al buscar) y D7 (una línea, foco en el valor) son recomendaciones a confirmar con la aprobación de los mockups; si el usuario prefiere otra opción se actualizan specs, design, mockups y tareas antes del apply.
