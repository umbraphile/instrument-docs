"""Блок «Как сделать шаг за шагом»: data/guide-steps/<product>/<module-id>.json.

Файл шагов:
  {"title": "Как сделать шаг за шагом", "note": "...",
   "steps": [{"n": 1, "action": "...", "button": "Geometry",
              "input": "...", "result": "...", "tip": "..."}]}

guide_block(product, module_id, base="", m=None) возвращает готовый <section class="guide">
или пустую строку, если данных нет. Кнопка шага подсвечивает одноимённую кнопку
ленты (.rb-btn), если та есть в DOM: класс .is-step на 1,5 с.

Кнопка шага печатается только тогда, когда её подпись реально есть в ленте ЭТОЙ
страницы (см. available_labels): в DOM попадают лишь вкладки целевой группы и
вкладки маршрута, кнопки остальных вкладок недоступны. Иначе текст шага выводится
обычным span без data-btn — мёртвых кнопок (клик не подсвечивает ничего) нет.
"""
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

_esc = html.escape

_CACHE = {}


def _load(rel):
    if rel in _CACHE:
        return _CACHE[rel]
    try:
        with open(os.path.join(DATA, rel), encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        doc = {}
    _CACHE[rel] = doc
    return doc


def _find(items, name):
    for item in items or []:
        if item.get("name") == name:
            return item
    return None


def _route_steps(app, route):
    """Шаги маршрута, прошедшие проверку по раскладке (как в blocks_ribbon)."""
    tabs = [t for t in (app.get("tabs") or []) if t.get("groups")]
    out = []
    for step in (route or {}).get("steps") or []:
        tab = _find(tabs, step.get("tab"))
        if tab is None:
            continue
        group = _find(tab.get("groups"), step.get("group"))
        if group is None:
            continue
        if step.get("button") not in [b.get("label") for b in group.get("buttons") or []]:
            continue
        out.append((tab, group, step))
    return out


def available_labels(product, module_id, m=None, icons_ok=None):
    """Подписи .rb-btn, которые окажутся в DOM страницы этого модуля.

    Набор повторяет то, что делает blocks_ribbon.ribbon_html: целевая вкладка
    целиком, остальные вкладки — только если через них идёт маршрут, и в них
    только группы с кнопками маршрута (одноимённые группы не дублируются).
    Если раскладки нет, страница падает на toolbar_mock со списком m["toolbar"];
    None означает «лёнты на странице нет вовсе».
    """
    table = _load("ribbon-map.json")
    rec = table.get("%s/%s" % (product, module_id)) if product else None
    if not isinstance(rec, dict):
        rec = table.get(module_id)
    if isinstance(rec, dict):
        doc = _load(os.path.join("ribbon", "%s.json" % product))
        app = (doc.get("apps") or {}).get(rec.get("app")) if isinstance(doc, dict) else None
        if isinstance(app, dict):
            tabs = [t for t in (app.get("tabs") or []) if t.get("groups")]
            tab = _find(tabs, rec.get("tab"))
            group = _find(tab.get("groups"), rec.get("group")) if tab else None
            if group is not None:
                routes = _load("ribbon-routes.json")
                route = routes.get("%s/%s" % (product, module_id)) if isinstance(routes, dict) else None
                steps = _route_steps(app, route if isinstance(route, dict) else {})
                step_no = {(s.get("tab"), s.get("group"), s.get("button"))
                           for (t, g, s) in steps}
                step_tabs = {s.get("tab") for (t, g, s) in steps}
                labels = set()
                for t in [x for x in tabs if x is tab or x.get("name") in step_tabs]:
                    gs = t.get("groups") or []
                    if t is not tab:
                        gs = [g for g in gs
                              if any((t.get("name"), g.get("name"), b.get("label")) in step_no
                                     for b in g.get("buttons") or [])]
                    seen = set()
                    for g in gs:
                        gname = g.get("name") or ""
                        if gname in seen:  # вторая копия группы не печатается
                            continue
                        seen.add(gname)
                        for b in g.get("buttons") or []:
                            if b.get("label"):
                                labels.add(b["label"])
                return labels
    # Раскладки нет — build_site печатает toolbar_mock из полей модуля.
    items = (m or {}).get("toolbar") or []
    if not items:
        return None
    out = set()
    for t in items:
        if not t.get("label"):
            continue
        if icons_ok is not None and not _icon_ok(t.get("icon"), icons_ok):
            continue
        out.add(t["label"])
    return out


def _icon_ok(path, icons_ok):
    try:
        return bool(icons_ok(path))
    except Exception:
        return True


def load_steps(product, module_id):
    if not product or not module_id:
        return None
    path = os.path.join(DATA, "guide-steps", product, f"{module_id}.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(doc, dict) or not doc.get("steps"):
        return None
    return doc


def _step_html(step, n, avail=None):
    action = (step.get("action") or "").strip()
    if not action:
        return ""
    button = (step.get("button") or "").strip()
    btn = ""
    if button:
        if avail is None or button in avail:
            # Кнопка есть в ленте страницы — можно кликнуть и подсветить.
            btn = ('<button class="guide-btn" type="button" data-btn="%s">%s</button>'
                   % (_esc(button, quote=True), _esc(button)))
        else:
            # Такой кнопки на странице нет: печатаем имя без data-btn, чтобы клик
            # не выглядел рабочим (мёртвая кнопка).
            btn = ('<span class="guide-key" style="font-weight:600;color:var(--accent)">'
                   '%s</span>' % _esc(button))
    body = ['<div class="guide-action">%s%s</div>' % (_esc(action), (" " + btn) if btn else "")]
    inp = (step.get("input") or "").strip()
    if inp:
        body.append('<div class="guide-input">вход: <code>%s</code></div>' % _esc(inp))
    res = (step.get("result") or "").strip()
    if res:
        body.append('<div class="guide-result">\u2192 %s</div>' % _esc(res))
    tip = (step.get("tip") or "").strip()
    if tip:
        body.append('<div class="guide-tip"><small>%s</small></div>' % _esc(tip))
    return ('<li class="guide-step"><div class="guide-num">%d</div>'
            '<div class="guide-body">%s</div></li>' % (n, "".join(body)))


_SCRIPT = """
(function () {
  var root = document.getElementById("guide");
  if (!root || root.getAttribute("data-ready")) return;
  root.setAttribute("data-ready", "1");

  function norm(s) {
    s = (s || "").replace(/Шаг\s*\d+\s*:\s*/, "");
    return s.replace(/\s+/g, " ").trim();
  }

  function pick(name) {
    if (!name) return null;
    var els = document.querySelectorAll(".rb-btn");
    for (var i = 0; i < els.length; i++) {
      // Подпись берём из .rb-cap: у кнопки-шага в textContent ещё номер-бейдж.
      var capEl = els[i].querySelector(".rb-cap");
      var cap = norm(capEl ? capEl.textContent : els[i].textContent);
      var title = norm(els[i].getAttribute("title"));
      if (cap === name) return els[i];
      if (title.indexOf(name + " ·") === 0) return els[i];
      if (title.indexOf(name + " —") === 0) return els[i];
      if (title.indexOf(name) === 0 && title.charAt(name.length) === " ") return els[i];
    }
    return null;
  }

  function flash(el, ms) {
    if (!el) return;
    var had = el.classList.contains("is-step");
    var outline = el.style.outline;
    var offset = el.style.outlineOffset;
    el.classList.add("is-step");
    el.style.outline = "2px solid var(--accent)";
    el.style.outlineOffset = "1px";
    window.setTimeout(function () {
      if (!had) el.classList.remove("is-step");
      el.style.outline = outline;
      el.style.outlineOffset = offset;
    }, ms);
  }

  function route() {
    var names = [];
    var btns = root.querySelectorAll(".guide-btn");
    for (var i = 0; i < btns.length; i++) {
      names.push(btns[i].getAttribute("data-btn"));
    }
    var k = 0;
    function next() {
      if (k >= names.length) return;
      var el = pick(names[k]);
      k += 1;
      if (el) {
        el.scrollIntoView({ block: "center", behavior: "smooth" });
        flash(el, 600);
      }
      window.setTimeout(next, 600);
    }
    next();
  }

  root.addEventListener("click", function (e) {
    var b = e.target.closest ? e.target.closest(".guide-btn") : null;
    if (b) {
      flash(pick(b.getAttribute("data-btn")), 1500);
      return;
    }
    var r = e.target.closest ? e.target.closest(".guide-route") : null;
    if (r) route();
  });
})();
"""


def _route_target(product, module_id):
    """Целевая кнопка модуля из ribbon-map — для страниц, где ни один шаг не дал кнопки."""
    table = _load("ribbon-map.json")
    rec = table.get("%s/%s" % (product, module_id))
    if not isinstance(rec, dict):
        rec = table.get(module_id)
    if not isinstance(rec, dict):
        return ""
    return (rec.get("button") or "").strip()


def guide_block(product, module_id, base="", m=None, icons_ok=None):
    doc = load_steps(product, module_id)
    if not doc:
        return ""
    try:
        avail = available_labels(product, module_id, m, icons_ok)
    except Exception:
        avail = None

    steps = []
    n = 0
    button_steps = 0
    for step in doc.get("steps") or []:
        n += 1
        html_step = _step_html(step, step.get("n") or n, avail)
        if html_step:
            steps.append(html_step)
            if '<button class="guide-btn"' in html_step:
                button_steps += 1
    if not steps:
        return ""
    # Ни один шаг не дал кнопки: подсветить нечего, хотя лента на странице есть.
    # Привязываем целевую кнопку раскладки к первому шагу — это факт из ribbon-map,
    # а не выдумка о том, какую кнопку нажимать.
    if button_steps == 0 and steps:
        target = _route_target(product, module_id)
        if target and (avail is None or target in avail):
            first = doc.get("steps")[0]
            patched = dict(first)
            patched["button"] = target
            html_step = _step_html(patched, first.get("n") or 1, avail)
            if '<button class="guide-btn"' in html_step:
                steps[0] = html_step
                button_steps = 1

    title = (doc.get("title") or "Как сделать шаг за шагом").strip()
    note = (doc.get("note") or "").strip()
    note_html = '<p class="guide-note"><small>%s</small></p>' % _esc(note) if note else ""
    # Кнопка маршрута и скрипт нужны только если после фильтра остались кнопки.
    has_buttons = '<button class="guide-btn"' in "".join(steps)
    route = ('<div class="guide-foot"><button class="guide-route" type="button">'
             'Показать весь маршрут</button></div>') if has_buttons else ""
    script = "<script>%s</script>" % _SCRIPT if has_buttons else ""

    # Шаги описывают действия; входы и выходы — отдельным блоком из полей модуля,
    # потому что «что вводишь и что появляется» — факт из данных, а не догадка.
    io_html = ""
    if m:
        ins = [x for x in (m.get("inputs") or []) if isinstance(x, str) and x.strip()][:5]
        outs = [x for x in (m.get("outputs") or []) if isinstance(x, str) and x.strip()][:5]
        if ins or outs:
            cols = []
            if ins:
                cols.append('<div class="guide-io-col"><div class="guide-io-head">На входе</div><ul>%s</ul></div>'
                            % "".join("<li>%s</li>" % _esc(x) for x in ins))
            if outs:
                cols.append('<div class="guide-io-col"><div class="guide-io-head">На выходе</div><ul>%s</ul></div>'
                            % "".join("<li>%s</li>" % _esc(x) for x in outs))
            io_html = ('<div class="guide-io">%s</div>' % "".join(cols))

    return ('<section class="guide" id="guide">'
            '<h2>%s</h2>%s<ol class="guide-steps">%s</ol>%s%s%s</section>'
            % (_esc(title), note_html, "".join(steps), route, io_html, script))
