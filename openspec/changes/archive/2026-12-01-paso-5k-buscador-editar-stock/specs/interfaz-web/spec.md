## ADDED Requirements

### Requirement: Buscador en la modificación de stock
Cada línea de "Modificar stock" SHALL tener, entre "Filtrar por categoría" y "Producto", un buscador "Buscar" que limita los productos ofrecidos en esa línea a los que contienen el texto en su código o nombre (sin distinguir mayúsculas ni tildes), combinado con el filtro por categoría. El producto ya elegido SHALL seguir elegido aunque no coincida. El buscador SHALL NOT afectar a otras líneas ni enviarse en `POST /api/stock/modificaciones`.

#### Scenario: Buscar por parte del código
- **GIVEN** activos `A-01` "Tornillo M8", `FIL-01` "Filtro de aceite Ford", `FIL-02` "Filtro de aire universal" y el dado de baja `C-99` "Junta tórica"
- **WHEN** el usuario escribe "fil" en el buscador de la línea 1
- **THEN** el selector de producto de la línea 1 ofrece solo `FIL-01` y `FIL-02` en "Activos", sin el grupo "Dados de baja"

#### Scenario: Buscar por nombre sin tildes ni mayúsculas
- **WHEN** el usuario escribe "TORICA" en el buscador de una línea
- **THEN** el selector ofrece solo `C-99` "Junta tórica", dentro del grupo "Dados de baja"

#### Scenario: Buscador combinado con el filtro por categoría
- **GIVEN** `ACE-01` "Aceite 10W-40 1 L" (categoría `aceite`) y `FIL-01` "Filtro de aceite Ford" (categoría `filtro`)
- **WHEN** el usuario elige "Filtro" en el filtro de la línea y escribe "aceite" en su buscador
- **THEN** el selector ofrece solo `FIL-01`

#### Scenario: Escribir con un producto elegido
- **GIVEN** la línea 1 con `FIL-01` elegido, "Fijar en" con 12 escrito por el usuario
- **WHEN** el usuario escribe "mot" en el buscador de esa línea
- **THEN** `FIL-01` sigue elegido con el valor 12 y su resultado, y el selector ofrece además los productos que contienen "mot"

#### Scenario: Búsqueda sin coincidencias
- **WHEN** el usuario escribe "xyz" en el buscador de la línea 2 con el filtro en "Todas las categorías"
- **THEN** el selector de esa línea ofrece solo "Elegí un producto…" y la línea muestra la ayuda "Ningún producto coincide con «xyz»", que desaparece al borrar el texto

#### Scenario: Búsqueda sin coincidencias dentro de una categoría
- **WHEN** el usuario elige "Motor" en el filtro de una línea y escribe "aceite" en su buscador
- **THEN** la línea muestra la ayuda "Ningún producto coincide con «aceite» en la categoría «Motor»"

#### Scenario: Escape limpia el buscador
- **GIVEN** el buscador de una línea con texto
- **WHEN** el usuario pulsa Escape en ese buscador
- **THEN** el texto se borra, el selector vuelve a ofrecer los productos del filtro y el modal sigue abierto; un segundo Escape con el buscador vacío cierra el modal

#### Scenario: Una línea no afecta a otra
- **WHEN** el usuario escribe "fil" en el buscador de la línea 2
- **THEN** el selector de la línea 1 sigue ofreciendo todos los productos de su filtro

#### Scenario: Línea nueva y reapertura
- **WHEN** el usuario agrega una línea, o cierra y vuelve a abrir el modal
- **THEN** el buscador de cada línea nueva arranca vacío

#### Scenario: El cuerpo no incluye la búsqueda
- **GIVEN** la línea 1 con "fil" en el buscador y `FIL-01` elegido en "Fijar en" 12
- **WHEN** el usuario guarda
- **THEN** la petición lleva esa línea con `codigo`, `modo`, `valor`, `nombre` y `categoria` como siempre y ningún campo de la búsqueda

#### Scenario: Etiqueta accesible por línea
- **WHEN** la línea 2 se renderiza
- **THEN** el buscador se anuncia como "Buscar por código o nombre, línea 2"

### Requirement: Modificar stock desde una fila del inventario
Cada fila de la tabla de inventario SHALL tener, a la izquierda de "Eliminar", un botón con ícono de lápiz cuyo nombre accesible es "Modificar stock de <nombre>". Al pulsarlo SHALL abrirse "Modificar stock" con una sola línea con ese producto elegido ("Fijar en" con el stock actual y su Categoría precargada) y el foco en el valor seleccionado; el usuario SHALL poder agregar más líneas y guardar como siempre.

#### Scenario: Abrir desde la fila
- **GIVEN** `FIL-01` "Filtro de aceite Ford", categoría `filtro`, stock 9
- **WHEN** el usuario pulsa el lápiz de la fila de `FIL-01`
- **THEN** se abre "Modificar stock" con 1 línea: producto `FIL-01`, "Fijar en" 9, resultado "Stock actual 9 · sin cambios", Categoría "Filtro", y el foco en el valor 9 seleccionado

#### Scenario: Corregir y guardar directo
- **GIVEN** el modal abierto desde el lápiz de `FIL-01` con stock 9
- **WHEN** el usuario escribe 7 y guarda
- **THEN** se envía `POST /api/stock/modificaciones` con una línea `FIL-01` "Fijar en" 7, y la tabla muestra `FIL-01` con stock 7

#### Scenario: Agregar otra línea
- **GIVEN** el modal abierto desde el lápiz de `FIL-01`
- **WHEN** el usuario pulsa "Agregar producto"
- **THEN** aparece la línea 2 vacía y en su selector `FIL-01` aparece deshabilitado con "— ya está en otra línea"

#### Scenario: Nombre accesible del lápiz
- **WHEN** la tabla muestra `FIL-01` "Filtro de aceite Ford"
- **THEN** su botón lápiz se anuncia como "Modificar stock de Filtro de aceite Ford", y "Eliminar" conserva su nombre accesible

#### Scenario: El botón general sigue abriendo vacío
- **WHEN** el usuario pulsa el botón "Modificar stock" de la barra de acciones
- **THEN** el modal abre con una línea vacía ("Elegí un producto…"), como antes

## MODIFIED Requirements

### Requirement: Selector de productos de la modificación
El selector de producto de cada línea SHALL ofrecer los productos activos (`GET /api/inventario`) y, en un grupo aparte "Dados de baja", los de `GET /api/productos/inactivos`, cada uno como "CÓDIGO · Nombre (stock N)", limitados ambos grupos por el filtro por categoría y el buscador de la línea (el producto elegido se sigue ofreciendo aunque no coincida con el texto); un grupo sin productos no se muestra. Un producto ya elegido en otra línea SHALL quedar deshabilitado en las demás.

#### Scenario: Producto dado de baja
- **GIVEN** el producto dado de baja `C-99` "Junta" con stock 2
- **WHEN** el usuario abre el selector y elige `C-99`
- **THEN** lo encuentra en el grupo "Dados de baja" y la línea avisa según lo que cargue: "Dado de baja: se va a reactivar al guardar." si el stock resultante cambia y queda mayor que 0 (sumar, o fijar en un valor distinto mayor que 0), o "Dado de baja: sigue dado de baja (sin cambio de stock)." / "Dado de baja: sigue dado de baja (stock 0)." si no

#### Scenario: Aviso de un dado de baja según el stock cargado
- **GIVEN** la línea 2 tiene el producto dado de baja `C-99` con stock 2 en modo "Fijar en"
- **WHEN** el usuario deja el valor en 2, lo cambia a 0 o lo cambia a 6
- **THEN** con 2 y con 0 la línea avisa que sigue dado de baja y con 6 avisa "Dado de baja: se va a reactivar al guardar."

#### Scenario: Producto ya elegido
- **GIVEN** la línea 1 tiene `A-01`
- **WHEN** el usuario abre el selector de la línea 2
- **THEN** `A-01` aparece deshabilitado

#### Scenario: Producto ya elegido dentro de un filtro
- **GIVEN** la línea 1 tiene `AC-10` y la línea 2 tiene el filtro en "Aceite"
- **WHEN** el usuario abre el selector de la línea 2
- **THEN** `AC-10` aparece deshabilitado con "— ya está en otra línea"

#### Scenario: Producto ya elegido dentro de una búsqueda
- **GIVEN** la línea 1 tiene `FIL-01` y la línea 2 tiene "fil" en el buscador
- **WHEN** el usuario abre el selector de la línea 2
- **THEN** `FIL-01` aparece deshabilitado con "— ya está en otra línea" y `FIL-02` habilitado
