/* formato.js: importes y fechas para papel (spec impresion-ordenes: Formato de importes impresos, Formato de fechas impresas); sin DOM ni red, aritmetica entera. La pantalla sigue con Precios.formatear. */
(function () {
  "use strict";

  var MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

  // centavos|null -> "$ 73.800,0" (un decimal si los centavos terminan en 0) | "$ 12.500,55" | "—"
  function importe(centavos) {
    if (centavos == null) return "—";
    var pesos = String(Math.floor(centavos / 100)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    var cent = centavos % 100;
    var dec = cent % 10 === 0 ? String(cent / 10) : (cent < 10 ? "0" : "") + cent;
    return "$ " + pesos + "," + dec;
  }

  // "AAAA-MM-DD" -> "DD-mmm-AA"; vacio/null -> "".
  function fecha(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso == null ? "" : iso));
    if (!m) return "";
    return m[3] + "-" + MESES[Number(m[2]) - 1] + "-" + m[1].slice(2);
  }

  window.Formato = { importe: importe, fecha: fecha };
})();
