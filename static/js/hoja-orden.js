/* hoja-orden.js: hoja imprimible de una orden con formato de orden de servicio (spec impresion-ordenes).
   armar(orden) es puro (sin DOM ni red): devuelve el modelo con los textos ya formateados. pintar(contenedor, modelo)
   crea los nodos solo con createElement/textContent (sin HTML interpretado). Usa Formato y ChequeoFinal. */
(function () {
  "use strict";

  // Textos fijos al pie de la hoja (decision del usuario, 2026-11-30); un test fija el texto exacto.
  var LEYENDAS = [
    "PRECIOS DE INSUMOS IVA INCLUIDO",
    "PRECIOS DE MANO DE OBRA IVA INCLUIDO",
    "**** Repuesto filtro RAMA: se cotiza en base a la presunción que tiene este tipo de repuesto externo. En caso de tener otro filtro se re cotizara o en caso de no tener no se cobra. En el caso que la embarcación no posea filtro externo, se recomienda su instalación (No Incluida en este presupuesto).",
    "**** Los filtros de combustible serán reemplazados según el chequeo del técnico. En caso de no ser necesario, se descuenta el valor del insumo del presupuesto. NO alterando el valor del svs.",
    "**** El aceite de Pata se controla y el técnico evalúa la necesidad del cambio o no."
  ];

  // Cuantas leyendas son los dos textos de IVA (el resto son notas "****").
  var LEYENDAS_IVA = 2;

  function texto(v) { return v == null ? "" : String(v); }

  function seccion(titulo, esServicio) {
    return { tipo: "seccion", descripcion: titulo, servicio: !!esServicio };
  }

  // Fila de detalle; `servicio: null` = sin celda (la cubre el rowspan de la fila de arriba).
  function item(n, descripcion, extra) {
    var f = { tipo: "item", n: n, descripcion: descripcion, sino: "", servicio: "", cantidad: "", insumo: "", codigo: "" };
    for (var k in extra) f[k] = extra[k];
    return f;
  }

  function datos(o) {
    var F = window.Formato;
    return {
      izq: [["Cliente", texto(o.cliente)], ["Celular", texto(o.celular)], ["Casco", texto(o.casco)],
        ["Motor", texto(o.motor)], ["Tráiler", texto(o.trailer)]],
      der: [["Fecha", F.fecha(o.fecha)], ["Ingreso", F.fecha(o.fecha_ingreso)], ["Egreso", F.fecha(o.fecha_egreso)]]
    };
  }

  function filasServicio(o) {
    if (!o.servicio) return [];
    var precio = window.Formato.importe(o.servicio.precio);
    var chequeos = o.servicio.chequeos || [];
    var filas = [seccion("SERVICIO: " + o.servicio.nombre, true)];
    if (chequeos.length === 0) return filas.concat([item(1, "", { servicio: precio, span: 1 })]);
    chequeos.forEach(function (c, i) {
      filas.push(i === 0 ? item(1, c, { servicio: precio, span: chequeos.length }) : item(i + 1, c, { servicio: null }));
    });
    return filas;
  }

  function filasInsumos(o) {
    var comps = o.componentes || [];
    if (comps.length === 0) return [];
    return [seccion("INSUMOS")].concat(comps.map(function (c, i) {
      return item(i + 1, c.nombre, { cantidad: String(c.cantidad), insumo: window.Formato.importe(c.precio), codigo: c.codigo });
    }));
  }

  function filasAdicionales(o) {
    var procesos = o.procesos || [];
    if (procesos.length === 0) return [];
    return [seccion("SERVICIOS ADICIONALES")].concat(procesos.map(function (p, i) {
      return item(i + 1, p.nombre, { servicio: window.Formato.importe(p.precio) });
    }));
  }

  // Los seis items fijos, siempre: SI (con su precio o "—") si se hicieron, NO (sin precio) si no.
  function filasChequeo(o) {
    var hechos = {};
    (o.chequeo_final || []).forEach(function (c) { hechos[c.clave] = c; });
    return [seccion("CHEQUEO FINAL")].concat(window.ChequeoFinal.ITEMS.map(function (it, i) {
      var hecho = hechos[it.clave];
      return item(i + 1, it.nombre, hecho
        ? { sino: "SI", servicio: window.Formato.importe(hecho.precio) }
        : { sino: "NO" });
    }));
  }

  // Los valores salen de la orden tal como la devuelve la API (nunca se recalculan aca).
  function filasTotales(o) {
    var F = window.Formato;
    return [
      { tipo: "subtotal", descripcion: "SUBTOTAL", servicio: F.importe(o.subtotal_servicios), insumo: F.importe(o.subtotal_items), cierre: true },
      { tipo: "total", descripcion: "TOTAL", insumo: F.importe(o.total) }
    ];
  }

  function armar(o) {
    var F = window.Formato;
    var basico = { tipo: "subtotal", descripcion: "SUBTOTAL SERVICIO BÁSICO", servicio: F.importe(o.servicio ? o.servicio.precio : null), insumo: F.importe(o.subtotal_items) };
    var filas = [].concat(filasServicio(o), filasInsumos(o), [basico], filasAdicionales(o), filasChequeo(o), filasTotales(o));
    return { numero: o.numero, datos: datos(o), filas: filas };
  }

  // ---------------------------------------------------------------- DOM (solo textContent / createElement)

  function el(nombre, clase, contenido, atributos) {
    var nodo = document.createElement(nombre);
    if (clase) nodo.className = clase;
    if (contenido != null && contenido !== "") nodo.textContent = contenido;
    for (var k in (atributos || {})) nodo.setAttribute(k, atributos[k]);
    return nodo;
  }

  function celda(clase, contenido, atributos) { return el("td", clase, contenido, atributos); }

  function bloqueDatos(pares) {
    var dl = el("dl");
    pares.forEach(function (p) {
      dl.appendChild(el("dt", "", p[0]));
      dl.appendChild(el("dd", p[0] === "Celular" || p[0] === "Fecha" || p[0] === "Ingreso" || p[0] === "Egreso" ? "num" : "", p[1]));
    });
    return dl;
  }

  function encabezadoTabla() {
    var thead = el("thead");
    var r1 = el("tr");
    r1.appendChild(el("th", "", "N°", { rowspan: "2" }));
    r1.appendChild(el("th", "", "Descripción / tareas", { rowspan: "2" }));
    r1.appendChild(el("th", "", "Servicio", { colspan: "2" }));
    r1.appendChild(el("th", "", "Insumos", { colspan: "2" }));
    r1.appendChild(el("th", "", "Código", { rowspan: "2" }));
    var r2 = el("tr");
    ["SI/NO", "Precio", "Cant.", "Precio"].forEach(function (t) { r2.appendChild(el("th", "", t)); });
    thead.appendChild(r1);
    thead.appendChild(r2);
    return thead;
  }

  function filaDom(f) {
    var tr = el("tr", f.tipo === "seccion" ? "sec" : f.tipo === "subtotal" ? "sub" : f.tipo === "total" ? "tot" : "");
    if (f.tipo === "seccion") {
      tr.appendChild(celda("", f.descripcion, { colspan: "7" }));
    } else if (f.tipo === "subtotal") {
      tr.appendChild(celda("", f.descripcion, { colspan: "3" }));
      tr.appendChild(celda("r", f.servicio));
      tr.appendChild(celda(""));
      tr.appendChild(celda("r", f.insumo));
      tr.appendChild(celda(""));
    } else if (f.tipo === "total") {
      tr.appendChild(celda("lbl", f.descripcion, { colspan: "5" }));
      tr.appendChild(celda("r", f.insumo, { colspan: "2" }));
    } else {
      tr.appendChild(celda("c", String(f.n)));
      tr.appendChild(celda("", f.descripcion));
      tr.appendChild(celda("c sino", f.sino));
      if (f.servicio !== null) {
        tr.appendChild(celda("r" + (f.servicio === "—" ? " muted" : ""), f.servicio, f.span > 1 ? { rowspan: String(f.span) } : {}));
      }
      tr.appendChild(celda("c", f.cantidad));
      tr.appendChild(celda("r" + (f.insumo === "—" ? " muted" : ""), f.insumo));
      tr.appendChild(celda("mono", f.codigo));
    }
    return tr;
  }

  function cuerpoTabla(filas) {
    var tabla = el("table", "pt os hoja-tabla");
    var cols = el("colgroup");
    ["col-n", "", "col-sino", "col-srv", "col-cant", "col-ins", "col-cod"].forEach(function (c) { cols.appendChild(el("col", c)); });
    tabla.appendChild(cols);
    tabla.appendChild(encabezadoTabla());
    var tbody = null;
    filas.forEach(function (f) {
      if (!tbody || f.tipo === "seccion" || f.cierre) {
        tbody = el("tbody", f.tipo === "seccion" && f.servicio ? "srv" : "");
        tabla.appendChild(tbody);
      }
      tbody.appendChild(filaDom(f));
    });
    return tabla;
  }

  function pie() {
    var footer = el("footer", "os-pie");
    LEYENDAS.slice(0, LEYENDAS_IVA).forEach(function (t) { footer.appendChild(el("p", "iva", t)); });
    var ul = el("ul");
    LEYENDAS.slice(LEYENDAS_IVA).forEach(function (t) { ul.appendChild(el("li", "", t)); });
    footer.appendChild(ul);
    return footer;
  }

  // Pinta la hoja (datos, tabla y leyendas) dentro de `contenedor`; el encabezado comun lo llena Exportar.
  function pintar(contenedor, modelo) {
    contenedor.textContent = "";
    var datosSec = el("section", "os-datos", "", { "aria-label": "Datos del cliente y la embarcación" });
    datosSec.appendChild(bloqueDatos(modelo.datos.izq));
    datosSec.appendChild(bloqueDatos(modelo.datos.der));
    contenedor.appendChild(datosSec);
    contenedor.appendChild(cuerpoTabla(modelo.filas));
    contenedor.appendChild(pie());
  }

  window.HojaOrden = { LEYENDAS: LEYENDAS, armar: armar, pintar: pintar };
})();
