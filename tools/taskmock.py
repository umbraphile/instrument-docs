"""Блок «Решение задачи в окне программы»: макет окна + проигрыватель шагов.

Один блок заменяет пару «гайд шагов + лента кнопок» на странице модуля.

Что собирается:
  * окно приложения: все вкладки ленты, группы и кнопки выбранной вкладки,
    дерево модели, схема вьюпорта, панель Details с полями/списком/таблицей,
    строка состояния;
  * рейл: прогресс, список шагов, текущий шаг (что нажать, что вписать,
    что должно появиться, признак ошибки), кнопки Назад/Далее;
  * разбор типичных ошибок: симптом → причина → правка.

Данные:
  * авторский сценарий — data/scenarios/<product>/<module>.json;
  * иначе автосценарий из data/guide-steps/<product>/<module>.json,
    лента — data/ribbon/<product>.json (приложение модуля из R2 COVERAGE.json),
    дерево — шаблон приложения из COVERAGE.json.

CSS и JS лежат отдельно: site/assets/taskmock.css и site/assets/taskmock.js.
В этом файле нет ни одной строки CSS или JS-поведения.
"""
from __future__ import annotations

import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SITE = os.environ.get("ATLAS_SITE") or os.path.join(ROOT, "site")

AUTHORED = ("static-structural", "transient-structural")

_cache: dict = {}


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def load_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _cached(key, loader):
    if key not in _cache:
        _cache[key] = loader()
    return _cache[key]


def ribbon(product):
    def load():
        return load_json(os.path.join(DATA, "ribbon", f"{product}.json"), {}) or {}
    return _cached(f"ribbon:{product}", load)


def coverage():
    def load():
        data = load_json(os.path.join(ROOT, "out", "night1207b", "r2", "COVERAGE.json"), {}) or {}
        mods = data.get("modules") or []
        if isinstance(mods, list):
            by = {(m.get("product"), m.get("id")): m for m in mods}
        else:
            by = {}
        apps = {}
        for a in data.get("apps") or []:
            apps[(a.get("product"), a.get("app"))] = a
        return {"modules": by, "apps": apps}
    return _cached("coverage", load)


def scenario(product, module_id):
    path = os.path.join(DATA, "scenarios", product, f"{module_id}.json")
    return load_json(path)


OVERLAYS_PATH = os.path.join(DATA, "scenarios", "ansys", "_overlays.json")

# Приложение -> тип сцены. mechanical уточняется классом модуля.
SCENE_BY_APP = {
    "mechanical": "plate", "acp": "composite", "autodyn": "explicit",
    "cfd-post": "flow", "cfx": "flow", "designmodeler": "geometry",
    "designxplorer": "chart", "discovery": "geometry", "electronics": "pcb",
    "ensight": "flow", "fluent": "flow", "icem": "mesh", "icepak": "thermal",
    "lsdyna": "explicit", "optics": "optics", "polyflow": "flow",
    "sherlock": "pcb", "spaceclaim": "geometry", "turbo": "turbo",
    "viewer": "geometry", "workbench": "workbench",
}
CLASS_SCENE = {
    "structural": "plate", "thermal": "thermal", "modal": "modal",
    "explicit": "explicit", "hydro": "flow", "em": "circuit",
    "optimization": "chart", "mesh": "mesh", "apdl": "dialog",
}


def overlays():
    def load():
        return load_json(OVERLAYS_PATH, {}) or {}
    return _cached("overlays", load)


def mech_class(module_id, title=""):
    """Класс механического модуля: сначала таблица, затем ключевые слова."""
    ov = overlays()
    cls = (ov.get("modules") or {}).get(module_id)
    if cls:
        return cls
    low = f"{module_id} {title}".lower()
    rules = [
        (("thermal", "тепл", "heat", "electric"), "thermal"),
        (("modal", "acoustic", "акуст", "vibration"), "modal"),
        (("explicit", "rigid", "motion", "additive", "impact"), "explicit"),
        (("aqwa", "hydro", "offshore"), "hydro"),
        (("magnet", "electric", "emag"), "em"),
        (("optimi", "optis"), "optimization"),
        (("mesh", "external-data"), "mesh"),
        (("apdl",), "apdl"),
    ]
    for keys, cls_name in rules:
        if any(k in low for k in keys):
            return cls_name
    return "structural"


def module_doc(product, module_id):
    """Карточка модуля из data/<product>/*.json (inputs/outputs, пример)."""
    def load():
        base = os.path.join(DATA, product)
        if not os.path.isdir(base):
            return {}
        for name in sorted(os.listdir(base)):
            if not name.endswith(".json"):
                continue
            doc = load_json(os.path.join(base, name), {}) or {}
            for item in doc.get("modules") or []:
                if item.get("id") == module_id:
                    return item
        return {}
    return _cached(f"module-doc:{product}:{module_id}", load)


def scene_kind(product, app, module_id, title=""):
    if product == "kicad":
        return (coverage()["apps"].get((product, app)) or {}).get("kind", "pcb")
    if product == "knime":
        return "knime"
    if app == "mechanical":
        return CLASS_SCENE.get(mech_class(module_id, title), "plate")
    return SCENE_BY_APP.get(app, "plate")


def app_overlays():
    def load():
        return load_json(os.path.join(DATA, "scenarios", "ansys", "_app-overlays.json"), {}) or {}
    return _cached("app-overlays", load)


def overlay_for(product, module_id, app, title=""):
    if product != "ansys":
        return None
    if app == "mechanical":
        ov = overlays()
        cls = mech_class(module_id, title)
        data = (ov.get("classes") or {}).get(cls)
    else:
        alias = {"discovery": "geometry", "spaceclaim": "geometry", "viewer": "geometry",
                 "ensight": "cfd-post", "polyflow": "cfd-post", "lsdyna": "autodyn",
                 "sherlock": "electronics", "icem": "geometry",
                 "designmodeler": "geometry"}.get(app, app)
        data = (app_overlays().get("apps") or {}).get(alias)
        cls = alias
    if not data:
        return None
    return cls, data


def icon_ok(ref):
    """Иконка считается найденной только если это файл. os.path.exists пускает
    каталог: ссылка вида «kicad/» давала битую картинку в заголовке окна
    (замер 10.12: 4 страницы KiCad)."""
    if not ref or str(ref).endswith(("/", "\\")):
        return False
    return os.path.isfile(os.path.join(SITE, "assets", "icons", ref))


def icon_html(ref, size, base, label=""):
    if icon_ok(ref):
        return (f'<img src="{base}assets/icons/{esc(ref)}" width="{size}" height="{size}" '
                f'alt="" loading="lazy">')
    letter = esc((label or "?")[:1].upper())
    return f'<span class="tm-glyph" aria-hidden="true">{letter}</span>'


# ---------------------------------------------------------------- лента окна

def _app_tabs(product, app):
    data = ribbon(product).get("apps") or {}
    app_data = data.get(app) or {}
    return app_data.get("tabs") or []


def _label_index(tabs):
    """label -> [(tab, group), ...] в порядке ленты."""
    index = {}
    for tab in tabs:
        for group in tab.get("groups") or []:
            for button in group.get("buttons") or []:
                index.setdefault(button.get("label", ""), []).append(
                    (tab.get("name", ""), group.get("name", "")))
    return index


def _button_tab(tabs, label, preferred_tab=""):
    hits = _label_index(tabs).get(label) or []
    if not hits:
        return None
    if preferred_tab:
        for tab, group in hits:
            if tab == preferred_tab:
                return tab, group
    return hits[0]


def ribbon_html(product, tabs, active_tab, base, icons_ok=None):
    if not tabs:
        return ('<div class="tm-pane active" data-pane="" role="tabpanel">'
                '<p class="tm-empty">Лента приложения не описана.</p></div>')
    parts = []
    for tab in tabs:
        name = tab.get("name", "")
        active = " active" if name == active_tab else ""
        hidden = "" if name == active_tab else " hidden"
        groups = []
        for group in tab.get("groups") or []:
            buttons = []
            for button in group.get("buttons") or []:
                label = button.get("label", "")
                what = (button.get("what") or "").strip()
                ref = button.get("icon") or ""
                if icons_ok is not None and ref and not icons_ok(ref):
                    ref = ""
                buttons.append(
                    f'<button type="button" class="tm-cmd" data-control="{esc(label)}" '
                    f'data-tab="{esc(name)}" data-group="{esc(group.get("name", ""))}" '
                    f'title="{esc(what or label)}" aria-pressed="false">'
                    f'{icon_html(ref, 20, base, label)}<span>{esc(label)}</span></button>')
            groups.append(
                f'<div class="tm-group"><div class="tm-group-items">{"".join(buttons)}</div>'
                f'<div class="tm-group-label">{esc(group.get("name", ""))}</div></div>')
        parts.append(
            f'<div class="tm-pane{active}" data-pane="{esc(name)}" role="tabpanel"{hidden} '
            f'aria-label="{esc(name)}">{"".join(groups)}</div>')
    return "".join(parts)


def tabs_html(tabs, active_tab):
    out = []
    for tab in tabs:
        name = tab.get("name", "")
        on = name == active_tab
        out.append(
            f'<button type="button" class="tm-tab{" active" if on else ""}" role="tab" '
            f'data-tab="{esc(name)}" aria-selected="{"true" if on else "false"}" '
            f'tabindex="{0 if on else -1}">{esc(name)}</button>')
    return "".join(out)


# ------------------------------------------------------------------- дерево

def _slug(text, used):
    base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "node"
    name = base
    i = 2
    while name in used:
        name = f"{base}-{i}"
        i += 1
    used.add(name)
    return name


def tree_from_template(lines):
    """Шаблон приложения R2 -> дерево узлов.

    Строка «Tree: Model -> Geometry, Mesh» даёт узел Model с детьми;
    отступ в два пробела задаёт вложенность; строки Ribbon:/Viewport: и т. п.
    остаются подписью панели, а не узлами.
    """
    used: set = set()
    roots: list = []
    stack: list = [(-1, roots)]
    for raw in lines or []:
        line = (raw or "").strip()
        if not line or re.match(r"^(Ribbon|Viewport|Canvas|Graphics|3D|Properties|Console|"
                                r"Table|Charts|Results|Reports|Sketching|Animation|"
                                r"ЛЕГЕНДА|Легенда|Attribute|Display|Message|Keyword|"
                                r"Task Page|Решение|Окно|Результат)", line):
            continue
        depth = (len(raw) - len(raw.lstrip(" "))) // 2
        if line.startswith("Tree:"):
            line = line[5:].strip()
        if ":" in line and "->" not in line:
            line = line.split(":", 1)[1].strip()
        while stack and stack[-1][0] >= depth:
            stack.pop()
        parent = stack[-1][1] if stack else roots
        if "->" in line:
            head, tail = line.split("->", 1)
            head = head.strip()
            node = {"id": _slug(head, used), "name": head, "children": []}
            parent.append(node)
            stack.append((depth, node["children"]))
            for part in tail.split(","):
                part = part.strip()
                if part:
                    node["children"].append(
                        {"id": _slug(part, used), "name": part, "children": []})
        else:
            node = {"id": _slug(line, used), "name": line, "children": []}
            parent.append(node)
            stack.append((depth, node["children"]))
    return [n for n in roots if n]


def normalise_tree(nodes):
    """Убирает пустые children и приводит id к строкам."""
    out = []
    for node in nodes or []:
        item = {"id": str(node.get("id") or _slug(node.get("name", "node"), set())),
                "name": node.get("name", "")}
        kids = normalise_tree(node.get("children") or [])
        if kids:
            item["children"] = kids
        out.append(item)
    return out


def tree_html(nodes, node_class=""):
    items = []
    for node in nodes:
        kids = node.get("children") or []
        inner = esc(node.get("name", ""))
        if kids:
            inner += f'<span class="tm-twisty" aria-hidden="true">▾</span>'
        body = f'<span class="tm-node-name">{inner}</span>'
        child_html = f'<ul role="group">{tree_html(kids)}</ul>' if kids else ""
        items.append(
            f'<li class="tm-node" role="treeitem" data-node="{esc(node["id"])}" '
            f'aria-label="{esc(node.get("name", ""))}" aria-selected="false">'
            f'{body}{child_html}</li>')
    return "".join(items)


def flatten_tree(nodes, depth=0):
    out = []
    for node in nodes or []:
        out.append((node, depth))
        out.extend(flatten_tree(node.get("children") or [], depth + 1))
    return out


# -------------------------------------------------------------------- граф

def graph_html(graph, marker_field, base, marker_value=""):
    pts = [(float(p[0]), float(p[1])) for p in graph.get("points") or []]
    xmax = max([p[0] for p in pts] + [1.0])
    ymax = max([p[1] for p in pts] + [1.0])
    x0, x1, y0, y1 = 40, 306, 12, 112
    def sx(v):
        return x0 + (v / xmax) * (x1 - x0)
    def sy(v):
        return y1 - (v / ymax) * (y1 - y0)
    poly = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in pts)
    grid = []
    for i in range(2):
        gx = x0 + (x1 - x0) * i / 2
        grid.append(f'<line class="tm-grid" x1="{gx:.1f}" y1="{y0}" x2="{gx:.1f}" y2="{y1}"/>')
    ticks = []
    for i in range(3):
        val = xmax * i / 2
        gx = x0 + (x1 - x0) * i / 2
        ticks.append(f'<text class="tm-tick" x="{gx:.1f}" y="{y1 + 12}" text-anchor="middle">'
                     f'{val:g}</text>')
    marker_x = sx(xmax)
    anchor = "start" if marker_x < (x0 + x1) / 2 else "end"
    dx = 4 if anchor == "start" else -4
    return f"""<div class="tm-graph" data-graph data-marker-field="{esc(marker_field)}"
 data-xmax="{xmax:g}" data-ymax="{ymax:g}">
 <div class="tm-graph-cap">{esc(graph.get("title", ""))}
  <span class="tm-graph-now">конец расчёта: <b data-marker-label>{esc(marker_value or "—")} с</b></span></div>
 <svg class="tm-svg" viewBox="0 0 320 128" role="img"
  aria-label="График {esc(graph.get("title", ""))}: {esc(graph.get("y", ""))} от {esc(graph.get("x", ""))}">
  <rect class="tm-plot" x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}"/>
  {''.join(grid)}
  <line class="tm-axis" x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}"/>
  <line class="tm-axis" x1="{x0}" y1="{y0}" x2="{x0}" y2="{y1}"/>
  <polyline class="tm-load" points="{poly}"/>
  <rect class="tm-beyond" x="{marker_x:.1f}" y="{y0}" width="{max(0.0, x1 - marker_x):.1f}"
   height="{y1 - y0}"/>
  <g class="tm-marker">
   <line x1="{marker_x:.1f}" y1="{y0}" x2="{marker_x:.1f}" y2="{y1}"/>
  </g>
  {''.join(ticks)}
 </svg>
 <div class="tm-graph-axis">{esc(graph.get("x", ""))} · {esc(graph.get("y", ""))}</div>
 <div class="tm-graph-legend">Серая зона — время за концом расчёта: строки таблицы там
  помечаются N/A и расчёт не продлевают.</div>
</div>"""


# ------------------------------------------------------------------ Details

def field_html(field, base, pid=""):
    fid = field.get("id", "")
    # id в разметке включает панель: одинаковые имена полей в разных Details
    # (например, Define By у Force и у Analysis Settings) не должны совпадать.
    dom_id = f"tm-f-{pid}-{fid}" if pid else f"tm-f-{fid}"
    label = field.get("label", "")
    unit = field.get("unit", "")
    value = str(field.get("value", ""))
    expect = str(field.get("expect", ""))
    hint = field.get("hint", "")
    ftype = field.get("type", "text")
    if ftype == "select":
        options = field.get("options") or []
        if value and value not in options:
            options = [value] + list(options)
        opts = "".join(
            f'<option value="{esc(o)}"{" selected" if o == value else ""}>{esc(o)}</option>'
            for o in options)
        control = (f'<select data-field="{esc(fid)}" data-expect="{esc(expect)}" '
                   f'id="{dom_id}">{opts}</select>')
    elif ftype in ("text", "readonly"):
        # readonly-поле остаётся полем с рамкой, а не абзацем текста:
        # значение видно как значение, курсор не ставится.
        ro = ' readonly aria-readonly="true"' if field.get("readonly") or ftype == "readonly" else ""
        control = (f'<input type="text" class="tm-text{" tm-readonly" if ro else ""}" '
                   f'data-field="{esc(fid)}" data-expect="{esc(expect)}" '
                   f'id="{dom_id}" value="{esc(value)}"{ro}>')
    else:
        step = field.get("step", "any")
        control = (f'<input type="number" inputmode="decimal" step="{esc(step)}" '
                   f'data-field="{esc(fid)}" data-expect="{esc(expect)}" '
                   f'id="{dom_id}" value="{esc(value)}">')
    needs = f' data-needs-steps="{esc(field["needs_steps"])}"' if field.get("needs_steps") else ""
    wide = ftype in ("text", "readonly") or bool(field.get("wide"))
    return f"""<div class="tm-row{' tm-row-wide' if wide else ''}" data-row="{esc(fid)}"{needs}>
 <label for="{dom_id}">{esc(label)}</label>
 <div class="tm-input">{control}<span class="tm-unit">{esc(unit)}</span></div>
 <div class="tm-msg" aria-live="polite"></div>
 <div class="tm-hint">{esc(hint)}</div>
</div>"""


def table_html(table, base):
    cols = table.get("cols") or []
    head = "".join(f"<th scope=\"col\">{esc(c)}</th>" for c in cols)
    rows = []
    for i, row in enumerate(table.get("rows") or []):
        cells = "".join(f"<td>{esc(c)}</td>" for c in row)
        rows.append(f'<tr data-field="tabular_row_{i}" data-row-index="{i}">{cells}</tr>')
    return f"""<div class="tm-table-wrap" tabindex="0" role="region" aria-label="Таблица данных">
 <div class="tm-table-cap">{esc(table.get("title", "Tabular Data"))}</div>
 <table class="tm-table"><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>
</div>"""


def panel_html(pid, panel, active, base):
    fields = "".join(field_html(f, base, pid) for f in panel.get("fields") or [])
    graph = ""
    marker = panel.get("graph_marker") or ""
    marker_value = ""
    for f in panel.get("fields") or []:
        if f.get("id") == marker:
            marker_value = str(f.get("value", ""))
    if panel.get("graph"):
        graph = graph_html(panel["graph"], marker, base, marker_value)
    table = table_html(panel["table"], base) if panel.get("table") else ""
    lists = ""
    for lst in panel.get("lists") or []:
        items = "".join(f"<li>{esc(x)}</li>" for x in lst.get("items") or [])
        lists += (f'<div class="tm-list"><div class="tm-list-cap">{esc(lst.get("title", ""))}</div>'
                  f'<ul>{items}</ul></div>')
    note = f'<p class="tm-note">{esc(panel["note"])}</p>' if panel.get("note") else ""
    # Дисклеймер о условности макета — мелким hint под заголовком, а не первым
    # абзацем панели: тело Details должно показывать поля, а не оговорку.
    disclaimer = (f'<p class="tm-disclaimer">{esc(panel["disclaimer"])}</p>'
                  if panel.get("disclaimer") else "")
    return f"""<div class="tm-panel{' active' if active else ''}" data-panel="{esc(pid)}"
 data-panel-node="{esc(panel.get('node', ''))}" role="group"
 aria-label="{esc(panel.get('title', ''))}"{' hidden' if not active else ''}>
 <div class="tm-panel-title">{esc(panel.get("title", ""))}</div>
 {disclaimer}
 {note}
 <div class="tm-rows">{fields}</div>
 {table}
 {lists}
 {graph}
</div>"""


def auto_panel_html(first, base, command_label="Команда ленты", panel_label="Details"):
    return f"""<div class="tm-panel active" data-panel="auto" data-auto role="group"
 aria-label="{esc(panel_label)} выбранного объекта">
 <div class="tm-panel-title" data-auto-title>{esc(panel_label)} of «{esc(first.get("object", ""))}»</div>
 <div class="tm-auto-grid">
  <div class="tm-auto-row"><span>Объект</span><b data-auto-object>{esc(first.get("object", ""))}</b></div>
  <div class="tm-auto-row"><span>{esc(command_label)}</span><b data-auto-command>{esc(first.get("command", "—"))}</b></div>
  <div class="tm-auto-row"><span>Вход</span><b data-auto-input>{esc(first.get("input", "—"))}</b></div>
  <div class="tm-auto-row"><span>Что должно появиться</span><b data-auto-result>{esc(first.get("result", "—"))}</b></div>
 </div>
 <p class="tm-note" data-auto-tip>{esc(first.get("tip", ""))}</p>
 <p class="tm-note">Поля Details в этом сценарии не разбираются: шаги взяты из карточки модуля,
  поэтому панель показывает объект, команду и ожидаемый итог шага.</p>
</div>"""


# --------------------------------------------------------------- вьюпорт

def workbench_cells():
    def load():
        doc = load_json(os.path.join(DATA, "workbench-cells.json"), {}) or {}
        cells = doc.get("cells") or {}
        order = cells.get("_order") or []
        return [(cells.get(k, {}).get("name", k), cells.get(k, {}).get("state", "")) for k in order]
    return _cached("workbench-cells", load)


def toolbox_systems():
    def load():
        doc = load_json(os.path.join(DATA, "toolbox-map.json"), {}) or {}
        return len(doc.get("systems") or {})
    return _cached("toolbox-systems", load)


# Шкала поля результата: настоящий Fluent/Mechanical показывает легенду у поля
# (min/max, единицы, градиент). Без неё поле читается как схема, а не как результат
# (замечание vision по снимку Fluent, 11.12). Числа условные — как и весь макет.
FIELD_SCALE = {
    "stress": ("0.2", "320", "МПа", "σэкв"),
    "thermal": ("22", "120", "°C", "T"),
    "flow": ("0", "12", "м/с", "|v|"),
    "mesh": ("0", "1", "", "Skewness"),
    "modal": ("0", "2.4", "мм", "|u|"),
    "explicit": ("0", "8", "мм", "|u|"),
    "circuit": ("0", "4", "А/мм²", "J"),
    "turbo": ("0.2", "1.6", "M", "M"),
    "optics": ("0", "1200", "Вт/м²", "E"),
}


def viewport_html(kind, base):
    tag = "макет: геометрия и числа условные"
    field_label = ("Equivalent (von-Mises) Stress · σэкв, МПа — эквивалентное "
                   "напряжение по Мизесу")
    triad = ('<g class="tm-triad" aria-hidden="true">'
             '<path d="M292 122 H312 M292 122 V102 M292 122 L280 130"/>'
             '<text x="315" y="124">X</text><text x="290" y="99">Y</text>'
             '<text x="275" y="136">Z</text></g>')
    if kind == "pcb":
        tag = "макет: плата и слои условные"
        field_label = "Макет графического окна: слой и контур условные"
        triad = ""
    elif kind == "sch":
        tag = "макет: лист схемы условный"
        field_label = "Макет листа схемы: связи условные"
        triad = ""
    elif kind == "knime":
        tag = "макет: поток узлов условный"
        field_label = "Макет потока узлов: связи условные"
        triad = ""
    elif kind == "dialog":
        tag = "макет: окно без графической сцены"
        field_label = "Макет диалога: поля и таблицы условные"
        triad = ""
    elif kind == "thermal":
        tag = "макет: температурное поле условное"
        field_label = "Temperature · T, °C — температура по объёму"
        triad = ""
    elif kind == "modal":
        tag = "макет: форма колебаний условная"
        field_label = "Total Deformation · |u|, мм — форма на частоте"
        triad = ""
    elif kind == "flow":
        tag = "макет: линии тока условные"
        field_label = "Velocity Magnitude · |v|, м/с — скорость потока"
        triad = ""
    elif kind == "circuit":
        tag = "макет: электрическая схема условная"
        field_label = "Current Density · J, А/мм² — плотность тока"
        triad = ""
    elif kind == "turbo":
        tag = "макет: решётка лопаток условная"
        field_label = "Relative Mach Number · M — число Маха в канале"
        triad = ""
    elif kind == "optics":
        tag = "макет: оптический тракт условный"
        field_label = "Irradiance · E, Вт/м² — облучённость приёмника"
        triad = ""
    elif kind == "workbench":
        tag = "макет: схема проекта условная"
        field_label = "Project Schematic · состояние ячеек условное"
        triad = ""
    elif kind == "composite":
        tag = "макет: слоистая оболочка условная"
        field_label = "Layer Stack · ориентация слоёв условная"
        triad = ""
    elif kind == "explicit":
        tag = "макет: удар и деформация условные"
        field_label = "Total Deformation · |u|, мм — деформация при ударе"
        triad = ""
    elif kind == "mesh":
        tag = "макет: сетка условная"
        field_label = "Mesh Metric · Skewness — качество элементов"
        triad = ""
    elif kind == "geometry":
        tag = "макет: твёрдое тело и оси условные"
        field_label = "Geometry · тело после импорта"
        triad = ""
    elif kind == "footprint":
        tag = "макет: посадочное место условные"
        field_label = "Footprint SOIC-8 · площадки и корпус условные"
        triad = ""
    elif kind == "symbol8":
        tag = "макет: условное обозначение условное"
        field_label = "Symbol LM358 · восемь выводов, номера и имена условные"
        triad = ""
    if kind == "pcb":
        shape = ('<rect class="tm-part" x="70" y="34" width="180" height="86" rx="4"/>'
                 '<path class="tm-trace" d="M84 50 H150 V78 H236"/><path class="tm-trace" '
                 'd="M84 74 H132 V100 H236"/><circle class="tm-pad" cx="84" cy="50" r="4"/>'
                 '<circle class="tm-pad" cx="236" cy="78" r="4"/>'
                 '<circle class="tm-pad" cx="236" cy="100" r="4"/>')
    elif kind == "footprint":
        # Посадочное место SOIC-8: корпус по шелкографии, 8 SMD-площадок (4+4),
        # маркер первого вывода слева сверху, courtyard штрихом.
        # Счёт площадок в статусной строке («8 площадок») должен совпадать с рисунком.
        pads = []
        for i in range(4):
            y = 30 + i * 20
            pads.append(f'<rect class="tm-pad" x="92" y="{y}" width="34" height="12" rx="1.5"/>')
            pads.append(f'<rect class="tm-pad" x="194" y="{y}" width="34" height="12" rx="1.5"/>')
        shape = ('<rect class="tm-part" x="132" y="24" width="56" height="86" rx="3"/>'
                 '<rect class="tm-grid" x="80" y="14" width="160" height="106"/>'
                 + "".join(pads)
                 + '<circle class="tm-part" cx="140" cy="99" r="2.6"/>'
                 '<text class="tm-svg-note" x="136" y="118">U1</text>'
                 '<text class="tm-svg-note" x="196" y="20">pin 1</text>')
    elif kind == "symbol8":
        # Условное обозначение ИМС в редакторе символов: корпус, 8 выводов (4 слева,
        # 4 справа) с номерами, имена выводов внутри, обозначение и тип.
        # Статус «8 выводов» должен совпадать с числом выводов на рисунке.
        pins = []
        for i in range(4):
            y = 36 + i * 18
            pins.append(f'<path class="tm-trace" d="M116 {y} H132"/>'
                        f'<text class="tm-svg-note" x="120" y="{y-3}">{i+1}</text>')
            pins.append(f'<path class="tm-trace" d="M188 {y} H204"/>'
                        f'<text class="tm-svg-note" x="192" y="{y-3}">{8-i}</text>')
        shape = ('<rect class="tm-part" x="132" y="26" width="56" height="84" rx="2"/>'
                 + "".join(pins)
                 + '<text class="tm-svg-note" x="140" y="44">IN+</text>'
                 '<text class="tm-svg-note" x="140" y="62">IN−</text>'
                 '<text class="tm-svg-note" x="170" y="98">OUT</text>'
                 '<text class="tm-svg-note" x="136" y="120">U1 LM358</text>')
    elif kind == "sch":
        # Референс — KiCad_V6_SCH.png: рамка листа с координатной сеткой A–C/1–4 и
        # основная надпись справа снизу; символы соединены проводами с точками-узлами.
        shape = ('<rect class="tm-grid" x="8" y="8" width="304" height="124"/>'
                 '<path class="tm-grid" d="M8 122 H312 M256 96 H312 M256 96 V132"/>'
                 '<path class="tm-grid" d="M8 40 H12 M8 76 H12 M308 40 H312 M308 76 H312 '
                 'M80 8 V12 M160 8 V12 M240 8 V12"/>'
                 '<path class="tm-part" d="M96 40 L156 64 L96 88 Z"/>'
                 '<path class="tm-trace" d="M66 52 H96 M66 76 H96"/>'
                 '<path class="tm-trace" d="M156 64 H188"/>'
                 # резистор: прямоугольник по ГОСТ/IEC (в KiCad символ R — рамка, не зигзаг)
                 '<path class="tm-trace" d="M188 64 H196 M220 64 H228"/>'
                 '<rect class="tm-part" x="196" y="57" width="24" height="14"/>'
                 '<path class="tm-trace" d="M228 64 H244 M244 36 V64 M244 36 H258"/>'
                 # Выход подписан: провод, кончающийся в пустоте, ERC читает как висящий
                 # (рецензия Gemini 11.12, п.8). В KiCad конец провода закрывают меткой цепи.
                 '<text class="tm-svg-note" x="261" y="33">OUT</text>'
                 '<path class="tm-trace" d="M244 64 V88"/>'
                 '<path class="tm-part" d="M244 88 V104 M236 104 H252"/>'
                 '<circle class="tm-pad" cx="66" cy="52" r="2.4"/>'
                 '<circle class="tm-pad" cx="66" cy="76" r="2.4"/>'
                 '<circle class="tm-pad" cx="244" cy="64" r="2.4"/>'
                 '<text class="tm-svg-note" x="100" y="112">U1 LM358</text>'
                 '<text class="tm-svg-note" x="186" y="46">R1 10k</text>'
                 # выводы ОУ: «+» на неинвертирующем, «−» на инвертирующем, номера 3/2/1
                 '<text class="tm-svg-note" x="102" y="57">+</text>'
                 '<text class="tm-svg-note" x="102" y="80">−</text>'
                 '<text class="tm-svg-note" x="86" y="49">3</text>'
                 '<text class="tm-svg-note" x="86" y="73">2</text>'
                 '<text class="tm-svg-note" x="160" y="61">1</text>')
    elif kind == "knime":
        shape = ('<rect class="tm-node-box" x="30" y="40" width="56" height="22" rx="3"/>'
                 '<rect class="tm-node-box" x="132" y="40" width="56" height="22" rx="3"/>'
                 '<rect class="tm-node-box" x="234" y="40" width="56" height="22" rx="3"/>'
                 '<path class="tm-trace" d="M86 51 H132 M188 51 H234"/>')
    elif kind == "dialog":
        shape = ('<rect class="tm-part" x="46" y="26" width="228" height="88" rx="4"/>'
                 '<path class="tm-grid" d="M62 48 H258 M62 70 H258 M62 92 H258"/>'
                 '<rect class="tm-node-box" x="62" y="56" width="70" height="8" rx="2"/>'
                 '<rect class="tm-node-box" x="62" y="78" width="110" height="8" rx="2"/>')
    elif kind == "thermal":
        shape = ('<rect class="tm-part" x="60" y="34" width="200" height="76" rx="3"/>'
                 + "".join(f'<rect class="tm-heat tm-heat-{i}" x="{66+i*32}" y="38" width="30" height="68"/>'
                           for i in range(6))
                 + '<path class="tm-arrow" d="M40 72 H58 M250 72 H270"/>'
                 '<text class="tm-svg-note" x="42" y="64">120 °C</text>'
                 '<text class="tm-svg-note" x="248" y="64">22 °C</text>')
    elif kind == "modal":
        shape = ('<path class="tm-part" d="M60 96 C92 52 128 52 160 96 C192 52 228 52 260 96 L260 104 L60 104 Z"/>'
                 '<path class="tm-hatch" d="M60 104 V112 M70 104 V110 M80 104 V112"/>'
                 '<path class="tm-arrow" d="M160 30 V54 M154 46 l6 8 l6 -8"/>')
    elif kind == "flow":
        # Линии тока окрашены по шкале поля: легенда без цвета на поле читается как
        # декорация (замечание vision 11.12). Цвета — из палитры tm-leg-bar.
        vel_colors = ["#2b6cb0", "#2f8bb0", "#38a169", "#d69e2e", "#e53e3e"]
        shape = ('<rect class="tm-part" x="24" y="40" width="272" height="64" rx="6"/>'
                 + "".join(f'<path class="tm-stream" style="stroke:{vel_colors[i]}" '
                           f'd="M30 {52+i*12} C110 {44+i*12} 200 {70-i*8} 290 {56+i*6}"/>'
                           for i in range(5))
                 + '<path class="tm-arrow" d="M12 72 H24"/>')
    elif kind == "circuit":
        shape = ('<rect class="tm-part" x="40" y="30" width="240" height="80" rx="4"/>'
                 '<path class="tm-trace" d="M60 70 H100 M140 70 H180 M220 70 H260"/>'
                 '<rect class="tm-node-box" x="100" y="58" width="40" height="24" rx="2"/>'
                 '<circle class="tm-pad" cx="200" cy="70" r="8"/>'
                 '<path class="tm-arrow" d="M108 100 H128 M150 100 H170"/>'
                 '<text class="tm-svg-note" x="104" y="50">Coil</text>')
    elif kind == "turbo":
        shape = ('<path class="tm-part" d="M40 40 C76 58 76 82 40 100 L58 100 C94 82 94 58 58 40 Z"/>'
                 '<path class="tm-part" d="M110 40 C146 58 146 82 110 100 L128 100 C164 82 164 58 128 40 Z"/>'
                 '<path class="tm-part" d="M180 40 C216 58 216 82 180 100 L198 100 C234 82 234 58 198 40 Z"/>'
                 '<path class="tm-arrow" d="M30 70 H286"/>')
    elif kind == "optics":
        shape = ('<ellipse class="tm-part" cx="150" cy="70" rx="18" ry="48"/>'
                 '<path class="tm-ray" d="M30 46 H132 M30 70 H132 M30 94 H132"/>'
                 '<path class="tm-ray" d="M168 52 L280 30 M168 70 L280 70 M168 88 L280 110"/>'
                 '<rect class="tm-node-box" x="270" y="24" width="8" height="92"/>')
    elif kind == "workbench":
        cells = workbench_cells() or [("Engineering Data", "готово"), ("Geometry", "готово"),
                                      ("Model", "обновляется"), ("Setup", "ожидает"),
                                      ("Solution", "ожидает"), ("Results", "ожидает")]
        shape = "".join(
            f'<rect class="tm-cell tm-cell-{i}" x="{34+(i%3)*92}" y="{26+(i//3)*56}" width="82" height="46" rx="4"/>'
            f'<text class="tm-svg-note" x="{40+(i%3)*92}" y="{46+(i//3)*56}">{esc(name[:12])}</text>'
            f'<text class="tm-cell-state" x="{40+(i%3)*92}" y="{62+(i//3)*56}">{esc(state[:12])}</text>'
            for i, (name, state) in enumerate(cells))
        shape += ('<path class="tm-trace" d="M116 49 H126 M116 105 H126 M208 49 H218"/>')
        shape += (f'<text class="tm-svg-note" x="34" y="126">Toolbox: {toolbox_systems()} систем · '
                  f'состояния ячеек из workbench-cells.json</text>')
    elif kind == "composite":
        shape = "".join(
            f'<path class="tm-ply tm-ply-{i}" d="M60 {38+i*14} L250 {30+i*14} L258 {38+i*14} L68 {46+i*14} Z"/>'
            for i in range(6))
    elif kind == "explicit":
        shape = ('<path class="tm-part" d="M90 92 H240 V104 H90 Z"/>'
                 '<circle class="tm-part" cx="60" cy="70" r="22"/>'
                 '<path class="tm-arrow" d="M72 70 H110"/>'
                 '<path class="tm-crack" d="M150 92 l8 10 l-6 8 M190 92 l10 12"/>')
    elif kind == "mesh":
        shape = ('<path class="tm-part" d="M60 32 H250 L270 70 L250 108 H60 Z"/>'
                 + "".join(f'<path class="tm-gridline" d="M{60+i*26} 32 L{60+i*24} 108"/>' for i in range(8))
                 + "".join(f'<path class="tm-gridline" d="M62 {44+i*16} L268 {44+i*16}"/>' for i in range(4)))
    elif kind == "geometry":
        shape = ('<path class="tm-part" d="M80 40 H210 L250 62 V100 H80 Z"/>'
                 '<path class="tm-hatch" d="M80 40 V100 M86 44 V100"/>'
                 '<path class="tm-arrow" d="M250 112 H286 M250 112 V86"/>')
    else:
        shape = ('<path class="tm-part" d="M70 36 H210 L250 66 V104 H70 Z"/>'
                 '<path class="tm-hatch" d="M70 36 V104 M74 40 V104 M78 44 V104"/>'
                 '<path class="tm-arrow" d="M262 70 H214 M214 70 l10 -6 M214 70 l10 6"/>'
                 '<circle class="tm-mesh" cx="110" cy="56" r="1.6"/>'
                 '<circle class="tm-mesh" cx="140" cy="76" r="1.6"/>'
                 '<circle class="tm-mesh" cx="180" cy="60" r="1.6"/>'
                 '<circle class="tm-mesh" cx="200" cy="90" r="1.6"/>')
    scale = FIELD_SCALE.get(kind)
    legend = ""
    if scale:
        lo, hi, unit, sym = scale
        legend = (
            '<div class="tm-legend" role="img" '
            f'aria-label="Шкала поля: от {lo} до {hi} {unit}">'
            f'<span class="tm-leg-sym">{esc(sym)}</span>'
            f'<span class="tm-leg-lo">{esc(lo)}</span>'
            '<span class="tm-leg-bar" aria-hidden="true"></span>'
            f'<span class="tm-leg-hi">{esc(hi)} {esc(unit)}</span>'
            '</div>'
        )
    view_cls = "tm-view has-legend" if scale else "tm-view"
    return f"""<div class="{view_cls}" aria-label="Графическое окно, схема макета">
 <div class="tm-view-head"><span class="tm-view-cap">Поле результата:</span><span class="tm-view-field" data-view-field>{esc(field_label)}</span></div>
 <svg class="tm-view-svg" viewBox="0 0 320 140" role="img"
  aria-label="Схема модели: деталь, закрепление и нагрузка условные">
  <rect class="tm-view-bg" x="0" y="0" width="320" height="140"/>
  {shape}
  {triad}
 </svg>
 {legend}
 <div class="tm-view-tag">{tag}</div>
</div>"""


# ------------------------------------------------------------------ шаги

def step_label(step):
    if step.get("control"):
        return step["control"]
    text = step.get("action") or ""
    cut = text.split(".")[0].strip()
    # Обрезка по границе слова: «…на Compo…» читается как сбой вёрстки.
    if len(cut) > 92:
        cut = cut[:92].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return cut


def steps_html(steps):
    items = []
    for i, step in enumerate(steps, 1):
        attrs = {
            "data-step": i,
            "data-tab": step.get("tab") or "",
            "data-group": step.get("group") or "",
            "data-control": step.get("control") or "",
            "data-node": step.get("node") or "",
            "data-panel": step.get("panel") or "",
            "data-field": step.get("field") or "",
            "data-action": step.get("action") or "",
            "data-value": step.get("value") or "",
            "data-expect": step.get("expect") or "",
            "data-error": step.get("error") or "",
            "data-input": step.get("input") or "",
            "data-result": step.get("result") or "",
            "data-tip": step.get("tip") or "",
        }
        data = " ".join(f'{k}="{esc(v)}"' for k, v in attrs.items())
        items.append(
            f'<li><a class="tm-step" href="#tm" {data} aria-label="Шаг {i}: '
            f'{esc(step_label(step))}"><span class="tm-num">{i}</span>'
            f'<span class="tm-step-text">{esc(step_label(step))}</span></a></li>')
    return "".join(items)


def current_html(step, total):
    return f"""<div class="tm-current" data-current aria-live="polite">
 <div class="tm-cur-head">Шаг <b data-cur-n>1</b>
  <span class="tm-cur-tab" data-cur-tab>{esc(step.get("tab") or "")}</span></div>
 <p class="tm-cur-action" data-cur-action>{esc(step.get("action") or "")}</p>
 <dl class="tm-cur-list">
  <dt>Что вписать</dt><dd data-cur-value>{esc(step.get("value") or "—")}</dd>
  <dt>Что должно появиться</dt><dd data-cur-expect>{esc(step.get("expect") or "—")}</dd>
 </dl>
 <p class="tm-cur-error" data-cur-error hidden><b>Признак ошибки.</b>
  <span data-cur-error-text></span></p>
</div>"""


def errors_html(errors):
    if not errors:
        return ""
    rows = "".join(
        f'<tr><td>{esc(e.get("symptom", ""))}</td><td>{esc(e.get("cause", "—"))}</td>'
        f'<td>{esc(e.get("fix", "—"))}</td></tr>' for e in errors)
    return f"""<details class="tm-errors">
 <summary>Типичные ошибки: симптом → причина → правка ({len(errors)})</summary>
 <div class="tm-errors-wrap">
  <table class="tm-errors-table">
   <thead><tr><th scope="col">Симптом</th><th scope="col">Причина</th><th scope="col">Правка</th></tr></thead>
   <tbody>{rows}</tbody>
  </table>
 </div>
</details>"""


# ------------------------------------------------------------- автосценарий

def _guide_steps(product, module_id):
    data = load_json(os.path.join(DATA, "guide-steps", product, f"{module_id}.json"), {})
    return data or {}


def autogen(product, module_id, m):
    cov = coverage()
    meta = (cov["modules"].get((product, module_id)) or {})
    app = meta.get("app") or ""
    app_meta = cov["apps"].get((product, app)) or {}
    tabs = _app_tabs(product, app)
    index = _label_index(tabs)
    guide = _guide_steps(product, module_id)
    tree = normalise_tree(tree_from_template(app_meta.get("tree_template") or []))
    if not tree:
        tree = [{"id": "model", "name": "Model", "children": [
            {"id": "geometry", "name": "Geometry"}, {"id": "mesh", "name": "Mesh"}]}]
    flat = [n for n, _ in flatten_tree(tree)]
    preferred_tab = (meta.get("ribbon") or {}).get("tab") or app_meta.get("tab_names", [""])[0]
    steps = []
    for i, raw in enumerate(guide.get("steps") or [], 1):
        action = (raw.get("action") or "").strip()
        button = (raw.get("button") or "").strip()
        control, tab, group = "", "", ""
        if button and button in index:
            control = button
            hit = _button_tab(tabs, button, preferred_tab)
            if hit:
                tab, group = hit
        node = ""
        low = action.lower()
        best = None
        for cand in flat:
            name = (cand.get("name") or "").lower()
            if len(name) >= 3 and name in low and (best is None or len(name) > len(best[1])):
                best = (cand, name)
        if best:
            node = best[0]["id"]
        else:
            # служебные панели (Outline, Console) не годятся в цель шага
            usable = [n for n in flat
                      if (n.get("name") or "").strip().lower() not in
                      {"outline", "console", "messages", "log", "reports"}]
            pool = usable or flat
            node = pool[i % len(pool)]["id"] if pool else ""
        steps.append({
            "n": i, "tab": tab, "group": group, "control": control, "node": node,
            "panel": "", "field": "",
            "action": action,
            "value": (raw.get("input") or "").strip(),
            "expect": (raw.get("result") or "").strip(),
            "error": (raw.get("tip") or "").strip(),
            "input": (raw.get("input") or "").strip(),
            "result": (raw.get("result") or "").strip(),
            "tip": (raw.get("tip") or "").strip(),
        })
    if not steps:
        steps = [{"n": 1, "tab": "", "group": "", "control": "", "node": flat[0]["id"],
                  "panel": "", "field": "", "action": "Шаги для этого модуля не описаны.",
                  "value": "", "expect": "", "error": ""}]
    example = m.get("example") or {}
    errors = []
    note = (guide.get("note") or "").strip()
    if note:
        errors.append({"symptom": note, "cause": "Так задано в карточке модуля",
                       "fix": "Свериться с подписями интерфейса на вкладках ленты"})
    sc = {
        "title": "Как сделать шаг за шагом",
        "task": example.get("task") or m.get("purpose") or "",
        "result": example.get("result") or "",
        "note": "",
        "app": app,
        "tabs": [t.get("name", "") for t in tabs],
        "tree": tree,
        "panels": {},
        "steps": steps,
        "errors": errors,
        "auto": True,
    }
    ov = overlay_for(product, module_id, app, m.get("title") or "")
    if ov:
        cls, data = ov
        sc["supports"] = [data.get("support", "")]
        sc["loads"] = list(data.get("loads") or [])
        sc["field"] = data.get("field", "")
        sc["template_class"] = cls
        sc["template_class_name"] = data.get("name", cls)
        sc["chart"] = data.get("chart") or {}
        sc["table"] = data.get("table") or {}
        # Дерево класса: общая геометрия и сетка + закрепления/нагрузки/результат.
        # Шаблон приложения Mechanical всегда про Static Structural, поэтому для
        # тепла, модального и явного анализа он заменяется деревом класса.
        if app == "mechanical":
            used: set = set()
            model = {"id": "model", "name": "Model", "children": [
                {"id": "geometry", "name": "Geometry"},
                {"id": "mesh", "name": "Mesh"},
            ]}
            extra = []
            for name in data.get("tree") or []:
                if not name:
                    continue
                node = {"id": _slug(name, used), "name": name}
                if name == "Solution":
                    result = data.get("field") or "Result"
                    node["children"] = [{"id": _slug(result, used), "name": result}]
                model["children"].append(node)
                extra.append(node)
            tree = [model]
            # Шаги автосценария ссылались на узлы шаблона приложения;
            # после замены дерева перенаправляем их на узлы класса.
            new_ids = {n["id"] for n, _ in flatten_tree(tree)}
            targets = [n["id"] for n in model["children"]
                       if n["name"] not in ("Geometry", "Mesh")]
            for i, step in enumerate(steps):
                if step.get("node") not in new_ids:
                    step["node"] = targets[i % len(targets)] if targets else "model"
        else:
            names = {(n.get("name") or "").lower() for n, _ in flatten_tree(tree)}
            extra = []
            for name in data.get("tree") or []:
                if name and name.lower() not in names:
                    extra.append({"id": _slug(name, set()), "name": name})
                    names.add(name.lower())
            if extra:
                if tree:
                    tree[0].setdefault("children", []).extend(extra)
                else:
                    tree = extra
        sc["tree"] = tree
        fields = []
        for f in data.get("fields") or []:
            item = dict(f)
            item.setdefault("expect", "")
            fields.append(item)
        sc["panels"] = {
            "details": {
                "title": f"Details of «{data.get('support', '')}»",
                "node": next((n["id"] for n in extra if n.get("name") == data.get("support")), ""),
                "disclaimer": ("Набор полей — общий шаблон класса «%s»: подписи и единицы "
                               "взяты из ANSYS Mechanical, числа условные." % data.get("name", cls)),
                "fields": fields,
            }
        }
    if product == "knime":
        doc = module_doc(product, module_id)
        rows = []
        for item in doc.get("inputs") or []:
            rows.append(["Вход", str(item)])
        for item in doc.get("outputs") or []:
            rows.append(["Выход", str(item)])
        if rows:
            sc["table"] = {"title": "Порты узла · вкладка Data", "cols": ["Порт", "Содержимое"], "rows": rows}
    return sc


# ------------------------------------------------------------------- сборка

def _first_step_object(step, tree, panels):
    if step.get("node"):
        for node, _ in flatten_tree(tree):
            if node.get("id") == step["node"]:
                return node.get("name", "")
    if step.get("panel") and step["panel"] in panels:
        return panels[step["panel"]].get("title", "").replace("Details of ", "").strip("«»")
    if step.get("control"):
        return step["control"]
    return "Модель"


def step_target(step, tree, panels):
    """Короткое имя цели шага для строки состояния: кнопка, поле или узел."""
    if step.get("control"):
        return step["control"]
    if step.get("field"):
        pid = step.get("panel") or ""
        panel = panels.get(pid) or {}
        for f in panel.get("fields") or []:
            if f.get("id") == step["field"]:
                return f.get("label") or step["field"]
        return step["field"]
    if step.get("node"):
        for node, _ in flatten_tree(tree):
            if node.get("id") == step["node"]:
                return node.get("name", "")
    if step.get("panel") and step["panel"] in panels:
        return (panels[step["panel"]].get("title", "")
                .replace("Details of ", "").strip("«»"))
    return "—"


def chart_panel_html(graph, base):
    pts = [(float(x), float(y)) for x, y in graph.get("points") or []]
    if not pts:
        return ""
    xmax = max(p[0] for p in pts) or 1.0
    ymax = max(p[1] for p in pts) or 1.0
    x0, x1, y0, y1 = 38, 302, 10, 94

    def sx(v):
        return x0 + (v / xmax) * (x1 - x0)

    def sy(v):
        return y1 - (v / ymax) * (y1 - y0)

    poly = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in pts)
    grid = "".join(f'<line class="tm-grid" x1="{x0}" y1="{y0 + (y1 - y0) * i / 3:.0f}" '
                   f'x2="{x1}" y2="{y0 + (y1 - y0) * i / 3:.0f}"/>' for i in range(4))
    ticks = "".join(
        f'<text class="tm-tick" x="{x0 + (x1 - x0) * i / 2:.0f}" y="{y1 + 13}" '
        f'text-anchor="middle">{xmax * i / 2:g}</text>' for i in range(3))
    dots = "".join(f'<circle class="tm-dotpt" cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="2.4"/>'
                   for x, y in pts)
    yticks = "".join(
        f'<text class="tm-tick" x="{x0 - 4}" y="{y1 - (y1 - y0) * i / 2 + 3:.0f}" '
        f'text-anchor="end">{ymax * i / 2:g}</text>' for i in range(3))
    return f"""<div class="tm-chart" data-chart>
 <div class="tm-chart-cap">{esc(graph.get("title", "График"))}</div>
 <svg class="tm-chart-svg" viewBox="0 0 320 112" role="img"
  aria-label="График: {esc(graph.get("y", ""))} от {esc(graph.get("x", ""))}">
  <rect class="tm-plot" x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}"/>
  {grid}
  <line class="tm-axis" x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}"/>
  <line class="tm-axis" x1="{x0}" y1="{y0}" x2="{x0}" y2="{y1}"/>
  <polyline class="tm-load" points="{poly}"/>
  {dots}
  {ticks}
  {yticks}
 </svg>
 <div class="tm-chart-axis">{esc(graph.get("x", ""))} · {esc(graph.get("y", ""))}</div>
</div>"""


def layers_html():
    layers = [("F.Cu", "сигнальный, верх"), ("In1.Cu", "внутренний"),
              ("B.Cu", "сигнальный, низ"), ("F.SilkS", "шелкография"),
              ("F.Mask", "маска"), ("Edge.Cuts", "контур платы")]
    rows = "".join(
        f'<li class="tm-layer{" on" if i < 2 else ""}"><span class="tm-layer-sw tm-sw-{i}"></span>'
        f'<span class="tm-layer-name">{esc(name)}</span><small>{esc(note)}</small></li>'
        for i, (name, note) in enumerate(layers))
    return f"""<div class="tm-layers" aria-label="Слои платы">
 <div class="tm-layers-cap">Слои · Layers</div>
 <ul>{rows}</ul>
</div>"""


def _rail_html(steps, first, total, first_tab, first_target):
    fill = 100.0 / total if total else 0.0
    return f"""<div class="tm-rail" role="region" aria-label="Шаги">
   <div class="tm-progress">
    <span class="tm-progress-count" data-progress>Шаг 1 из {total}</span>
    <span class="tm-progress-tab" data-progress-tab>{first_tab}</span>
    <div class="tm-bar" role="progressbar" aria-label="Пройдено шагов"
     aria-valuemin="0" aria-valuemax="{total}" aria-valuenow="1" data-progressbar>
     <span class="tm-bar-fill" data-progress-fill style="width:{fill:.1f}%"></span></div>
    <span class="tm-progress-range" data-progress-range>видно 1–{total} из {total}</span>
   </div>
   <div class="tm-hintline">Оранжевый номер ставится на цель шага: кнопку, поле Details
    или узел дерева.</div>
   <ol class="tm-steps">{steps_html(steps)}</ol>
   {current_html(first, total)}
   <div class="tm-nav">
    <button type="button" class="tm-btn" data-prev disabled>← Назад</button>
    <button type="button" class="tm-btn accent" data-next{" disabled" if total <= 1 else ""}>Далее →</button>
   </div>
  </div>"""


def _buttons_flat(tabs, base, icons_ok=None):
    """Кнопки всех групп подряд — для панелей инструментов KiCad и KNIME."""
    out = []
    for tab in tabs:
        for group in tab.get("groups") or []:
            for button in group.get("buttons") or []:
                label = button.get("label", "")
                what = (button.get("what") or "").strip()
                ref = button.get("icon") or ""
                if icons_ok is not None and ref and not icons_ok(ref):
                    ref = ""
                out.append(
                    f'<button type="button" class="tm-tool" data-control="{esc(label)}" '
                    f'data-tab="{esc(tab.get("name", ""))}" data-group="{esc(group.get("name", ""))}" '
                    f'title="{esc(what or label)}" aria-pressed="false">'
                    f'{icon_html(ref, 18, base, label)}<span>{esc(label)}</span></button>')
    return "".join(out)


def _kicad_window(app_title, module_title, tabs, base, kind, panels_html, tree_html_all,
                  chart_html, table_html_all, icons_ok):
    first = tabs[0] if tabs else {"groups": []}
    # role=menubar требует детей-ролей: без menuitem axe даёт critical (замер 05:15)
    menus = "".join(f'<span class="tm-menu" role="menuitem">{esc(g.get("name", ""))}</span>'
                    for g in first.get("groups") or [])
    tools = _buttons_flat(tabs, base, icons_ok)
    extra = ""
    if table_html_all:
        extra = f'<div class="tm-side">{table_html_all}</div>'
    return f"""<div class="tm-window tm-window-kicad" aria-label="Макет окна {esc(app_title)}">
   <div class="tm-title"><span class="tm-dot" aria-hidden="true"></span>
    <b>{esc(app_title)}</b><span class="tm-sep">·</span><span>{esc(module_title)}</span>
    <span class="tm-mock-badge">макет</span></div>
   <div class="tm-menubar" role="menubar">{menus}</div>
   <div class="tm-toolbar" role="toolbar" aria-label="Панель инструментов">{tools}</div>
   <div class="tm-body tm-body-kicad{' has-side' if extra else ''}">
    <div class="tm-leftcol">{tree_html_all}{layers_html()}</div>
    <div class="tm-center">{viewport_html(kind, base)}{chart_html}</div>
    <div class="tm-details" aria-label="Панель свойств">{panels_html}</div>
    {extra}
   </div>
   <div class="tm-status" aria-live="polite" data-status>Готово: шаг 1 · KiCad: меню и панели, а не лента</div>
  </div>"""


def _knime_window(app_title, module_title, tabs, base, tree_html_all, panels_html,
                  chart_html, table_html_all):
    repo = []
    for tab in tabs:
        items = []
        for group in tab.get("groups") or []:
            for button in group.get("buttons") or []:
                items.append(f'<li class="tm-repo-node">{esc(button.get("label", ""))}</li>')
        if items:
            repo.append(f'<li class="tm-repo-cat"><span>{esc(tab.get("name", ""))}</span>'
                        f'<ul>{"".join(items)}</ul></li>')
    repo_html = "".join(repo)
    return f"""<div class="tm-window tm-window-knime" aria-label="Макет окна {esc(app_title)}">
   <div class="tm-title"><span class="tm-dot" aria-hidden="true"></span>
    <b>{esc(app_title)}</b><span class="tm-sep">·</span><span>{esc(module_title)}</span>
    <span class="tm-mock-badge">макет</span></div>
   <div class="tm-persp"><b>KNIME Workbench</b><span>перспектива: Node Repository · Workflow · Table/Chart</span></div>
   <div class="tm-toolbar" role="toolbar" aria-label="Панель инструментов">
    {_buttons_flat(tabs, base)}</div>
   <div class="tm-body tm-body-knime{' has-side' if table_html_all else ''}">
    <div class="tm-repo" tabindex="0" role="region" aria-label="Node Repository">
     <div class="tm-repo-cap">Workflow Outline</div>
     <div class="tm-repo-outline">{tree_html_all}</div>
     <div class="tm-repo-cap">Node Repository</div>
     <ul class="tm-repo-list">{repo_html}</ul>
    </div>
    <div class="tm-center">{viewport_html("knime", base)}{chart_html}</div>
    <div class="tm-details" aria-label="Описание узла">{panels_html}</div>
    {f'<div class="tm-side">{table_html_all}</div>' if table_html_all else ''}
   </div>
   <div class="tm-status" aria-live="polite" data-status>Готово: шаг 1 · KNIME: поток узлов, таблица и график в своих колонках</div>
  </div>"""


def block(product, module_id, base="", m=None, icons_ok=None):
    m = m or {}
    cov = coverage()
    meta = cov["modules"].get((product, module_id)) or {}
    sc = scenario(product, module_id)
    auto = False
    if not sc:
        sc = autogen(product, module_id, m)
        auto = True
    app = sc.get("app") or meta.get("app") or ""
    app_data = (ribbon(product).get("apps") or {}).get(app) or {}
    tabs = _app_tabs(product, app)
    if not tabs:
        tabs = [{"name": name, "groups": []} for name in sc.get("tabs") or []]
    tab_names = [t.get("name", "") for t in tabs]
    tree = normalise_tree(sc.get("tree") or [])
    panels = sc.get("panels") or {}
    steps = sc.get("steps") or []
    first = steps[0] if steps else {}
    active_tab = first.get("tab") or (meta.get("ribbon") or {}).get("tab") or (
        tab_names[0] if tab_names else "")
    if active_tab not in tab_names and tab_names:
        active_tab = tab_names[0]
    app_title = app_data.get("title") or m.get("app_title") or ""
    if not app_title:
        app_title = {"ansys": "ANSYS 2024 R1", "kicad": "KiCad 9.0.3",
                     "knime": "KNIME 5.12.1"}.get(product, product)
    kind = scene_kind(product, app, module_id, m.get("title") or "")
    if product == "kicad":
        kind = (cov["apps"].get((product, app)) or {}).get("kind", "pcb")

    panel_first = ""
    if panels:
        panel_first = next(iter(panels))
        if first.get("panel") in panels:
            panel_first = first["panel"]
    panel_html_all = "".join(
        panel_html(pid, panel, pid == panel_first, base) for pid, panel in panels.items())
    if not panels:
        obj = _first_step_object(first, tree, panels)
        panel_html_all = auto_panel_html({
            "object": obj,
            "command": first.get("control") or "—",
            "input": first.get("value") or "—",
            "result": first.get("expect") or "—",
            "tip": first.get("tip") or "",
        }, base,
            "Команда меню" if product == "kicad" else "Команда узла" if product == "knime" else "Команда ленты",
            "Node Description" if product == "knime" else "Details")

    # График и таблица — в своих колонках, только если сценарий их даёт
    # и если они ещё не нарисованы внутри панели Details.
    has_panel_graph = any(p.get("graph") for p in panels.values())
    has_panel_table = any(p.get("table") for p in panels.values())
    chart_html = ""
    if sc.get("chart") and not has_panel_graph:
        chart_html = chart_panel_html(sc["chart"], base)
    table_html_all = ""
    if sc.get("table") and not has_panel_table:
        table_html_all = table_html(sc["table"], base)

    task = sc.get("task") or ""
    result = sc.get("result") or ""
    note = sc.get("note") or ""
    task_html = f'<p class="tm-task"><b>Задача.</b> {esc(task)}</p>' if task else ""
    result_html = f'<p class="tm-task"><b>Что получится.</b> {esc(result)}</p>' if result else ""
    note_html = f'<p class="tm-note tm-note-block">{esc(note)}</p>' if note else ""
    total = len(steps)
    first_tab = esc(first.get("tab") or "")
    first_target = esc(step_target(first, tree, panels))
    tree_block = f"""<div class="tm-tree" aria-label="Дерево модели">
     <div class="tm-tree-cap">{esc((tree[0]["name"] if tree else "Model"))}</div>
     <ul class="tm-tree-list" role="tree">{tree_html(tree)}</ul>
    </div>"""

    template_html = ""
    if auto:
        cls_name = sc.get("template_class_name")
        detail = f" · класс «{esc(cls_name)}»" if cls_name else ""
        template_html = (f'<p class="tm-template"><span class="tm-template-badge">общий шаблон</span>'
                         f'Сценарий для этого модуля не написан: показан общий шаблон приложения{detail}, '
                         f'а не пошаговый разбор его задачи.</p>')

    if product == "kicad":
        window = _kicad_window(app_title, m.get("title") or module_id, tabs, base, kind,
                               panel_html_all, tree_block, chart_html, table_html_all, icons_ok)
    elif product == "knime":
        window = _knime_window(app_title, m.get("title") or module_id, tabs, base,
                               tree_block, panel_html_all, chart_html, table_html_all)
    else:
        extra = f'<div class="tm-side">{table_html_all}</div>' if table_html_all else ""
        has_side = " has-side" if table_html_all else ""
        window = f"""<div class="tm-window" aria-label="Макет окна {esc(app_title)}">
   <div class="tm-title"><span class="tm-dot" aria-hidden="true"></span>
    <b>{esc(app_title)}</b><span class="tm-sep">·</span><span>{esc(m.get("title") or module_id)}</span>
    <span class="tm-mock-badge">макет</span></div>
   <div class="tm-tabs" role="tablist" aria-label="Вкладки ленты">{tabs_html(tabs, active_tab)}</div>
   <div class="tm-ribbon" role="group" aria-label="Лента активной вкладки">
    {ribbon_html(product, tabs, active_tab, base, icons_ok)}
   </div>
   <div class="tm-body tm-body-{esc(kind)}{has_side}">
    {tree_block}
    <div class="tm-center">{viewport_html(kind, base)}{chart_html}</div>
    <div class="tm-details" aria-label="Панель Details">{panel_html_all}</div>
    {extra}
   </div>
   <div class="tm-status" aria-live="polite" data-status>Готово: шаг 1 из {total} ·
    цель «{first_target}» · сцена «{esc(kind)}»</div>
  </div>"""

    return f"""<section class="tm" id="tm" data-tm data-total="{total}" data-auto="{1 if auto else 0}"
 data-scene="{esc(kind)}" tabindex="0" aria-label="Решение задачи в окне программы">
 <div class="tm-head">
  <h2>Решение задачи в окне программы</h2>
  {template_html}
  {task_html}
  {result_html}
  {note_html}
 </div>
 <div class="tm-layout">
  {window}
  {_rail_html(steps, first, total, first_tab, first_target)}
 </div>
 {errors_html(sc.get("errors") or [])}
</section>"""


def taskmock_block(product, module_id, base="", m=None, icons_ok=None):
    """Блок для страницы модуля. При любой ошибке данных возвращает пустую строку."""
    try:
        return block(product, module_id, base, m, icons_ok)
    except Exception as exc:  # pragma: no cover - страховка сборки
        if os.environ.get("TM_STRICT"):
            raise
        print(f"taskmock: {product}/{module_id}: {exc}", flush=True)
        return ""


def stats():
    """Сводка покрытия: модули, шаги, кнопочные шаги, авторские сценарии."""
    cov = coverage()
    rows = []
    for (product, module_id), meta in sorted(cov["modules"].items()):
        sc = scenario(product, module_id)
        if sc:
            steps = sc.get("steps") or []
            bullets = sum(1 for s in steps if s.get("control"))
            rows.append({"product": product, "id": module_id, "scenario": "author",
                         "steps": len(steps), "with_control": bullets,
                         "errors": len(sc.get("errors") or []),
                         "app": sc.get("app") or meta.get("app")})
        else:
            g = _guide_steps(product, module_id)
            rows.append({"product": product, "id": module_id, "scenario": "auto",
                         "steps": len(g.get("steps") or []), "with_control": None,
                         "errors": 0, "app": meta.get("app")})
    return rows


if __name__ == "__main__":
    import sys
    print(json.dumps(stats(), ensure_ascii=False, indent=1)[:2000])
    sys.exit(0)
