/* Трекер изучения и закладок атласа. Состояние хранится в localStorage
   под ключом atlas-tracker-v1: {"done": {...}, "marks": {...}}.
   Запросов в сеть нет, пользовательский текст выводится через textContent. */
(function () {
  "use strict";

  var KEY = "atlas-tracker-v1";
  var DEFAULT_TOTALS = { ansys: 80, kicad: 15, knime: 50 };
  var EMPTY_MARKS = "Пока пусто: отметьте модуль кнопкой на его странице";
  var LABEL_DONE_IDLE = "Изучено";
  var LABEL_DONE_ACTIVE = "Изучено: отменить";
  var LABEL_MARK_IDLE = "В закладки";
  var LABEL_MARK_ACTIVE = "В закладках";

  function isPlainObject(value) {
    return !!value && typeof value === "object" && !Array.isArray(value);
  }

  function emptyState() {
    return { done: {}, marks: {} };
  }

  function normalize(raw) {
    var state = emptyState();
    if (!isPlainObject(raw)) return state;
    ["done", "marks"].forEach(function (bucket) {
      if (!isPlainObject(raw[bucket])) return;
      Object.keys(raw[bucket]).forEach(function (key) {
        if (key.indexOf("/") > 0) state[bucket][key] = raw[bucket][key];
      });
    });
    return state;
  }

  function loadState() {
    try {
      return normalize(JSON.parse(localStorage.getItem(KEY) || "null"));
    } catch (err) {
      return emptyState();
    }
  }

  var state = loadState();
  var titles = {};

  function saveState() {
    try {
      localStorage.setItem(KEY, JSON.stringify(state));
    } catch (err) {
      /* Приватный режим или переполнение хранилища: состояние остаётся в памяти. */
    }
  }

  function hasTracker() {
    return !!document.querySelector(
      ".tk-bar, [data-tk-module], [data-tk-progress], [data-tk-marks], [data-tk-io]"
    );
  }

  function collectTitles() {
    var bars = document.querySelectorAll("[data-tk-module]");
    Array.prototype.forEach.call(bars, function (bar) {
      var key = bar.getAttribute("data-tk-module");
      var title = bar.getAttribute("data-tk-title");
      if (key && title) titles[key] = title;
    });
  }

  function titleFor(key) {
    if (titles[key]) return titles[key];
    var entry = state.done[key] || state.marks[key];
    if (isPlainObject(entry) && typeof entry.title === "string" && entry.title) return entry.title;
    return key;
  }

  function setMessage(text) {
    var nodes = document.querySelectorAll("[data-tk-msg]");
    Array.prototype.forEach.call(nodes, function (node) {
      node.textContent = text;
    });
  }

  function syncButton(button, active, idleLabel, activeLabel) {
    if (!button) return;
    button.setAttribute("aria-pressed", active ? "true" : "false");
    button.textContent = active ? activeLabel : idleLabel;
  }

  function renderBars() {
    var bars = document.querySelectorAll("[data-tk-module]");
    Array.prototype.forEach.call(bars, function (bar) {
      var key = bar.getAttribute("data-tk-module");
      if (!key) return;
      syncButton(bar.querySelector("[data-tk-done]"), !!state.done[key],
        LABEL_DONE_IDLE, LABEL_DONE_ACTIVE);
      syncButton(bar.querySelector("[data-tk-mark]"), !!state.marks[key],
        LABEL_MARK_IDLE, LABEL_MARK_ACTIVE);
    });
  }

  function renderProgress() {
    var nodes = document.querySelectorAll("[data-tk-progress]");
    Array.prototype.forEach.call(nodes, function (node) {
      var scope = node.getAttribute("data-tk-progress") || "all";
      var total = parseInt(node.getAttribute("data-tk-total"), 10);
      if (!(total > 0)) {
        if (scope === "all") {
          total = Object.keys(DEFAULT_TOTALS).reduce(function (sum, name) {
            return sum + DEFAULT_TOTALS[name];
          }, 0);
        } else {
          total = DEFAULT_TOTALS[scope] || 0;
        }
      }
      var keys = Object.keys(state.done);
      var count = scope === "all"
        ? keys.length
        : keys.filter(function (key) {
            return key.indexOf(scope + "/") === 0;
          }).length;
      if (total > 0 && count > total) count = total;
      var text = node.querySelector("[data-tk-count]");
      if (text) text.textContent = "Изучено " + count + " из " + total;
      var fill = node.querySelector(".tk-fill");
      if (fill) {
        var percent = total > 0 ? Math.min(100, Math.round(count / total * 1000) / 10) : 0;
        fill.style.width = percent + "%";
      }
      var track = node.querySelector(".tk-bar-track");
      if (track) track.setAttribute("aria-valuenow", String(count));
    });
  }

  function moduleHref(key) {
    var parts = key.split("/");
    var product = parts.shift();
    var base = (document.body && document.body.getAttribute("data-base")) || "";
    return base + "modules/" + encodeURIComponent(product) + "/" +
      encodeURIComponent(parts.join("/")) + ".html";
  }

  function renderMarks() {
    var nodes = document.querySelectorAll("[data-tk-marks]");
    Array.prototype.forEach.call(nodes, function (node) {
      if (!node.getAttribute("data-tk-empty")) {
        node.setAttribute("data-tk-empty", node.textContent.trim() || EMPTY_MARKS);
      }
      while (node.firstChild) node.removeChild(node.firstChild);
      var keys = Object.keys(state.marks).sort(function (a, b) {
        return titleFor(a).localeCompare(titleFor(b), "ru");
      });
      if (!keys.length) {
        node.textContent = node.getAttribute("data-tk-empty") || EMPTY_MARKS;
        return;
      }
      var list = document.createElement("ul");
      keys.forEach(function (key) {
        var item = document.createElement("li");
        var link = document.createElement("a");
        link.setAttribute("href", moduleHref(key));
        link.textContent = titleFor(key);
        item.appendChild(link);
        list.appendChild(item);
      });
      node.appendChild(list);
    });
  }

  function renderAll() {
    renderBars();
    renderProgress();
    renderMarks();
  }

  function toggle(bucket, key, bar) {
    if (!key) return;
    if (state[bucket][key]) {
      delete state[bucket][key];
    } else {
      var title = (bar && bar.getAttribute("data-tk-title")) || titleFor(key);
      state[bucket][key] = { t: Date.now(), title: title };
    }
    saveState();
    renderAll();
  }

  function bindBars() {
    var bars = document.querySelectorAll("[data-tk-module]");
    Array.prototype.forEach.call(bars, function (bar) {
      if (bar.__tkBound) return;
      bar.__tkBound = true;
      var key = bar.getAttribute("data-tk-module");
      var doneButton = bar.querySelector("[data-tk-done]");
      var markButton = bar.querySelector("[data-tk-mark]");
      if (doneButton) {
        doneButton.addEventListener("click", function () {
          toggle("done", key, bar);
        });
      }
      if (markButton) {
        markButton.addEventListener("click", function () {
          toggle("marks", key, bar);
        });
      }
    });
  }

  function exportState() {
    var blob = new Blob([JSON.stringify(state, null, 2)], { type: "application/json" });
    var url = URL.createObjectURL(blob);
    var link = document.createElement("a");
    link.setAttribute("href", url);
    link.setAttribute("download", "atlas-progress.json");
    link.style.display = "none";
    document.body.appendChild(link);
    link.click();
    window.setTimeout(function () {
      if (link.parentNode) link.parentNode.removeChild(link);
      URL.revokeObjectURL(url);
    }, 0);
    setMessage("Прогресс сохранён в файл atlas-progress.json");
  }

  function importFile(file) {
    if (!file) return;
    var reader = new FileReader();
    reader.onload = function () {
      var parsed;
      try {
        parsed = JSON.parse(String(reader.result));
      } catch (err) {
        setMessage("Файл не подходит: внутри не JSON.");
        return;
      }
      if (!isPlainObject(parsed) || !isPlainObject(parsed.done) || !isPlainObject(parsed.marks)) {
        setMessage("Файл не подходит: нужен объект с полями done и marks.");
        return;
      }
      var added = 0;
      Object.keys(parsed.done).forEach(function (key) {
        if (key.indexOf("/") > 0) {
          state.done[key] = parsed.done[key];
          added += 1;
        }
      });
      Object.keys(parsed.marks).forEach(function (key) {
        if (key.indexOf("/") > 0) {
          state.marks[key] = parsed.marks[key];
          added += 1;
        }
      });
      saveState();
      renderAll();
      setMessage("Импортировано: " + added + " отметок");
    };
    reader.onerror = function () {
      setMessage("Файл не прочитан.");
    };
    reader.readAsText(file);
  }

  function resetState() {
    if (!window.confirm("Сбросить отметки изучения и закладки?")) return;
    try {
      localStorage.removeItem(KEY);
    } catch (err) {
      /* Хранилище недоступно: чистим состояние в памяти. */
    }
    state = emptyState();
    renderAll();
    setMessage("Отметки изучения и закладки сброшены.");
  }

  function bindIo() {
    var boxes = document.querySelectorAll("[data-tk-io]");
    Array.prototype.forEach.call(boxes, function (box) {
      if (box.__tkBound) return;
      box.__tkBound = true;
      var exportButton = box.querySelector("[data-tk-export]");
      var importButton = box.querySelector("[data-tk-import]");
      var fileInput = box.querySelector("[data-tk-file]") || box.querySelector('input[type="file"]');
      var resetButton = box.querySelector("[data-tk-reset]");
      if (exportButton) exportButton.addEventListener("click", exportState);
      if (importButton && fileInput) {
        importButton.addEventListener("click", function () {
          fileInput.click();
        });
      }
      if (fileInput) {
        fileInput.addEventListener("change", function () {
          var file = fileInput.files && fileInput.files.length ? fileInput.files[0] : null;
          fileInput.value = "";
          importFile(file);
        });
      }
      if (resetButton) resetButton.addEventListener("click", resetState);
    });
  }

  function onStorage(event) {
    if (event.key === KEY || event.key === null) {
      state = loadState();
      renderAll();
    }
  }

  function fixConspectLinks() {
    var base = (document.body && document.body.getAttribute("data-base")) || "";
    var links = document.querySelectorAll("[data-tk-conspect]");
    Array.prototype.forEach.call(links, function (link) {
      link.setAttribute("href", base + "conspect.html");
    });
  }

  function init() {
    fixConspectLinks();
    if (!hasTracker()) return;
    collectTitles();
    bindBars();
    bindIo();
    window.addEventListener("storage", onStorage);
    renderAll();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
