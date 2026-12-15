"""Макеты окон KiCad и KNIME: схема окна из иконок установленной версии.

Каждая зона окна — кнопка `.wb-cell` с `data-cell="<продукт>:<модуль>"`.
Объяснение показывает тот же механизм, что у макета Workbench: справа
открывается `.wb-side`, данные берутся из `window.ATLAS_MOCK_CELLS`
(см. `mock_cells_json()`). Разметка без JS, новые классы — с префиксом `.mk2-`.

Названия зон — заголовки модулей из `data/<продукт>/*.json`, иконки — поля
`icon` тех же модулей (файлы из `site/assets/icons/`).
"""
import json
import os

from mockups import MOCK_BADGE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

# --------------------------------------------------------------------------
# Данные
# --------------------------------------------------------------------------


def _modules(product):
    """Модули продукта: id -> запись из data/<product>/*.json."""
    out = {}
    folder = os.path.join(DATA, product)
    if not os.path.isdir(folder):
        return out
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                doc = json.load(f)
        except (OSError, ValueError):
            continue
        for m in doc.get("modules", []):
            if isinstance(m, dict) and m.get("id"):
                out[m["id"]] = m
    return out


# (модуль, подпись состояния, что это, что проверять)
KICAD_ZONES = [
    ("project-manager", "дерево проекта",
     "Главное окно KiCad: дерево файлов .kicad_pro, .kicad_sch и .kicad_pcb, "
     "запуск редакторов, ERC и DRC, обновление платы из схемы. Само ничего не "
     "рисует — связывает инструменты и хранит настройки проекта.",
     ["В дереве один проект и оба файла: схема и плата",
      "Плата обновлена из схемы после последней правки",
      "Отчёты ERC и DRC лежат рядом с проектом"]),
    ("eeschema", "лист схемы",
     "Схемный редактор: символы, цепи, шины, иерархические листы. На выходе "
     ".kicad_sch, netlist для платы и BOM из полей символов; ERC проверяет "
     "электрические правила до трассировки.",
     ["Все цепи замкнуты, ERC без ошибок",
      "У каждого символа заполнены Value, Footprint, Datasheet",
      "Netlist совпадает с тем, что ждёт Pcbnew"]),
    ("pcbnew", "медь и DRC",
     "Редактор платы: расстановка посадочных мест, дорожки, переходные "
     "отверстия, полигоны. DRC сверяет медь с правилами зазоров, ширин и "
     "отверстий; на выходе .kicad_pcb, Gerber, сверление и STEP.",
     ["DRC без нарушений зазоров и ширин",
      "Все цепи из netlist разведены",
      "Слои и стек совпадают с возможностями фабрики"]),
    ("3dviewer", "объём платы",
     "Собирает плату с 3D-моделями деталей: высоты, вылеты разъёмов, "
     "столкновения с корпусом. Отсюда берут STEP для механического CAD и "
     "картинки для отчёта; трассировка и правила сюда не входят.",
     ["Нет столкновений деталей с корпусом",
      "Высокие детали не мешают сборке",
      "STEP открывается в КОМПАС или SolidWorks"]),
    ("gerbview", "проверка перед фабрикой",
     "Открывает Gerber X2 и сверление Excellon так, как их увидит фабрика: "
     "совмещение слоёв, апертуры, полярность, отверстия. Последняя проверка "
     "перед отправкой, когда правки в проекте уже не помогут.",
     ["Все слои совмещены по контуру платы",
      "Сверление и карта отверстий на месте",
      "В производство не уходит лишний слой"]),
    ("board-setup", "слои и правила",
     "Задаёт физику и правила платы: число слоёв и стек с толщинами и εr, "
     "минимальные зазоры и ширины, переходные отверстия, net classes, маску и "
     "пасту. Отсюда правила попадают в DRC.",
     ["Стек и толщины совпадают с заказом фабрики",
      "Минимумы меди и зазора не ниже возможностей производства",
      "Net classes покрывают силовые и сигнальные цепи"]),
    ("library-tables", "sym-lib-table",
     "Две таблицы связывают короткое имя библиотеки с путём на диске: "
     "fp-lib-table для посадочных мест и sym-lib-table для символов. От них "
     "зависит, найдёт ли проект свои детали на другой машине.",
     ["Все библиотеки проекта разрешаются без ошибок",
      "Пути не ведут на личный диск автора",
      "Имена символов и посадочных мест совпадают"]),
    ("symeditor", "правка символа",
     "Редактор символов библиотеки: контур, выводы с номерами и электрическими "
     "типами, поля. Символ задаёт, что схема знает о детали, но не её "
     "физические размеры; один символ может иметь несколько секций.",
     ["Номера выводов совпадают с datasheet",
      "Поле Footprint ссылается на существующее посадочное место",
      "Обозначение и выводы по ГОСТ 2.710"]),
]

KNIME_ZONES = [
    ("workbench", "workspace",
     "Рабочее пространство KNIME: каталог на диске, где лежат проекты, workflow "
     "и настройки. Workflow хранится каталогом с XML и данными, при передаче "
     "упаковывается в файл .knwf.",
     ["Workspace на рабочем диске, а не в профиле пользователя",
      "Нужные workflow сохранены и открываются",
      "Для передачи собран .knwf"]),
    ("modern-ui", "вкладки 5.x",
     "Интерфейс версии 5.x: каждый workflow открывается во вкладке, слева панель "
     "узлов с поиском, справа описание узла и предпросмотр таблицы. Раскладка "
     "панелей запоминается в workspace.",
     ["Панели на месте: репозиторий, полотно, описание",
      "Поиск находит узел по имени",
      "Предпросмотр таблицы включён"]),
    ("node-repository", "каталог узлов",
     "Каталог всех доступных узлов по назначению: ввод-вывод, преобразование, "
     "аналитика, графики. Описание узла показывает порты и параметры, "
     "расширения добавляют в каталог свои разделы.",
     ["Нужные расширения установлены",
      "Узел находится поиском по имени",
      "Порты в описании совпадают с ожидаемыми"]),
    ("workflow-editor", "поток данных",
     "Полотно потока: узлы, порты и связи между ними. Табличные порты сверху, "
     "порты переменных снизу; данные идут слева направо, узел выполняется, "
     "когда готовы все обязательные входы.",
     ["Нет узлов с красным статусом",
      "Все обязательные входы соединены",
      "Промежуточные таблицы не пустые"]),
    ("csv-reader", "файл в таблицу",
     "Читает текстовый файл с разделителем и превращает его в таблицу. "
     "Разделитель, кодировка и типы колонок задаются в диалоге узла.",
     ["Кодировка и разделитель определены верно",
      "Числа пришли числами, а не строками",
      "Строк столько же, сколько в файле"]),
    ("row-filter", "отбор строк",
     "Оставляет строки по условию на колонку: диапазон, набор значений, "
     "пропуски. Условие задаётся в диалоге узла и сразу видно в предпросмотре.",
     ["Условие ссылается на существующую колонку",
      "После отбора осталось ожидаемое число строк",
      "Пропуски отфильтрованы осознанно"]),
    ("decision-tree-learner", "обучение модели",
     "Обучает решающее дерево на таблице: целевая колонка, признаки, глубина и "
     "критерий разбиения. На выходе модель для предсказателя и отчёт по узлам.",
     ["Целевая колонка — категория, а не число",
      "Признаки не содержат утечки целевой переменной",
      "Глубина дерева не ведёт к переобучению"]),
    ("node-dialog", "настройка узла",
     "Диалог настройки узла: параметры, выбор колонок, типы. Вкладка "
     "предпросмотра показывает результат на срезе данных, Flow Variables "
     "подставляет значение из предыдущего узла.",
     ["Типы колонок совпадают с входной таблицей",
      "Предпросмотр не пустой",
      "Значения из переменных flow применены явно"]),
]


def _cells(product, zones):
    mods = _modules(product)
    out = {}
    for mid, state, what, check in zones:
        m = mods.get(mid, {})
        out["%s:%s" % (product, mid)] = {
            "name": m.get("title") or mid,
            "state": state,
            "what": what,
            "check": list(check),
            "icon": m.get("icon", ""),
            "module": mid,
        }
    return out


def kicad_cells():
    return _cells("kicad", KICAD_ZONES)


def knime_cells():
    return _cells("knime", KNIME_ZONES)


def mock_cells_json():
    """Данные всех зон обоих макетов: ключ -> {name, state, what, check}."""
    merged = {}
    for cells in (kicad_cells(), knime_cells()):
        for cid, c in cells.items():
            merged[cid] = {"name": c["name"], "state": c["state"],
                           "what": c["what"], "check": c["check"]}
    return json.dumps(merged, ensure_ascii=False)


# --------------------------------------------------------------------------
# Поведение
# --------------------------------------------------------------------------

_MOCK_JS = r"""
(function () {
  "use strict";
  var data = window.ATLAS_MOCK_CELLS || {};
  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  Array.prototype.forEach.call(document.querySelectorAll(".mk2-mock"), function (mock) {
    if (mock.getAttribute("data-bound")) return;
    mock.setAttribute("data-bound", "1");
    var side = mock.querySelector(".wb-side");
    if (!side) return;
    var titleEl = side.querySelector(".wb-side-title");
    var bodyEl = side.querySelector(".wb-side-body");
    var closeEl = side.querySelector(".wb-side-close");
    var lastBtn = null;
    // панель — именованный регион, ячейки сообщают состояние и управляют панелью
    side.setAttribute("role", "region");
    if (titleEl) {
      if (!titleEl.id) titleEl.id = (side.id || "wb-side") + "-title";
      side.setAttribute("aria-labelledby", titleEl.id);
    }
    Array.prototype.forEach.call(mock.querySelectorAll(".wb-cell"), function (b) {
      b.setAttribute("aria-expanded", "false");
      if (side.id) b.setAttribute("aria-controls", side.id);
    });
    function syncExpanded(activeId) {
      Array.prototype.forEach.call(mock.querySelectorAll(".wb-cell"), function (b) {
        b.setAttribute("aria-expanded", String(b.getAttribute("data-cell") === activeId));
      });
    }
    function open(cid) {
      var c = data[cid];
      if (!c) return;
      titleEl.textContent = c.name + (c.state ? " · " + c.state : "");
      var checks = (c.check || []).map(function (x) {
        return "<li>" + esc(x) + "</li>";
      }).join("");
      bodyEl.innerHTML = '<p class="small">' + esc(c.what) + "</p>" +
        (checks ? '<div class="small muted" style="margin-top:8px">На что смотреть</div>' +
          '<ul class="clean ok small">' + checks + "</ul>" : "");
      side.hidden = false;
      Array.prototype.forEach.call(mock.querySelectorAll(".wb-cell"), function (b) {
        b.classList.toggle("is-active", b.getAttribute("data-cell") === cid);
      });
      syncExpanded(cid);
      if (closeEl) { try { closeEl.focus(); } catch (e) {} }
    }
    function close() {
      side.hidden = true;
      Array.prototype.forEach.call(mock.querySelectorAll(".wb-cell"), function (b) {
        b.classList.remove("is-active");
      });
      syncExpanded(null);
      if (lastBtn) { try { lastBtn.focus(); } catch (e) {} }
    }
    Array.prototype.forEach.call(mock.querySelectorAll(".wb-cell"), function (btn) {
      btn.addEventListener("click", function () {
        var cid = btn.getAttribute("data-cell");
        lastBtn = btn;
        if (side.hidden || !btn.classList.contains("is-active")) open(cid); else close();
      });
    });
    if (closeEl) closeEl.addEventListener("click", close);
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !side.hidden) close();
    });
  });
})();
"""


def mock_js():
    """JS-инициализатор макетов (обернуть в <script>, один раз на страницу).

    Работает по классу `.mk2-mock`, данные — `window.ATLAS_MOCK_CELLS`
    из `mock_cells_json()`; повторный вызов безвреден.
    """
    return _MOCK_JS


# --------------------------------------------------------------------------
# Разметка
# --------------------------------------------------------------------------

_MK2_STYLE = """<style>
.mk2-mock{display:grid;grid-template-columns:minmax(0,1fr);gap:6px;
 padding:8px;align-items:start;font-size:12px}
.mk2-mock:has(> .wb-side:not([hidden])){grid-template-columns:minmax(0,1fr) 264px}
.mk2-main{min-width:0;display:flex;flex-direction:column;gap:6px}
.mk2-bar{display:flex;align-items:center;gap:9px;flex-wrap:wrap;min-width:0;
 background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:5px 9px}
.mk2-app{font-weight:650;color:var(--text);font-size:11.5px;white-space:nowrap}
.mk2-menu{display:flex;gap:9px;flex-wrap:wrap;min-width:0;
 color:var(--muted);font-size:11px}
.mk2-menu span{white-space:nowrap}
.mk2-tbtn{display:inline-flex;align-items:center;justify-content:center;
 width:26px;height:26px;flex:none;border:1px solid var(--line-soft);
 border-radius:5px;background:var(--panel-2)}
.mk2-ico{width:16px;height:16px;object-fit:contain;flex:none}
.mk2-body{display:grid;grid-template-columns:156px minmax(0,1fr) 152px;
 gap:6px;min-width:0;align-items:start}
.mk2-col{display:flex;flex-direction:column;gap:5px;min-width:0}
.mk2-panel{background:var(--panel);border:1px solid var(--line);border-radius:8px;
 padding:6px 7px;min-width:0}
.mk2-head{font-size:9.5px;text-transform:uppercase;letter-spacing:.07em;
 color:var(--dim);font-weight:600;margin-bottom:4px}
.mk2-tree{list-style:none;margin:0;padding:0;font-size:11px;line-height:1.55;
 color:var(--muted)}
.mk2-tree li{padding-left:9px;overflow-wrap:anywhere}
.mk2-tree li.lvl{padding-left:19px}
.mk2-tree li.sel{color:var(--text)}
.mk2-tree b{color:var(--text);font-weight:500}
.mk2-row{display:flex;justify-content:space-between;gap:6px;font-size:10.5px;
 color:var(--muted);padding:2px 0;border-bottom:1px dashed var(--line-soft);
 overflow-wrap:anywhere;line-height:1.4}
.mk2-row:last-child{border-bottom:0}
.mk2-row b{color:var(--text);font-weight:500;white-space:nowrap}
.mk2-sw{display:inline-block;width:8px;height:8px;border-radius:2px;
 margin-right:5px;vertical-align:baseline}
.mk2-sheet{position:relative;min-height:166px;border:1px solid var(--line-soft);
 border-radius:6px;overflow:hidden;background-color:var(--panel-2);
 background-image:linear-gradient(to right,var(--line-soft) 1px,transparent 1px),
  linear-gradient(to bottom,var(--line-soft) 1px,transparent 1px);
 background-size:13px 13px}
.mk2-part{position:absolute;width:34px;height:22px;border:1.5px solid var(--dim);
 border-radius:3px;background:var(--panel)}
.mk2-part::after{content:"";position:absolute;left:50%;top:-7px;width:1.5px;
 height:6px;background:var(--dim);transform:translateX(-50%)}
.mk2-part.ic{width:26px;height:26px;border-radius:2px}
.mk2-wire{position:absolute;height:1.5px;background:var(--accent);opacity:.8}
.mk2-dot{position:absolute;width:5px;height:5px;border-radius:50%;
 background:var(--accent)}
.mk2-status{font-size:10.5px;color:var(--muted);padding:4px 2px 0;
 overflow-wrap:anywhere;line-height:1.45}
.mk2-tabs{display:flex;flex-wrap:wrap;gap:4px;min-width:0}
.mk2-mock .wb-cell.mk2-tab{width:auto;flex-direction:column;align-items:flex-start;
 gap:0;padding:3px 8px;border-left-width:1px;font-size:11px;line-height:1.3}
.mk2-tab .wb-cell-state{font-size:9px}
.mk2-mock .wb-cell.mk2-tb{width:auto;flex-direction:row;gap:5px;padding:4px 8px;
 align-items:center;flex:none}
.mk2-mock .wb-cell.mk2-chip{width:auto;gap:5px;padding:2px 8px;font-size:11px;
 border-left-width:1px;border-radius:999px}
.mk2-mock .wb-cell{flex-wrap:wrap;gap:4px}
.mk2-mock .wb-cell:focus,
.mk2-mock .wb-cell:focus-visible{background:var(--accent-soft);
 border-left-color:var(--accent);outline:var(--focus-w) solid var(--accent);
 outline-offset:-2px}
.mk2-mock .wb-cell > span{min-width:0}
.mk2-mock .wb-cell-name{min-width:0;overflow-wrap:anywhere}
.mk2-flow{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr)
 auto minmax(0,1fr);align-items:center;gap:8px;padding:12px 4px;min-height:104px;
 min-width:0}
.mk2-mock .wb-cell.mk2-node{width:auto;flex-direction:column;align-items:flex-start;
 gap:2px;padding:6px 8px;font-size:11px;border-left-width:3px}
.mk2-node .wb-cell-name{display:block;line-height:1.25}
.mk2-node .wb-cell-state{font-size:9.5px;white-space:normal}
.mk2-link{flex:none;width:14px;height:2px;background:var(--dim);position:relative}
.mk2-link::after{content:"";position:absolute;right:0;top:-3px;
 border:4px solid transparent;border-left-color:var(--dim)}
.mk2-console{background:var(--panel-2);border:1px solid var(--line-soft);
 border-radius:6px;padding:4px 7px;font-family:var(--mono);font-size:10px;
 color:var(--muted);line-height:1.5;overflow-wrap:anywhere}
.mk2-search{border:1px solid var(--line-soft);border-radius:5px;padding:2px 6px;
 font-size:10.5px;color:var(--dim);margin-bottom:5px;overflow-wrap:anywhere}
@media (max-width:1040px){
 .mk2-body{grid-template-columns:minmax(0,1fr)}
}
@media (max-width:760px){
 .mk2-mock:has(> .wb-side:not([hidden])){grid-template-columns:minmax(0,1fr)}
}
</style>"""


def _img(path, base, icons_ok, esc, size=16, cls="mk2-ico"):
    if not path:
        return ""
    if icons_ok is not None:
        try:
            if not icons_ok(path):
                return ""
        except Exception:
            return ""
    return ('<img class="%s" src="%sassets/icons/%s" width="%d" height="%d" alt=""'
            ' loading="lazy">' % (cls, esc(base), esc(path), size, size))


def _btn(esc, cid, name, state, icon="", cls="", title=None):
    tip = ' title="%s"' % esc(title) if title else ""
    return ('<button class="wb-cell %s" data-cell="%s" type="button"%s>'
            '%s<span class="wb-cell-name">%s</span>'
            '<span class="wb-cell-state">%s</span></button>'
            % (cls, esc(cid), tip, icon, esc(name), esc(state)))


def _side(esc, pid):
    return ('<aside class="wb-side" id="%s-side" hidden>'
            '<div class="wb-side-title"></div><div class="wb-side-body"></div>'
            '<button class="icon-btn wb-side-close" type="button" '
            'aria-label="Закрыть">×</button></aside>' % pid)


def _ribbon_icons(product, app_id, labels):
    """Иконки кнопок ленты по подписям: {label: icon}."""
    path = os.path.join(DATA, "ribbon", "%s.json" % product)
    out = {}
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        return out
    app = (doc.get("apps") or {}).get(app_id) or {}
    for tab in app.get("tabs", []):
        for group in tab.get("groups", []):
            for b in group.get("buttons", []):
                lab = b.get("label")
                if lab in labels and b.get("icon") and lab not in out:
                    out[lab] = b["icon"]
    return out


def _ribbon_tabs(product, app_id):
    path = os.path.join(DATA, "ribbon", "%s.json" % product)
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        return []
    app = (doc.get("apps") or {}).get(app_id) or {}
    return [t.get("name") for t in app.get("tabs", []) if t.get("name")]


# --------------------------------------------------------------------------
# KiCad
# --------------------------------------------------------------------------

_KICAD_TOOLBAR = ("Undo", "Zoom Fit in Page", "Place Symbol", "Draw Wires",
                  "Electrical Rules Checker", "Update PCB from Schematic")
_KICAD_MENU = ("File", "Edit", "View", "Place", "Route", "Inspect", "Tools", "Help")
_LAYERS = (("F.Cu", "#c8543a", "35 мкм"), ("B.Cu", "#4c78c8", "35 мкм"),
           ("F.SilkS", "#d0c04a", "шелк"), ("F.Mask", "#8a8a8a", "маска"),
           ("Edge.Cuts", "#b8b8b8", "контур"))


def kicad_mock_html(esc, icons_ok=None, base=""):
    cells = kicad_cells()

    def b(mid, cls=""):
        c = cells["kicad:" + mid]
        icon = _img(c["icon"], base, icons_ok, esc, 15)
        return _btn(esc, "kicad:" + mid, c["name"], c["state"], icon, cls)

    ribbon = _ribbon_icons("kicad", "kicad-sch", _KICAD_TOOLBAR)
    tools = []
    for lab in _KICAD_TOOLBAR:
        if lab in ribbon:
            tools.append('<span class="mk2-tbtn" title="%s">%s</span>'
                         % (esc(lab), _img(ribbon[lab], base, icons_ok, esc, 16,
                                           "mk2-ico")))
    tabs = [b("eeschema", "mk2-tab"), b("pcbnew", "mk2-tab"),
            b("3dviewer", "mk2-tab"), b("gerbview", "mk2-tab")]
    layers = "".join(
        '<div class="mk2-row"><span><span class="mk2-sw" style="background:%s">'
        '</span>%s</span><b>%s</b></div>' % (col, esc(name), esc(thick))
        for name, col, thick in _LAYERS)
    menu = "".join("<span>%s</span>" % esc(x) for x in _KICAD_MENU)
    tb_sym = b("symeditor", "mk2-tb")
    tools_html = "".join(tools)
    tabs_html = "".join(tabs)
    pm = b("project-manager")
    lt = b("library-tables")
    bs = b("board-setup")

    return f"""<p class="small muted mk-note">Схема окна KiCad, не снимок экрана: подписи и числа условные.</p>
<div class="wb-mock mk2-mock mk2-kicad" id="kicad-mock" role="group" aria-label="Макет окна KiCad">
{_MK2_STYLE}
<div class="mk2-main">
 <div class="mk2-bar"><span class="mk2-app">KiCad 9.0.3</span>{MOCK_BADGE}
  <span class="mk2-menu" role="group" aria-label="Строка меню, макет">{menu}</span></div>
 <div class="mk2-bar" role="group" aria-label="Панель инструментов, макет">{tb_sym}{tools_html}</div>
 <div class="mk2-body">
  <div class="mk2-col">
   {pm}
   <div class="mk2-panel" role="group" aria-label="Дерево проекта, макет"><div class="mk2-head">Проект</div>
    <ul class="mk2-tree">
     <li><b>robot-arm.kicad_pro</b></li>
     <li class="lvl">robot-arm.kicad_sch</li>
     <li class="lvl">robot-arm.kicad_pcb</li>
     <li class="lvl">sym-lib-table</li>
     <li class="lvl">fp-lib-table</li>
     <li class="lvl">production/</li>
    </ul></div>
   {lt}
  </div>
  <div class="mk2-col">
   <div class="mk2-tabs" role="group" aria-label="Вкладки редакторов, макет">{tabs_html}</div>
   <div class="mk2-panel" role="group" aria-label="Холст, макет">
    <div class="mk2-head">Холст: схема или плата · A3</div>
    <div class="mk2-sheet" role="img" aria-label="Лист схемы (макет): символы, цепи и шина">
     <span class="mk2-part" style="left:12%;top:24%"></span>
     <span class="mk2-wire" style="left:24%;top:34%;width:22%"></span>
     <span class="mk2-part ic" style="left:46%;top:28%"></span>
     <span class="mk2-dot" style="left:26%;top:33%"></span>
     <span class="mk2-wire" style="left:58%;top:38%;width:18%"></span>
     <span class="mk2-part" style="left:76%;top:28%"></span>
     <span class="mk2-part" style="left:12%;top:62%"></span>
     <span class="mk2-wire" style="left:24%;top:72%;width:26%"></span>
     <span class="mk2-dot" style="left:50%;top:71%"></span>
     <span class="mk2-wire" style="left:50%;top:61%;width:1.5px;height:11%"></span>
    </div>
    <div class="mk2-status" role="group" aria-label="Строка состояния, макет">ERC пройден · DRC пройден · netlist выгружен в плату</div>
   </div>
  </div>
  <div class="mk2-col">
   {bs}
   <div class="mk2-panel" role="group" aria-label="Слои и стек, макет"><div class="mk2-head">Слои и стек</div>
    {layers}
    <div class="mk2-row"><span>FR-4</span><b>1,6 мм</b></div>
    <div class="mk2-row"><span>Слоёв</span><b>2</b></div>
   </div>
  </div>
 </div>
</div>
{_side(esc, "kicad")}
</div>"""


# --------------------------------------------------------------------------
# KNIME
# --------------------------------------------------------------------------

_KNIME_TREE = (("Ввод-вывод", ("CSV Reader", "Excel Reader")),
               ("Преобразование", ("Row Filter", "Column Filter", "Joiner")),
               ("Аналитика", ("Decision Tree Learner", "k-Means")),
               ("Графики", ("Scatter Plot", "Bar Chart")))
_KNIME_DIALOG = (("Целевая колонка", "quality"), ("Критерий", "Gini"),
                 ("Глубина", "5"), ("Мин. в листе", "2 %"),
                 ("Предпросмотр", "на срезе"))


def knime_mock_html(esc, icons_ok=None, base=""):
    cells = knime_cells()

    def b(mid, cls=""):
        c = cells["knime:" + mid]
        icon = _img(c["icon"], base, icons_ok, esc, 15)
        return _btn(esc, "knime:" + mid, c["name"], c["state"], icon, cls)

    def node(mid):
        c = cells["knime:" + mid]
        icon = _img(c["icon"], base, icons_ok, esc, 18)
        return _btn(esc, "knime:" + mid, c["name"], c["state"], icon,
                    "mk2-node", title=c["what"])

    tree = []
    for group, items in _KNIME_TREE:
        tree.append('<li><b>%s</b></li>' % esc(group))
        for it in items:
            tree.append('<li class="lvl">%s</li>' % esc(it))
    tree = "".join(tree)
    flow = node("csv-reader") + '<span class="mk2-link"></span>' + \
        node("row-filter") + '<span class="mk2-link"></span>' + \
        node("decision-tree-learner")
    dialog = "".join('<div class="mk2-row"><span>%s</span><b>%s</b></div>'
                     % (esc(k), esc(v)) for k, v in _KNIME_DIALOG)
    tabs = _ribbon_tabs("knime", "knime")[1:7]
    tabs_html = "".join('<span class="mk2-tbtn" style="width:auto;padding:0 8px;'
                        'font-size:10.5px;color:var(--muted)">%s</span>' % esc(t)
                        for t in tabs)
    chip_wb = b("workbench", "mk2-chip")
    chip_ui = b("modern-ui", "mk2-chip")
    repo = b("node-repository")
    wf = b("workflow-editor")
    nd = b("node-dialog")

    return f"""<p class="small muted mk-note">Схема окна KNIME, не снимок экрана: подписи и числа условные.</p>
<div class="wb-mock mk2-mock mk2-knime" id="knime-mock" role="group" aria-label="Макет окна KNIME">
{_MK2_STYLE}
<div class="mk2-main">
 <div class="mk2-bar"><span class="mk2-app">KNIME Analytics Platform 5.12.1</span>{MOCK_BADGE}
  {chip_wb}{chip_ui}</div>
 <div class="mk2-bar"><span class="mk2-menu" role="group" aria-label="Строка вкладок, макет">{tabs_html}</span></div>
 <div class="mk2-body">
  <div class="mk2-col">
   {repo}
   <div class="mk2-panel" role="group" aria-label="Репозиторий узлов, макет"><div class="mk2-head">Узлы</div>
    <div class="mk2-search">Поиск узла…</div>
    <ul class="mk2-tree">{tree}</ul></div>
  </div>
  <div class="mk2-col">
   {wf}
   <div class="mk2-panel" role="group" aria-label="Поток данных, макет">
    <div class="mk2-head">Поток · sensors.csv</div>
    <div class="mk2-flow">{flow}</div>
   </div>
   <div class="mk2-console" role="group" aria-label="Консоль сообщений, макет">INFO · поток выполнен без ошибок<br>
    WARN · в колонке Torque есть пропуски<br>
    INFO · модель обучена, листьев 12</div>
  </div>
  <div class="mk2-col">
   {nd}
   <div class="mk2-panel" role="group" aria-label="Параметры узла, макет"><div class="mk2-head">Параметры узла</div>{dialog}</div>
  </div>
 </div>
</div>
{_side(esc, "knime")}
</div>"""
