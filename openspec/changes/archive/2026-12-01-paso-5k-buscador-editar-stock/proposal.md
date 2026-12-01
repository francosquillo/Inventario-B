# Proposal — paso-5k-buscador-editar-stock (C-06k)

## Why

En "Modificar stock" el producto se elige de un selector que, aun con el filtro por categoría de C-06h2, puede tener decenas de opciones; el usuario conoce el código o parte del nombre y quiere tipearlo. Además, para corregir el stock de **un** producto que ya está viendo en la tabla hoy tiene que abrir el modal y volver a buscarlo. Pedido del usuario (2026-12-01), después de C-07b y antes de C-08.

Governance **BAJO**: solo presentación en el navegador. Sin cambios de esquema, de API ni de datos: funciona igual con `INVENTARIO_BACKEND=sqlite` y `supabase` porque usa los mismos endpoints de siempre. Con componente visual (mockup gate `system-and-mockups`, design system Revision 2).

## What Changes

- **Buscador por código o nombre en cada línea de "Modificar stock"**, ubicado entre "Filtrar por categoría" y "Producto" (se acota, se acota, se elige), con etiqueta visible **"Buscar"** y placeholder "Código o nombre". Acota los dos grupos del selector ("Activos" y "Dados de baja") por subcadena en código o nombre, sin distinguir mayúsculas ni tildes (la misma regla que el buscador del inventario de C-06c) y **combinado (Y)** con el filtro por categoría de la línea.
- **El producto ya elegido se conserva** aunque deje de coincidir con el texto (sigue elegido y visible en su grupo): escribir no borra el valor cargado. El filtro por categoría mantiene su comportamiento de C-06h2 (resetea si el producto no pertenece).
- Si filtro + búsqueda no dejan productos, la línea muestra la ayuda **"Ningún producto coincide con «texto»"** (o con «texto» en la categoría «X»), asociada al selector con `aria-describedby`; sin texto sigue la ayuda de C-06h2 "No hay productos en esta categoría.".
- `Escape` dentro del buscador con texto lo limpia (sin cerrar el modal); vacío, cierra el modal como siempre.
- **Botón lápiz en cada fila del inventario**, a la izquierda de "Eliminar": ícono SVG inline, `aria-label` **"Modificar stock de <nombre>"** y tooltip "Modificar stock". Abre "Modificar stock" con **una línea** ya cargada con ese producto ("Fijar en" con el stock actual propuesto y su Categoría precargada) y el foco en el valor, con el número seleccionado; se pueden agregar más líneas como siempre.
- **Reutiliza** `Busqueda.filtrar`, `Busqueda.porCategoria`, `Busqueda.productoSigueVisible` y `Busqueda.mensajeSinCoincidencias`; la única pieza pura nueva es la que suma el producto elegido a la lista filtrada (testeada con Node).
- **Fuera de alcance**: buscador en "Nuevo ingreso" o "Nueva orden", cambios en la API o el esquema, recordar búsqueda o filtro entre aperturas, lápiz para productos dados de baja (no aparecen en la tabla).
- Al archivar: actualizar KB 06 (US-005) y 07 (flujo de modificar stock).

## Capabilities

### New Capabilities
<!-- ninguna -->

### Modified Capabilities
- `interfaz-web`: se agregan "Buscador en la modificación de stock" y "Modificar stock desde una fila del inventario"; se ajusta "Selector de productos de la modificación" para que lo acoten filtro y buscador.

## Impact

- `static/index.html`: plantilla `tpl-mline` (buscador con su etiqueta entre el filtro y el producto).
- `static/js/busqueda.js`: función pura nueva para conservar el elegido en la lista filtrada.
- `static/js/inventario.js`: `pintarTabla` (botón lápiz), delegación de clics en `#inv-cuerpo`, `abrirModificar(codigo?)` (y su listener envuelto para no recibir el evento), `llenarSelectMod`, `actualizarAyudaMod`, `renumerarMod`, `alCambiarLineaMod`/evento `input` del buscador, `Escape` del buscador.
- `static/css/app.css`: grilla de `.mline-head` con la columna del buscador; celda de acciones con dos botones (390 px sin scroll horizontal).
- Tests: guardas estáticas nuevas (`tests/test_frontend_buscador_modificar.py`) y casos Node en `tests/test_busqueda_js.py`.
- Sin dependencias nuevas; sin cambios en `domain/`, `services/`, `repositories/`, `api/` ni en el esquema.
