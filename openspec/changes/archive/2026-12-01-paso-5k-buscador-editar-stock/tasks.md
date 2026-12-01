# Tasks

> **GATE: el apply NO empieza hasta que** (a) el usuario revise las decisiones de `design.md` (en especial D1 buscador por línea, D3 conservar el producto al buscar y D7 lápiz con una línea y foco en el valor) y (b) `design.md` § UI Mockups diga `Approval: approved (<fecha>, by user)` para T1, S1, S2 y S3. Si una decisión cambia, actualizar specs, design, mockups y estas tareas antes del apply.
>
> **Strict TDD**: RED (test que falla por la razón correcta, ejecutado y visto en rojo) → GREEN (mínimo código) → TRIANGULATE (cada caso nuevo primero; si pasa sin código nuevo, anotar por qué) → REFACTOR (verde tras cada paso). JS puro con Node desde `unittest` (patrón de `tests/test_busqueda_js.py`, se omite sin Node); el resto del frontend con guardas estáticas (patrón de `tests/test_frontend_filtro_modificar.py`); el comportamiento en el navegador se verifica en el grupo 6 contra `specs/` y los mockups aprobados.
>
> **Comando** (desde la raíz): `.venv/Scripts/python -m unittest discover -s tests -t .`; un módulo: `.venv/Scripts/python -m unittest tests.test_<modulo> -v`.
>
> **Reglas duras**:
> - `unittest` solamente; sin pytest; sin dependencias nuevas (reglas duras 1 y 4).
> - Solo `static/` y `tests/`: sin cambios en `domain/`, `services/`, `repositories/`, `api/` ni en el esquema. El cuerpo de `POST /api/stock/modificaciones` no cambia (vale para `INVENTARIO_BACKEND=sqlite` y `supabase`).
> - `design-system/tokens.css` y `ui.css` intactos; CSS nuevo solo en `static/css/app.css` con tokens existentes. En JS: solo `textContent`/`createElement`/`createElementNS`, sin `innerHTML`.
> - Nunca leer ni escribir `.env`; el verify usa una **copia** de `dev-local.db`; sin commits (reglas duras 2 y 6).

## 0. Mockups (gate, lo hace el orquestador)

- [x] 0.1 Crear solo los mockups necesarios en `openspec/changes/paso-5k-buscador-editar-stock/mockups/` (`inventario-fila.html` T1; `modificar-stock.html` S1, S2, S3; `README.md` con estados, omisiones justificadas y `Approval: pending`) y verificar que abren localmente
- [x] 0.2 Renderizar a 390x844 y 1440x900 en `mockups/previews/`; registrar `Preview: rendered (<fecha>)` en `design.md`
- [x] 0.3 Presentar capturas y enlaces al usuario y obtener su aprobación explícita; registrar `Approval: approved (<fecha>, by user)` en `design.md` y en `mockups/README.md`

## 1. Red de seguridad

- [x] 1.1 Correr la suite completa y anotar el baseline (`Ran N tests ... OK`, cuántos se omiten por Node); si algo falla, detenerse y reportarlo como falla preexistente
- [x] 1.2 Confirmar `node` disponible (si no, cubrir la lógica pura en el verify con `browser_evaluate`) y que `tests.test_busqueda_js`, `tests.test_frontend_filtro_modificar` y `tests.test_frontend_estatico` están verdes

## 2. Lógica pura en `busqueda.js` — spec `interfaz-web` (Buscador en la modificación de stock) (design D3, D8)

- [x] 2.1 RED (`tests/test_busqueda_js.py`): `filtrarConElegido(productos, texto, categoria, elegido)` — sin elegido devuelve lo mismo que `filtrar`; elegido que coincide aparece una sola vez; elegido que no coincide con el texto se agrega en su posición original; elegido fuera de la categoría no se agrega; elegido inexistente se ignora. Verificar rojo (la función no existe)
- [x] 2.2 GREEN: implementar `filtrarConElegido` reutilizando `filtrar` y `porCategoria` y exportarla en `window.Busqueda`. Verificar verde
- [x] 2.3 TRIANGULATE: texto vacío + categoría (= `porCategoria`), lista de dados de baja con tildes ("TORICA" → `C-99`), `mensajeSinCoincidencias("xyz", "")` y `("aceite", "Motor")` (existentes: anotar si pasan sin código nuevo)
- [x] 2.4 REFACTOR; `tests.test_busqueda_js` completo verde

## 3. Plantilla y estilos — spec `interfaz-web` (Buscador…, Modificar stock desde una fila) (mockups T1, S1–S3 = criterio de aceptación) (design D2, D6)

- [x] 3.1 RED (`tests/test_frontend_buscador_modificar.py`, nuevo): `tpl-mline` tiene `<input type="search" … data-buscar>` dentro de `.mline-head`, **después** de `select[data-filtro]` y **antes** de `select[data-producto]`, con etiqueta `data-buscar-etiqueta` "Buscar", placeholder "Código o nombre" y `autocomplete="off"`; `app.css` define el área del buscador en `.mline-head` (≥ 640 px: producto en la segunda fila bajo filtro + buscador; < 640 px: buscador y producto en filas propias) y `.btn-icon`/`.acc` para la celda de acciones. Verificar rojo
- [x] 3.2 GREEN: plantilla en `static/index.html` y CSS en `static/css/app.css` (tokens existentes; sin scroll horizontal a 390 px). Verificar verde
- [x] 3.3 TRIANGULATE: guardas de C-06h2 (`tests.test_frontend_filtro_modificar`) y `tests.test_frontend_estatico` siguen verdes; si una guarda fija la grilla anterior, actualizarla con nota en el commit de la tarea
- [x] 3.4 REFACTOR; suite verde

## 4. Buscador en `inventario.js` — spec `interfaz-web` (Buscador en la modificación de stock, Selector de productos de la modificación) (design D3, D4, D5)

- [x] 4.1 RED (guardas): `llenarSelectMod` recibe el texto y usa `Busqueda.filtrarConElegido(productos, …)` y `Busqueda.filtrarConElegido(inactivos, …)`; `refrescarSelectsMod` pasa el valor de `[data-buscar]` de cada línea; `actualizarAyudaMod` usa `Busqueda.mensajeSinCoincidencias` con texto y conserva `AYUDA_SIN_PRODUCTOS` sin texto; listener `input` sobre `[data-buscar]` en `#mod-lineas`; `keydown` `Escape` con `stopPropagation` solo si hay texto; `renumerarMod` pone `id` `mod-<k>-bus`, `for` de la etiqueta y `aria-label` `"Buscar por código o nombre, línea " + n`; `leerLineasMod` no lee `data-buscar`; ninguna comparación de texto propia en `inventario.js` (sin `normalizar(`/`.indexOf(` de búsqueda). Verificar rojo
- [x] 4.2 GREEN: implementar D3–D5. Verificar verde
- [x] 4.3 TRIANGULATE (guardas): cambiar el filtro por categoría sigue reseteando por `productoSigueVisible` (rama `data-filtro` de C-06h2 intacta); la ayuda se quita al borrar el texto; `tests.test_api_modificaciones` verde (la API no cambió)
- [x] 4.4 REFACTOR; suite verde

## 5. Botón lápiz y apertura precargada — spec `interfaz-web` (Modificar stock desde una fila del inventario) (design D6, D7)

- [x] 5.1 RED (guardas): `pintarTabla` crea un botón `data-editar` con `aria-label` `"Modificar stock de " + p.nombre`, `title` "Modificar stock", clase `btn-icon` y SVG por `document.createElementNS("http://www.w3.org/2000/svg", …)` con `aria-hidden`, agregado **antes** del botón `data-baja`; la delegación de `#inv-cuerpo` tiene la rama `[data-editar]` → `abrirModificar(`; `abrirModificar(codigo)` elige el producto, llama `aplicarProductoMod` y enfoca `[data-valor]` con `.select()`; el listener de `#btn-modificar` es `() => abrirModificar()`. Verificar rojo
- [x] 5.2 GREEN: implementar D6–D7. Verificar verde
- [x] 5.3 TRIANGULATE (guardas): "Eliminar" conserva `"Eliminar " + p.codigo` y `data-baja`; sin `innerHTML` en `inventario.js`; `print.css` sigue ocultando la columna de acciones
- [x] 5.4 REFACTOR; suite completa verde (baseline + nuevos, cero fallas) y `openspec validate paso-5k-buscador-editar-stock --strict` sin errores

## 6. Verify en el navegador

- [x] 6.1 Playwright contra la app real (uvicorn sobre una **copia** de `dev-local.db`, `INVENTARIO_BACKEND=sqlite`) a 1440x900 y 390x844, comparando con T1 y S1–S3: buscar por código y por nombre sin tildes; combinado con categoría; producto elegido conservado al escribir (valor intacto); ayuda sin coincidencias que aparece y desaparece; Escape limpia sin cerrar y luego cierra; una línea no afecta a otra; ocupado deshabilitado dentro de la búsqueda; lápiz abre con una línea precargada, foco en el valor seleccionado, guardar envía el cuerpo de siempre (inspeccionar el request) y la tabla se actualiza; "Agregar producto" desde el lápiz; botón general abre vacío; nombre accesible del lápiz; teclado y foco visible; sin scroll horizontal a 390 px. Capturas en `mockups/verify/`, consola sin errores y red sin pedidos fallidos inesperados. Detener el servidor iniciado (solo su PID)
- [x] 6.2 Registrar `Visual verify:` en `design.md` (passed / differences / manual)

## Workflow follow-up

- Al archivar: actualizar KB 06 (US-005, buscador por línea y lápiz) y 07 (flujo de modificar stock), y `CHANGES.md` (C-06k `[x]` con fecha).
- Esperar "Continuar" del usuario antes de proponer C-08 (`paso-7-despliegue-vercel`).
