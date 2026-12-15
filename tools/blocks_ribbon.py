"""Лента инструментов: реальная раскладка вкладок и групп.

Данные — data/ribbon/<product>.json, data/ribbon-map.json и data/ribbon-routes.json.
Если для модуля нет записи или приложения, отдаётся пустая строка,
и build_site.py оставляет прежнюю полосу кнопок. Если для модуля есть маршрут,
кнопки шагов получают class="rb-btn is-step" и номерной бейдж, а под лентой
печатается нумерованный список шагов.
"""

import html
import json
import os

from mockups import MOCK_BADGE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

_CACHE = {}

# Стили маршрута. app.css занят CSS-агентом, поэтому блок печатается прямо
# в разметке: ribbon_html вызывается на странице один раз.
ROUTE_CSS = (
    "<style>"
    ".rb-btn.is-step{opacity:1;border-color:var(--accent);"
    "background:var(--accent-soft);color:var(--text)}"
    ".rb-btn.is-step:hover{background:var(--accent-soft)}"
    ".rb-step-badge{position:absolute;top:-5px;right:-5px;min-width:15px;height:15px;"
    "padding:0 3px;border-radius:8px;background:var(--accent);color:#fff;"
    "font-size:9.5px;font-weight:700;line-height:15px;text-align:center}"
    ".rb-route{margin:12px 0 0;padding:12px 14px;border:1px solid var(--line);"
    "border-radius:10px;background:var(--panel-2);font-size:12.5px}"
    ".rb-route-head{font-weight:600;margin-bottom:8px;color:var(--text)}"
    ".rb-route ol{margin:0;padding:0;list-style:none}"
    ".rb-route li{position:relative;padding:7px 0 7px 30px;"
    "border-top:1px solid var(--line-soft)}"
    ".rb-route li:first-child{border-top:0}"
    ".rb-route-num{position:absolute;left:0;top:7px;width:20px;height:20px;"
    "border-radius:50%;background:var(--accent);color:#fff;font-size:11px;"
    "font-weight:700;text-align:center;line-height:20px}"
    ".rb-route-b{color:var(--text);font-weight:600}"
    ".rb-route-where{color:var(--dim);font-size:11px;margin-left:6px}"
    ".rb-route-what{margin-top:2px}"
    ".rb-route-then{margin-top:2px;color:var(--muted)}"
    ".rb-route-then::before{content:\"\\2192  \";color:var(--accent)}"
    ".rb-route-group{display:flex;gap:8px;align-items:baseline;margin:10px 0 2px;"
    "border-top:0!important;padding:0!important;font-size:11px;"
    "text-transform:uppercase;letter-spacing:.04em}"
    ".rb-route-tab{color:var(--accent);font-weight:700}"
    ".rb-route-grp{color:var(--dim)}"
    "</style>"
)


def _load(rel):
    if rel in _CACHE:
        return _CACHE[rel]
    path = os.path.join(DATA, rel)
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        doc = {}
    _CACHE[rel] = doc
    return doc


def _esc(value):
    return html.escape(str(value if value is not None else ""), quote=True)


def _icon_ok(path, icons_ok):
    if icons_ok is not None:
        try:
            return bool(icons_ok(path))
        except Exception:
            return False
    return os.path.exists(os.path.join(ROOT, "site", "assets", "icons", path))


def _icon(path, base, icons_ok):
    if not path or not _icon_ok(path, icons_ok):
        return ('<span class="rb-dot" style="width:8px;height:8px;border-radius:50%;'
                'background:var(--dim);display:inline-block;margin:7px 7px 7px 0"></span>')
    return ('<img src="%sassets/icons/%s" width="22" height="22" alt="" loading="lazy">'
            % (_esc(base), _esc(path)))


def _find(items, name):
    for item in items or []:
        if item.get("name") == name:
            return item
    return None


def _steps(app, route):
    """Проверяет шаги маршрута по раскладке установки; чужие имена отбрасывает."""
    tabs = [t for t in (app.get("tabs") or []) if t.get("groups")]
    out = []
    for step in (route or {}).get("steps") or []:
        tab = _find(tabs, step.get("tab"))
        if tab is None:
            continue
        group = _find(tab.get("groups"), step.get("group"))
        if group is None:
            continue
        labels = [b.get("label") for b in group.get("buttons") or []]
        if step.get("button") not in labels:
            continue
        out.append((tab, group, step))
    return out


def ribbon_html(m, product, base, icons_ok, esc=None, icon_img=None):
    """Возвращает HTML ленты для страницы модуля или "" если раскладки нет."""
    mid = (m or {}).get("id")
    if not mid:
        return ""
    table = _load("ribbon-map.json")
    # Один id может встречаться у двух продуктов (workbench у ANSYS и KNIME):
    # сначала пробуем ключ «product/id», затем общий id.
    rec = table.get("%s/%s" % (product, mid))
    if not isinstance(rec, dict):
        rec = table.get(mid)
    if not isinstance(rec, dict):
        return ""

    doc = _load(os.path.join("ribbon", "%s.json" % product))
    app = (doc.get("apps") or {}).get(rec.get("app"))
    if not isinstance(app, dict):
        return ""

    tabs = [t for t in (app.get("tabs") or []) if t.get("groups")]
    tab = _find(tabs, rec.get("tab"))
    if tab is None:
        return ""
    group = _find(tab.get("groups"), rec.get("group"))
    if group is None:
        return ""

    labels = [b.get("label") for b in group.get("buttons") or []]
    if rec.get("button") not in labels:
        return ""

    routes = _load("ribbon-routes.json")
    if not isinstance(routes, dict):
        routes = {}
    route = routes.get("%s/%s" % (product, mid))
    if not isinstance(route, dict):
        route = {}
    steps = _steps(app, route)
    step_no = {(s["tab"], s["group"], s["button"]): i + 1
               for i, (t, g, s) in enumerate(steps)}
    step_tabs = {s["tab"] for (t, g, s) in steps}

    title = app.get("title") or product
    module_title = (m or {}).get("title") or ""

    # Вкладки: целевая целиком, остальные — только те, через которые идёт маршрут.
    # Порядок вкладок — по первому шагу маршрута, чтобы номера бейджей шли подряд.
    shown = [t for t in tabs if t is tab or t.get("name") in step_tabs]

    def _tab_rank(t):
        nums = [n for (tn, gn, bn), n in step_no.items() if tn == t.get("name")]
        return min(nums) if nums else 999

    shown.sort(key=_tab_rank)

    tab_html = []
    for t in shown:
        cls = "wm-tab active" if t is tab else "wm-tab"
        tab_html.append('<div class="%s">%s</div>' % (cls, _esc(t.get("name"))))

    group_html = []
    badge_seq = [0]
    for t in shown:
        gs = t.get("groups") or []
        if t is not tab:
            gs = [g for g in gs
                  if any((t.get("name"), g.get("name"), b.get("label")) in step_no
                         for b in g.get("buttons") or [])]
        if step_no:
            # Группы с шагами — по номеру первого шага, остальные — как в ленте.
            src = {id(x): i for i, x in enumerate(gs)}

            def _gnum(x):
                nums = [step_no.get((t.get("name"), x.get("name"), b.get("label")))
                        for b in x.get("buttons") or []]
                nums = [n for n in nums if n]
                return min(nums) if nums else 1000

            gs = sorted(gs, key=lambda x: (_gnum(x), src[id(x)]))
        seen_groups = set()
        for g in gs:
            buttons = g.get("buttons") or []
            if not buttons:
                continue
            gname = g.get("name") or ""
            # В раскладке установки встречаются одноимённые группы (Solve,
            # Random Vibration) — вторая копия повторяет кнопки, не дублируем.
            if gname in seen_groups:
                continue
            seen_groups.add(gname)
            # Кнопки-шаги идут в порядке маршрута, остальные — как в ленте.
            order = {id(b): i for i, b in enumerate(buttons)}
            buttons = sorted(
                buttons,
                key=lambda b: (step_no.get((t.get("name"), gname, b.get("label")), 1000),
                               order[id(b)]))
            btn_html = []
            for b in buttons:
                label = b.get("label") or ""
                what = (b.get("what") or "").strip() or ("%s в группе %s" % (label, gname))
                n = step_no.get((t.get("name"), gname, label))
                if n:
                    target = "1" if n == 1 else "0"
                    tip = "Шаг %d: %s · %s · %s" % (n, label, gname, what)
                    # Бейдж нумерует кнопки в порядке показа, а не в порядке шага:
                    # маршрут ходит между вкладками, и 1,3,2 на ленте путает.
                    badge_seq[0] += 1
                    badge = ('<span class="rb-step-badge" aria-hidden="true">%d</span>'
                             % badge_seq[0])
                    btn_html.append(
                        '<button class="rb-btn is-step" type="button" data-target="%s" '
                        'title="%s"><span class="rb-ico">%s</span>'
                        '<span class="rb-cap">%s</span>%s</button>'
                        % (target, _esc(tip), _icon(b.get("icon"), base, icons_ok),
                           _esc(label), badge))
                else:
                    is_target = (g is group and label == rec.get("button"))
                    # Приглушение через color, а не opacity: opacity 0,4 давал
                    # контраст подписи 2,18:1 при норме 4,5:1 (axe, WCAG AA).
                    style = "opacity:1" if is_target else "color:var(--rb-faint)"
                    target = "1" if is_target else "0"
                    tip = "%s · %s · %s" % (label, gname, what)
                    btn_html.append(
                        '<button class="rb-btn" type="button" style="%s" data-target="%s" '
                        'title="%s"><span class="rb-ico">%s</span>'
                        '<span class="rb-cap">%s</span></button>'
                        % (style, target, _esc(tip), _icon(b.get("icon"), base, icons_ok),
                           _esc(label)))
            group_html.append(
                '<div class="rb-group"><div class="rb-items">%s</div>'
                '<div class="rb-label">%s</div></div>' % ("".join(btn_html), _esc(gname)))

    head = ('<div class="wm-title"><b>%s</b><span class="muted"> — %s</span>%s</div>'
            % (_esc(title), _esc(module_title), MOCK_BADGE))
    foot = ('<div class="rb-foot" style="display:flex;gap:10px;align-items:center;'
            'padding:6px 10px 8px;border-top:1px solid var(--line)">'
            '<button class="rb-where" type="button" data-rb-where>Где это в программе</button>'
            '<span class="rb-hint" style="font-size:11.5px;color:var(--dim)">'
            'Целевая кнопка выделена, соседние приглушены. Совпадение — по вкладке, группе и подписи.'
            '</span></div>')
    window = ('<div class="winmock rb-window">%s<div class="wm-tabs">%s</div>'
              '<div class="ribbon">%s</div>%s</div>'
              % (head, "".join(tab_html), "".join(group_html), foot))

    if not steps:
        return window

    items = []
    last_key = None
    for i, (t, g, s) in enumerate(steps):
        key = (s.get("tab") or "", s.get("group") or "")
        if key != last_key:
            items.append(
                '<li class="rb-route-group"><span class="rb-route-tab">%s</span>'
                '<span class="rb-route-grp">%s</span></li>'
                % (_esc(key[0]), _esc(key[1])))
            last_key = key
        items.append(
            '<li><span class="rb-route-num" aria-hidden="true">%d</span>'
            '<span class="rb-route-b">%s</span>'
            '<div class="rb-route-what">%s</div>'
            '<div class="rb-route-then">%s</div></li>'
            % (i + 1, _esc(s.get("button")),
               _esc(s.get("what")), _esc(s.get("then"))))
    route_html = ('<div class="rb-route"><div class="rb-route-head">'
                  'Путь в программе — %d шагов, номера совпадают с бейджами на кнопках</div>'
                  '<ol>%s</ol></div>' % (len(steps), "".join(items)))
    return ROUTE_CSS + window + route_html
