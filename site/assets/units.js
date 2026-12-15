/* Конвертер единиц на странице units.html.
   Данные читает из #units-conv-data (JSON, отданный blocks_units.py).
   Без #conv скрипт выходит тихо. Сетевых запросов нет. */
(function (root) {
  "use strict";

  var cache = {};

  function compile(expr) {
    if (!cache[expr]) {
      /* Выражение приходит из data/units-conv.json, вид: x + 273.15. */
      try {
        cache[expr] = new Function("x", "return (" + expr + ");");
      } catch (e) {
        cache[expr] = function () { return NaN; };
      }
    }
    return cache[expr];
  }

  function toBase(qty, unit, x) {
    if (qty.kind === "temp" || typeof unit.to_base === "string") {
      return compile(unit.to_base)(x);
    }
    return x * unit.factor;
  }

  function fromBase(qty, unit, base) {
    if (qty.kind === "temp" || typeof unit.from_base === "string") {
      return compile(unit.from_base)(base);
    }
    return base / unit.factor;
  }

  function fmt(v) {
    if (typeof v !== "number" || !isFinite(v)) return "Введите число";
    if (v === 0) return "0";
    var a = Math.abs(v);
    if (a >= 1e-4 && a < 1e6) {
      return String(Number(v.toPrecision(6)));
    }
    return v.toExponential(5).replace(/\.?0+e/, "e");
  }

  function convert(qty, unitId, value) {
    if (!qty || !isFinite(value)) return null;
    var from = null, i;
    for (i = 0; i < qty.units.length; i++) {
      if (qty.units[i].id === unitId) { from = qty.units[i]; break; }
    }
    if (!from) return null;
    var base = toBase(qty, from, value);
    var rows = [];
    for (i = 0; i < qty.units.length; i++) {
      var u = qty.units[i];
      var val = fromBase(qty, u, base);
      rows.push({ id: u.id, name: u.name, sym: u.sym, value: val });
    }
    return { base: base, rows: rows };
  }

  function findQty(doc, id) {
    var list = doc.quantities || [];
    for (var i = 0; i < list.length; i++) {
      if (list[i].id === id) return list[i];
    }
    return list[0] || null;
  }

  function fillUnits(qty, unitSel, keepId) {
    unitSel.textContent = "";
    var chosen = null;
    for (var i = 0; i < qty.units.length; i++) {
      var u = qty.units[i];
      var opt = document.createElement("option");
      opt.value = u.id;
      opt.textContent = u.sym + " — " + u.name;
      unitSel.appendChild(opt);
      if (u.id === keepId) chosen = u.id;
    }
    if (!chosen) chosen = qty.units.length ? qty.units[0].id : "";
    unitSel.value = chosen;
    return chosen;
  }

  function renderRows(out, qty, unitId, value) {
    out.textContent = "";
    var res = convert(qty, unitId, value);
    for (var i = 0; i < qty.units.length; i++) {
      var u = qty.units[i];
      var tr = document.createElement("tr");
      tr.setAttribute("data-conv-row", u.id);
      var tdName = document.createElement("td");
      tdName.textContent = u.name;
      var tdVal = document.createElement("td");
      tdVal.className = "conv-val";
      tdVal.textContent = res ? fmt(res.rows[i].value) : "Введите число";
      var tdSym = document.createElement("td");
      tdSym.className = "conv-sym";
      tdSym.textContent = u.sym;
      tr.appendChild(tdName);
      tr.appendChild(tdVal);
      tr.appendChild(tdSym);
      out.appendChild(tr);
    }
  }

  function init(section) {
    if (section.getAttribute("data-conv-ready") === "1") return;
    section.setAttribute("data-conv-ready", "1");
    var dataEl = section.querySelector("#units-conv-data");
    if (!dataEl) return;
    var doc;
    try { doc = JSON.parse(dataEl.textContent); } catch (e) { return; }
    if (!doc || !doc.quantities || !doc.quantities.length) return;

    var qtySel = section.querySelector("[data-conv-qty]");
    var unitSel = section.querySelector("[data-conv-unit]");
    var valEl = section.querySelector("[data-conv-val]");
    var out = section.querySelector("[data-conv-out]");
    var note = section.querySelector("[data-conv-note]");
    if (!qtySel || !unitSel || !valEl || !out) return;

    function recalc() {
      var qty = findQty(doc, qtySel.value);
      if (!qty) return;
      var raw = String(valEl.value).trim();
      var num = raw === "" ? NaN : Number(raw);
      if (note) note.textContent = qty.note || "";
      renderRows(out, qty, unitSel.value, num);
    }

    function onQty() {
      var qty = findQty(doc, qtySel.value);
      if (!qty) return;
      fillUnits(qty, unitSel, null);
      recalc();
    }

    qtySel.addEventListener("change", onQty);
    unitSel.addEventListener("change", recalc);
    valEl.addEventListener("input", recalc);
    valEl.addEventListener("change", recalc);

    var startQty = findQty(doc, qtySel.value);
    if (startQty) {
      var keep = unitSel.value || null;
      fillUnits(startQty, unitSel, keep);
    }
    recalc();
  }

  function boot() {
    if (typeof document === "undefined") return;
    var section = document.querySelector("#conv");
    if (!section) return;
    init(section);
  }

  var API = { convert: convert, fmt: fmt, toBase: toBase, fromBase: fromBase, init: init };
  if (root) root.ATLAS_UNITS = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", boot);
    } else {
      boot();
    }
  }
})(typeof window !== "undefined" ? window : (typeof globalThis !== "undefined" ? globalThis : this));
