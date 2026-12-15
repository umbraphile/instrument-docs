/* Блок «Решение задачи в окне программы»: вкладки, шаги, подсветка, поля, график.
 * Разметку собирает tools/taskmock.py; классы описаны в site/assets/taskmock.css.
 * Никаких зависимостей: работает на страницах модулей атласа.
 */
(function () {
  "use strict";

  var SVG_X0 = 40, SVG_X1 = 306;

  function all(sel, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  }

  function text(el, value) {
    if (el) el.textContent = value;
  }

  function fmt(value) {
    var n = Number(value);
    if (!isFinite(n)) return String(value);
    return String(Math.round(n * 1000) / 1000);
  }

  function same(a, b) {
    var x = Number(String(a).replace(",", ".").trim());
    var y = Number(String(b).replace(",", ".").trim());
    if (isFinite(x) && isFinite(y)) {
      return Math.abs(x - y) <= 1e-9 * Math.max(1, Math.abs(x), Math.abs(y));
    }
    return String(a).trim().toLowerCase() === String(b).trim().toLowerCase();
  }

  function init(sec) {
    var steps = all(".tm-step", sec);
    if (!steps.length) return;

    var tabs = all(".tm-tab", sec);
    var panes = all(".tm-pane", sec);
    var panels = all(".tm-panel", sec);
    var status = sec.querySelector("[data-status]");
    var progress = sec.querySelector("[data-progress]");
    var progressTab = sec.querySelector("[data-progress-tab]");
    var progressBar = sec.querySelector("[data-progressbar]");
    var progressFill = sec.querySelector("[data-progress-fill]");
    var progressRange = sec.querySelector("[data-progress-range]");
    var stepsList = sec.querySelector(".tm-steps");
    var curN = sec.querySelector("[data-cur-n]");
    var curTab = sec.querySelector("[data-cur-tab]");
    var curAction = sec.querySelector("[data-cur-action]");
    var curValue = sec.querySelector("[data-cur-value]");
    var curExpect = sec.querySelector("[data-cur-expect]");
    var curError = sec.querySelector("[data-cur-error]");
    var curErrorText = sec.querySelector("[data-cur-error-text]");
    var prev = sec.querySelector("[data-prev]");
    var next = sec.querySelector("[data-next]");
    var total = steps.length;
    var current = 0;
    var currentPanel = null;

    function activePane() {
      return sec.querySelector(".tm-pane.active") || panes[0] || null;
    }

    function activateTab(name) {
      var found = false;
      tabs.forEach(function (tab) {
        var on = tab.dataset.tab === name;
        if (on) found = true;
        tab.classList.toggle("active", on);
        tab.setAttribute("aria-selected", on ? "true" : "false");
        tab.tabIndex = on ? 0 : -1;
      });
      if (!found) return false;
      panes.forEach(function (pane) {
        var on = pane.dataset.pane === name;
        pane.classList.toggle("active", on);
        if (on) pane.removeAttribute("hidden");
        else pane.setAttribute("hidden", "");
      });
      return true;
    }

    function activatePanel(name) {
      if (!name) return false;
      var target = null;
      panels.forEach(function (panel) {
        var on = panel.dataset.panel === name;
        if (on) target = panel;
        panel.classList.toggle("active", on);
        if (on) panel.removeAttribute("hidden");
        else panel.setAttribute("hidden", "");
      });
      if (target) currentPanel = target;
      // Открытая панель — это выделенный объект дерева: без него Details
      // «Solid» висит рядом с деревом без единой подсветки.
      if (target) selectNode(target.dataset.panelNode || "");
      return !!target;
    }

    function selectNode(id) {
      var hit = false;
      all(".tm-node", sec).forEach(function (node) {
        var on = !!id && node.dataset.node === id;
        node.classList.toggle("active", on);
        node.setAttribute("aria-selected", on ? "true" : "false");
        if (on) hit = true;
      });
      return hit;
    }

    function nodeLabel(id) {
      var el = sec.querySelector('.tm-node[data-node="' + id + '"] .tm-node-name');
      return el ? el.textContent.replace(/[▾▸]/g, "").trim() : "";
    }

    function fieldLabel(fieldId) {
      var panel = sec.querySelector(".tm-panel.active") || currentPanel;
      if (!panel || !fieldId) return "";
      var input = panel.querySelector('[data-field="' + fieldId + '"]');
      var row = input ? input.closest(".tm-row") : null;
      var lab = row ? row.querySelector("label") : null;
      return lab ? lab.textContent.trim() : "";
    }

    // Короткое имя цели шага: строка состояния называет объект, а не
    // пересказывает инструкцию (её целиком показывает .tm-current).
    function targetLabel(step) {
      if (step.dataset.control) return step.dataset.control;
      var field = fieldLabel(step.dataset.field);
      if (field) return field;
      var node = nodeLabel(step.dataset.node);
      if (node) return node;
      var panel = sec.querySelector('.tm-panel[data-panel="' + step.dataset.panel + '"] .tm-panel-title');
      if (panel) return panel.textContent.replace("Details of", "").replace(/[«»]/g, "").trim();
      return "—";
    }

    function clearMarks() {
      all(".tm-target", sec).forEach(function (el) {
        el.classList.remove("tm-target");
        el.removeAttribute("data-target-step");
      });
      all(".tm-badge", sec).forEach(function (badge) { badge.remove(); });
    }

    function mark(el, n) {
      if (!el) return false;
      el.classList.add("tm-target");
      el.setAttribute("data-target-step", String(n));
      var badge = document.createElement("span");
      badge.className = "tm-badge";
      badge.textContent = String(n);
      badge.setAttribute("aria-hidden", "true");
      el.appendChild(badge);
      return true;
    }

    function reveal(el) {
      var p = el.parentElement;
      var guard = 0;
      while (p && p !== sec && guard < 30) {
        var cs = window.getComputedStyle(p);
        if (/(auto|scroll)/.test(cs.overflowX + " " + cs.overflowY)) {
          var er = el.getBoundingClientRect();
          var pr = p.getBoundingClientRect();
          if (er.left < pr.left) p.scrollLeft -= (pr.left - er.left) + 8;
          else if (er.right > pr.right) p.scrollLeft += (er.right - pr.right) + 8;
          if (er.top < pr.top) p.scrollTop -= (pr.top - er.top) + 8;
          else if (er.bottom > pr.bottom) p.scrollTop += (er.bottom - pr.bottom) + 8;
        }
        p = p.parentElement;
        guard += 1;
      }
    }

    function updateGraph(panel) {
      if (!panel) return;
      all("[data-graph]", panel).forEach(function (graph) {
        var field = graph.dataset.markerField || "";
        if (!field) return;
        var input = panel.querySelector('[data-field="' + field + '"]');
        if (!input) return;
        var value = Number(String(input.value).replace(",", "."));
        if (!isFinite(value)) return;
        var xmax = Number(graph.dataset.xmax) || 10;
        var x = SVG_X0 + (Math.min(value, xmax) / xmax) * (SVG_X1 - SVG_X0);
        var line = graph.querySelector(".tm-marker line");
        var label = graph.querySelector("[data-marker-label]");
        var beyond = graph.querySelector(".tm-beyond");
        if (line) {
          line.setAttribute("x1", x.toFixed(1));
          line.setAttribute("x2", x.toFixed(1));
        }
        if (label) label.textContent = fmt(value) + " с";
        if (beyond) {
          beyond.setAttribute("x", x.toFixed(1));
          beyond.setAttribute("width", Math.max(0, SVG_X1 - x).toFixed(1));
        }
        graph.setAttribute("data-marker-value", String(value));
      });
    }

    function syncStepRows(panel) {
      if (!panel) return;
      var counter = panel.querySelector('[data-field="number_of_steps"]');
      var stepsCount = counter ? Number(counter.value) : 99;
      all("[data-needs-steps]", panel).forEach(function (row) {
        var need = Number(row.dataset.needsSteps) || 0;
        if (need > stepsCount) row.setAttribute("hidden", "");
        else row.removeAttribute("hidden");
      });
    }

    function autoFill(step) {
      var panel = sec.querySelector("[data-auto]");
      if (!panel) return;
      var object = "";
      var node = step.dataset.node;
      if (node) {
        var nodeEl = sec.querySelector('[data-node="' + node + '"]');
        if (nodeEl) {
          var nameEl = nodeEl.querySelector(".tm-node-name");
          object = nameEl ? nameEl.textContent.replace("▾", "").trim() : "";
        }
      }
      if (!object) object = step.dataset.control || "Модель";
      text(panel.querySelector("[data-auto-title]"), "Details of «" + object + "»");
      text(panel.querySelector("[data-auto-object]"), object);
      text(panel.querySelector("[data-auto-command]"), step.dataset.control || "—");
      text(panel.querySelector("[data-auto-input]"), step.dataset.input || "—");
      text(panel.querySelector("[data-auto-result]"), step.dataset.result || "—");
      var tip = panel.querySelector("[data-auto-tip]");
      if (tip) {
        tip.textContent = step.dataset.tip || "";
        if (tip.textContent) tip.removeAttribute("hidden");
        else tip.setAttribute("hidden", "");
      }
    }

    function scrollStep(el, allowPage) {
      if (!el) return;
      var box = stepsList && (stepsList.scrollHeight > stepsList.clientHeight + 1)
        ? stepsList : null;
      if (box) {
        var er = el.getBoundingClientRect(), pr = box.getBoundingClientRect();
        if (er.top < pr.top) box.scrollTop -= (pr.top - er.top) + 6;
        else if (er.bottom > pr.bottom) box.scrollTop += (er.bottom - pr.bottom) + 6;
        if (allowPage === false) return;
        return;
      }
      if (allowPage === false) return;
      var r = el.getBoundingClientRect();
      var vh = window.innerHeight || 0;
      if (r.top < 60 || r.bottom > vh - 20) {
        // behavior: instant — иначе html{scroll-behavior:smooth} из app.css
        // растягивает переход и шаг остаётся за кадром.
        window.scrollTo({ top: Math.max(0, window.scrollY + r.top - 80),
                          behavior: "instant" });
      }
    }

    function updateRange() {
      if (!progressRange) return;
      var first = 1, last = total;
      var scrollable = stepsList && stepsList.scrollHeight > stepsList.clientHeight + 1;
      if (scrollable) {
        var pr = stepsList.getBoundingClientRect();
        first = total;
        last = 1;
        steps.forEach(function (el, i) {
          var r = el.getBoundingClientRect();
          if (r.bottom > pr.top + 1 && r.top < pr.bottom - 1) {
            first = Math.min(first, i + 1);
            last = Math.max(last, i + 1);
          }
        });
        if (first > last) { first = 1; last = total; }
      }
      text(progressRange, "видно " + first + "–" + last + " из " + total);
    }

    function showStep(index, opts) {
      opts = opts || {};
      if (index < 1) index = 1;
      if (index > total) index = total;
      if (!total) return;
      var step = steps[index - 1];
      current = index;
      steps.forEach(function (el, i) {
        el.classList.toggle("active", i === index - 1);
        if (i === index - 1) el.setAttribute("aria-current", "step");
        else el.removeAttribute("aria-current");
      });

      clearMarks();

      var tabName = step.dataset.tab;
      if (tabName) activateTab(tabName);
      var panelName = step.dataset.panel;
      if (panelName) activatePanel(panelName);
      // Поле ищем только в активной панели Details: одинаковые data-field
      // (Define By у Force и у Analysis Settings) встречаются в разных панелях.
      var panel = sec.querySelector(".tm-panel.active") || currentPanel;

      var marked = null;
      if (step.dataset.control) {
        var pane = activePane();
        var needle = step.dataset.control;
        var cmd = all("[data-control]", pane).filter(function (el) {
          return el.dataset.control === needle;
        })[0];
        if (cmd) marked = cmd;
      }
      if (!marked && step.dataset.field && panel) {
        var input = all("[data-field]", panel).filter(function (el) {
          return el.dataset.field === step.dataset.field;
        })[0];
        if (input) {
          var row = input.closest(".tm-row") || input;
          if (row.hasAttribute && row.hasAttribute("hidden")) row.removeAttribute("hidden");
          marked = mark(row, index) ? row : null;
          if (input.matches("input, select")) input.setAttribute("aria-describedby", "tm-cur-" + index);
        }
      }
      if (!marked && step.dataset.node) {
        var nodeEl = all("[data-node]", sec).filter(function (el) {
          return el.dataset.node === step.dataset.node;
        })[0];
        if (nodeEl) marked = nodeEl;
      }
      if (marked && !marked.classList.contains("tm-target")) mark(marked, index);
      if (marked && !opts.silent) reveal(marked);
      // Дерево: у шага ВСЕГДА есть выделенный узел, иначе Details висит
      // рядом с деревом без единой подсветки (auto-панель живёт без
      // currentPanel). Порядок: узел панели шага → узел шага → прежний
      // выделенный → первый в дереве.
      var nodeId = "";
      if (step.dataset.panel) {
        var panelOfStep = panels.filter(function (p) {
          return p.dataset.panel === step.dataset.panel;
        })[0];
        nodeId = panelOfStep ? (panelOfStep.dataset.panelNode || "") : "";
      }
      if (!nodeId) nodeId = step.dataset.node || "";
      if (!nodeId) {
        var activeNode = sec.querySelector(".tm-node.active");
        nodeId = activeNode ? (activeNode.dataset.node || "") : "";
      }
      if (!nodeId) {
        var firstNode = sec.querySelector(".tm-node");
        nodeId = firstNode ? (firstNode.dataset.node || "") : "";
      }
      // Узел без панели, но с собственной панелью Details: открываем её,
      // чтобы панель и подсветка говорили об одном объекте.
      if (step.dataset.node && !step.dataset.panel) {
        var match = panels.filter(function (p) {
          return p.dataset.panelNode === step.dataset.node;
        })[0];
        if (match) activatePanel(match.dataset.panel);
      }
      if (nodeId) selectNode(nodeId);
      scrollStep(steps[index - 1], opts.initial ? false : true);

      if (panel) updateGraph(panel);
      if (sec.dataset.auto === "1") autoFill(step);

      text(curN, String(index));
      text(curTab, step.dataset.tab || "");
      text(curAction, step.dataset.action || "");
      text(curValue, step.dataset.value || "—");
      text(curExpect, step.dataset.expect || "—");
      if (curError && curErrorText) {
        var bad = step.dataset.error || "";
        curErrorText.textContent = bad;
        if (bad) curError.removeAttribute("hidden");
        else curError.setAttribute("hidden", "");
      }
      text(progress, "Шаг " + index + " из " + total);
      if (progressTab) text(progressTab, step.dataset.tab || "");
      if (progressBar) progressBar.setAttribute("aria-valuenow", String(index));
      if (progressFill) progressFill.style.width = (index / total * 100).toFixed(1) + "%";
      updateRange();
      if (status) {
        // Состояние окна, не пересказ инструкции: .tm-current уже даёт action
        // целиком, дословный дубль в строке состояния читается как сбой.
        text(status, "Готово: шаг " + index + " из " + total +
          " · цель «" + targetLabel(step) + "»");
      }
      if (prev) prev.disabled = index <= 1;
      if (next) next.disabled = index >= total;
    }

    function checkField(input) {
      var expect = input.dataset.expect;
      if (expect === undefined || expect === "") return;
      var row = input.closest(".tm-row");
      var msg = row ? row.querySelector(".tm-msg") : null;
      var ok = same(input.value, expect);
      if (row) {
        row.classList.toggle("tm-ok", ok);
        row.classList.toggle("tm-bad", !ok);
      }
      if (msg) {
        msg.textContent = ok ? "верно" : "не то: ожидается " + expect +
          (row && row.querySelector(".tm-unit") ? " " + row.querySelector(".tm-unit").textContent : "");
      }
      var panel = input.closest(".tm-panel");
      if (panel) {
        updateGraph(panel);
        syncStepRows(panel);
      }
    }

    tabs.forEach(function (tab) {
      tab.addEventListener("click", function () {
        activateTab(tab.dataset.tab);
        if (status) text(status, "Вкладка «" + tab.dataset.tab + "». Шаг " + current + " из " + total + ".");
      });
    });

    steps.forEach(function (step, i) {
      step.addEventListener("click", function (event) {
        if (event && event.preventDefault) event.preventDefault();
        showStep(i + 1);
      });
    });

    // Клик по узлу дерева тоже выделяет узел (и открывает его панель Details,
    // если она есть): дерево — управляемый список, а не картинка.
    all(".tm-node", sec).forEach(function (node) {
      node.addEventListener("click", function (event) {
        // Дерево вложенное: без stopPropagation клик по Solid всплывает
        // до Geometry и Model, и выделяется самый внешний узел.
        if (event && event.stopPropagation) event.stopPropagation();
        var id = node.dataset.node || "";
        if (!id) return;
        var own = panels.filter(function (p) {
          return p.dataset.panelNode === id;
        })[0];
        if (own) activatePanel(own.dataset.panel);  // activatePanel сам зовёт selectNode
        else selectNode(id);
        if (status) {
          text(status, "Выделен узел «" + (nodeLabel(id) || id) + "». Шаг " +
            current + " из " + total + ".");
        }
      });
    });

    all(".tm-cmd", sec).forEach(function (cmd) {
      cmd.addEventListener("click", function () {
        clearMarks();
        cmd.classList.add("tm-target");
        var badge = document.createElement("span");
        badge.className = "tm-badge";
        badge.textContent = String(current);
        badge.setAttribute("aria-hidden", "true");
        cmd.appendChild(badge);
        if (status) {
          text(status, "Команда «" + cmd.dataset.control + "» — макет, не выполняется. " +
            "Подсветку даёт шаг " + current + " из " + total + ".");
        }
      });
    });

    all("input, select", sec).forEach(function (input) {
      var handler = function () { checkField(input); };
      input.addEventListener("input", handler);
      input.addEventListener("change", handler);
    });

    if (prev) prev.addEventListener("click", function () { showStep(current - 1); });
    if (next) next.addEventListener("click", function () { showStep(current + 1); });
    window.addEventListener("resize", function () { updateRange(); });

    sec.addEventListener("keydown", function (event) {
      var tag = (event.target.tagName || "").toLowerCase();
      if (tag === "input" || tag === "select" || tag === "textarea") return;
      if (event.key === "ArrowRight") {
        event.preventDefault();
        showStep(current + 1);
      } else if (event.key === "ArrowLeft") {
        event.preventDefault();
        showStep(current - 1);
      } else if (event.key === "Escape") {
        clearMarks();
        if (status) text(status, "Подсветка снята. Шаг " + current + " из " + total + ".");
      }
    });

    // Панели и таблица могут содержать поля, которые шаг не подсвечивает:
    // проверка всё равно должна работать при вводе. Первичная отрисовка графика.
    if (currentPanel) updateGraph(currentPanel);
    panels.forEach(function (panel) {
      if (panel.querySelector("[data-graph]")) updateGraph(panel);
      syncStepRows(panel);
    });
    showStep(1, { silent: true, initial: true });
  }

  function boot() {
    all("[data-tm]").forEach(init);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
