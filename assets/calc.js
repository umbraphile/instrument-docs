/* Калькуляторы формул на странице formulas.html (волна C1).
   Данные читает из #calc-data (JSON от blocks_calc.py). Без #calc скрипт выходит тихо.
   Сетевых запросов нет, alert не используется. Подключается с defer. */
(function () {
  "use strict";

  if (typeof document === "undefined") return;
  var host = document.getElementById("calc");
  if (!host) return;

  var raw = document.getElementById("calc-data");
  var data = null;
  if (raw) {
    try { data = JSON.parse(raw.textContent || "{}"); } catch (e) { data = null; }
  }
  var items = (data && Array.isArray(data.items)) ? data.items : [];
  var byId = {};
  for (var n = 0; n < items.length; n++) {
    if (items[n] && items[n].id) byId[items[n].id] = items[n];
  }

  var ERR_NUMBER = "Введите число";
  var ERR_MIN = "Значение должно быть больше 0";

  function fail(out, message) {
    out.textContent = message;
    out.setAttribute("data-state", "err");
    out.classList.add("calc-err");
    out.classList.remove("calc-ok");
  }

  function ok(out, text) {
    out.textContent = text;
    out.setAttribute("data-state", "ok");
    out.classList.remove("calc-err");
    out.classList.add("calc-ok");
  }

  function fmt(value, decimals) {
    var d = (typeof decimals === "number" && decimals >= 0 && decimals <= 12) ? Math.round(decimals) : 2;
    var v = value === 0 ? 0 : value; /* -0 показываем как 0 */
    return v.toFixed(d);
  }

  function recalc(form, item) {
    var out = form.querySelector("[data-out]");
    if (!out) return;
    var fields = form.querySelectorAll("input[data-k]");
    var keys = [];
    var values = {};
    for (var i = 0; i < fields.length; i++) {
      var el = fields[i];
      var k = el.getAttribute("data-k");
      var text = String(el.value == null ? "" : el.value).trim();
      if (text === "") return fail(out, ERR_NUMBER);
      var num = Number(text);
      if (!isFinite(num)) return fail(out, ERR_NUMBER);
      var minAttr = el.getAttribute("min");
      var min = (minAttr === null || minAttr === "") ? -Infinity : Number(minAttr);
      if (isFinite(min) && num < min) return fail(out, ERR_MIN);
      keys.push(k);
      values[k] = num;
    }
    if (!item || typeof item.expr !== "string" || !keys.length) return fail(out, ERR_NUMBER);
    var result;
    try {
      var fn = new Function(keys.join(","), "return (" + item.expr + ");");
      var args = [];
      for (var j = 0; j < keys.length; j++) args.push(values[keys[j]]);
      result = fn.apply(null, args);
    } catch (e) {
      return fail(out, ERR_NUMBER);
    }
    if (typeof result !== "number" || !isFinite(result)) return fail(out, ERR_NUMBER);
    var unit = item.unit ? " " + item.unit : "";
    ok(out, fmt(result, item.decimals) + unit);
  }

  function resetForm(form, item) {
    var defs = {};
    var list = (item && Array.isArray(item.inputs)) ? item.inputs : [];
    for (var i = 0; i < list.length; i++) {
      if (list[i] && list[i].k) defs[list[i].k] = list[i]["def"];
    }
    var fields = form.querySelectorAll("input[data-k]");
    for (var j = 0; j < fields.length; j++) {
      var el = fields[j];
      var k = el.getAttribute("data-k");
      if (Object.prototype.hasOwnProperty.call(defs, k) && typeof defs[k] === "number") {
        el.value = String(defs[k]);
      } else {
        el.value = "";
      }
    }
  }

  function wire() {
    var forms = host.querySelectorAll("form.calc-card");
    for (var i = 0; i < forms.length; i++) {
      (function (form) {
        var item = byId[form.getAttribute("data-calc")];
        if (!item) return;
        var fields = form.querySelectorAll("input[data-k]");
        for (var j = 0; j < fields.length; j++) {
          fields[j].addEventListener("input", function () { recalc(form, item); });
        }
        form.addEventListener("submit", function (ev) {
          if (ev && ev.preventDefault) ev.preventDefault();
          recalc(form, item);
        });
        var reset = form.querySelector("[data-reset]");
        if (reset) {
          reset.addEventListener("click", function () {
            resetForm(form, item);
            recalc(form, item);
          });
        }
        recalc(form, item);
      })(forms[i]);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", wire);
  } else {
    wire();
  }
})();
