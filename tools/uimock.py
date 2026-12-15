"""Макеты окон программ, по одному на приложение.

Каждое окно повторяет раскладку реального интерфейса: лента с вкладками и
группами, дерево модели, графическое поле, панель свойств, консоль, строка
состояния. Подписи кнопок и иконки берутся из данных установленных программ
(`data/ribbon/*.json`), содержимое полей — из карточек и сценариев модуля.

Публично: window(product, module_id, base) -> HTML-фрагмент или "".
"""
import html
import re
import json
import os

from taskmock import (icon_ok, load_json, ribbon, scenario, viewport_html,
                      mech_class, coverage, module_doc)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
_CURRENT_TARGET = ""
_CURRENT_GROUP = ""


def esc(value):
    return html.escape(str(value), quote=True)


def _icon(ref, base, size=16, label=""):
    """Иконка кнопки. Если файла нет в наборе — буквенный знак-заглушка:
    пустая клетка читается как ошибка сборки, буква — как принятая в атласе
    пометка «иконки в наборе нет» (находки R5 класса «пустая», 29 шт.)."""
    if ref and icon_ok(ref):  # icon_ok отсекает каталоги: «kicad/» — не иконка
        return f'<img src="{base}assets/icons/{esc(ref)}" width="{size}" height="{size}" alt="">'
    # Знак — аббревиатура имени команды (RF = Row Filter, CR = Column Rename),
    # а не пустая клетка: пустая рамка не сообщала, ЧТО за команда, и читалась
    # как недорисованная иконка. Буква-аббревиатура не выдаёт себя за настоящую
    # иконку (title говорит прямо), но различает команды и не сливается с фоном.
    return (f'<span class="uw-ico-ph" aria-hidden="true" '
            f'title="{(esc(label) + " — ") if label else ""}иконка не извлечена из установленной версии" '
            f'style="width:{size}px;height:{size}px">{esc(_glyph(label))}</span>')


_SKIP_WORDS = {"of", "the", "to", "by", "in", "on", "and", "a"}


def _glyph(label):
    """Две буквы из имени команды: инициалы слов или первые буквы CamelCase."""
    words = [w for w in re.split(r"[\s/—–-]+", label or "") if w and w.lower() not in _SKIP_WORDS]
    if not words:
        return "◇"  # знак окна без имени команды: «иконка не извлечена», не пустая клетка
    if len(words) >= 2:
        return (words[0][:1] + words[1][:1]).upper()
    w = words[0]
    caps = re.findall(r"[A-Z]", w)
    if len(w) > 1 and w[:1].isupper() and len(caps) >= 2:
        return (caps[0] + caps[1]).upper()
    return w[:2].upper()


# ---------------------------------------------------------------- профили

# модуль -> (приложение в ribbon, раскладка, тип сцены)
PROFILES = {
    # ANSYS
    "ansys/workbench": ("workbench", "wb", "workbench"),
    "ansys/engineering-data": ("workbench", "ed", "chart"),
    "ansys/spaceclaim": ("spaceclaim", "sc", "geometry"),
    "ansys/designmodeler": ("designmodeler", "dm", "geometry"),
    "ansys/static-structural": ("mechanical", "mech", "plate"),
    "ansys/meshing": ("mechanical", "mesh", "mesh"),
    "ansys/optislang": ("mechanical", "opts", "chart"),
    "ansys/fluent": ("fluent", "fluent", "flow"),
    # KiCad
    "kicad/eeschema": ("kicad-sch", "sch", "sch"),
    "kicad/pcbnew": ("kicad-pcb", "pcb", "pcb"),
    "kicad/fpeditor": ("kicad-pcb", "fp", "footprint"),
    "kicad/symeditor": ("kicad-sch", "sym", "sch"),
    # KNIME
    "knime/workbench": ("knime", "knime", "knime"),
}

# Механические модули ANSYS показывают то же окно Mechanical: класс анализа
# меняет сцену и дерево, раскладка одна.
MECH_MODULES = {
    "transient-structural", "modal", "harmonic-response", "random-vibration",
    "response-spectrum", "eigenvalue-buckling", "steady-state-thermal",
    "transient-thermal", "thermal-electric", "explicit-dynamics", "autodyn",
    "rigid-dynamics", "motion", "substructure", "shape-optimization",
    "structural-optimization", "magnetostatic", "electric", "coupled-field",
}

KICAD_TITLE = {
    "sch": "KiCad 9.0.3 — Schematic Editor",
    "pcb": "KiCad 9.0.3 — PCB Editor",
    "fp": "KiCad 9.0.3 — Footprint Editor",
    "sym": "KiCad 9.0.3 — Symbol Editor",
}


def profile_for(product, module_id):
    key = f"{product}/{module_id}"
    if key in PROFILES:
        return PROFILES[key]
    if product == "ansys" and module_id in MECH_MODULES:
        return ("mechanical", "mech", None)
    return None


# ------------------------------------------------------------- малые блоки

def _titlebar(app_title, module_title, icon, base, extra=""):
    # «KiCad 9.0.3 — Schematic Editor · Schematic Editor» не печатаем: повтор
    # названия в заголовке окна выглядит ошибкой сборки.
    tail = ""
    if module_title and str(module_title).lower() not in str(app_title).lower():
        tail = f'<span class="uw-app">· {esc(module_title)}</span>'
    return (
        f'<div class="uw-title">{_icon(icon, base, 16)}'
        f'<b>{esc(app_title)}</b>{tail}{extra}'
        f'<span class="uw-mock">макет</span>'
        f'<span class="uw-win-btns" aria-hidden="true">— □ ×</span></div>'
    )


def _menubar(items):
    # role=menubar требует детей с ролью menuitem: без неё axe даёт critical
    return ('<div class="uw-menubar" role="menubar">'
            + "".join(f'<span role="menuitem">{esc(x)}</span>' for x in items) + "</div>")


def _ribbon_html(app_data, base, active=0, max_groups=5, max_btns=4, tab_names=None,
                 groups_override=None, hide_tabs=(), only_tabs=(), target=None):
    # Целевая кнопка текущего модуля: подставляется из ribbon-map, чтобы на всех
    # макетах было видно, где кнопка стоит относительно соседних (требование
    # владельца 06.12: целевая 1.0, соседние 0.35–0.45).
    if target is None:
        target = _CURRENT_TARGET
    tabs = (app_data or {}).get("tabs") or []
    if not tabs:
        return ""
    # В Mechanical вкладки конкретных типов расчёта (Random Vibration, Response
    # Spectrum) существуют только в этих расчётах. Гемини 10.12: в Static
    # Structural их быть не должно, а макет показывал.
    if only_tabs:
        keep = [t for t in tabs if t.get("name") in only_tabs]
        if keep:
            tabs = keep
    if hide_tabs:
        tabs = [t for t in tabs if t.get("name") not in hide_tabs] or tabs
    if tab_names:
        tabs = tabs[:len(tab_names)]
    active = min(active, len(tabs) - 1)
    named = (lambda i, t: tab_names[i] if tab_names else t.get("name", ""))
    # Подписи вкладок могут быть длиннее данных: вкладка без групп рисуется пустой
    # (так у SpaceClaim есть Display, Measure, Prepare, а групп в данных только две).
    tab_count = len(tab_names) if tab_names else len(tabs[:7])
    tab_row = "".join(
        f'<span class="uw-tab{" on" if i == active else ""}" role="tab" '
        f'aria-selected="{"true" if i == active else "false"}">'
        f'{esc(tab_names[i] if tab_names else (tabs[i].get("name", "") if i < len(tabs) else ""))}</span>'
        for i in range(min(tab_count, 12)))
    groups = ((tabs[active].get("groups") or []) if active < len(tabs) else [])
    if groups_override is not None:
        groups = groups_override
    # Группа с целевой кнопкой не должна срезаться лимитом: иначе подсветки нет.
    if target:
        tl = str(target).strip().lower()
        for gi, g in enumerate(groups or []):
            if any(str(b.get("label", "")).strip().lower().startswith(tl[:6]) and tl[:6]
                   for b in (g.get("buttons") or [])):
                max_groups = min(12, max(max_groups, gi + 1))
                break
    groups = (groups or [])[:max_groups]
    # Если целевой кнопки нет в группировке (имена в справке и в ленте расходятся),
    # добавляем её отдельной группой: подсветка и путь к кнопке важнее совпадения имён.
    if target:
        tl2 = str(target).strip().lower()
        present = any(
            (str(b.get("label", "")).strip().lower() == tl2
             or str(b.get("label", "")).strip().lower().startswith(tl2)
             or tl2.startswith(str(b.get("label", "")).strip().lower()))
            for g in groups for b in (g.get("buttons") or [])) if tl2 else False
        if not present:
            found = None
            for t in (tabs or []):
                for g in t.get("groups") or []:
                    for b in g.get("buttons") or []:
                        lb = str(b.get("label", "")).strip().lower()
                        if lb == tl2 or lb.startswith(tl2) or tl2.startswith(lb):
                            found = b
                            break
                    if found:
                        break
                if found:
                    break
            if found:
                groups = list(groups) + [{"name": _CURRENT_GROUP or "Модуль",
                                          "buttons": [found]}]
            else:
                # Кнопки нет в данных ленты (модуль описан справкой, не лентой):
                # показываем её в отдельной группе без иконки, чтобы путь был виден.
                groups = list(groups) + [{"name": _CURRENT_GROUP or "Модуль",
                                          "buttons": [{"label": target, "icon": "",
                                                       "what": "кнопка модуля"}]}]
            max_groups = min(14, max(max_groups, len(groups)))

    # Точное совпадение приоритетнее префикса: «Fixed» не должен зажигать
    # четыре кнопки (Fixed Support, Fixed Rotation, Fixed Translation, …).
    _b0 = str(target or "").strip().lower()
    _labels = [str(b.get("label", "")).strip().lower()
               for g in (groups or []) for b in (g.get("buttons") or [])]
    _exact = bool(_b0) and _b0 in _labels

    def _is_target(label):
        if not target:
            return False
        a = str(label).strip().lower()
        b = _b0
        if not a or not b:
            return False
        if _exact:
            return a == b
        return a == b or a.startswith(b) or b.startswith(a)

    def _groups_html(gs):
        out = []
        for g in (gs or [])[:max_groups]:
            all_buttons = g.get("buttons") or []
            keep = max_btns
            for bi, b in enumerate(all_buttons):
                if _is_target(b.get("label", "")) and bi >= keep:
                    keep = bi + 1
            buttons = all_buttons[:keep]
            inner = []
            for b in buttons:
                label = b.get("label", "")
                is_t = _is_target(label)
                inner.append(
                    f'<span class="uw-btn{" on" if is_t else ""}"'
                    f'{" aria-current=\"true\"" if is_t else ""}'
                    f' title="{esc(b.get("what") or label)}">'
                    f'{_icon(b.get("icon"), base, 16, label)}<span>{esc(label)}</span></span>')
            out.append(f'<div class="uw-group"><div class="uw-btns">{"".join(inner)}</div>'
                       f'<div class="uw-glabel">{esc(g.get("name", ""))}</div></div>')
        return "".join(out)

    out = [_groups_html(groups)]
    # Вкладки живые: наборы групп лежат в <template>, поэтому в живом дереве всегда ровно
    # один набор (счётчики оракулов не меняются), а клик по вкладке подставляет
    # соответствующий набор (перенос функции из старого компонента tm-tabs, добавки
    # владельца 22:25 п.2). Шаблон пишется и для активной вкладки: без него возврат на неё
    # после ухода на другую оставлял ленту предыдущей вкладки (замер X3: 24 страницы из 25).
    sets = []
    n_tabs = min(tab_count, 12)
    for ti in range(n_tabs):
        if ti == active:
            gs = groups
        else:
            gs = ((tabs[ti].get("groups") or []) if ti < len(tabs) else [])[:max_groups]
        sets.append(f'<template data-uw-set="{ti}">{_groups_html(gs)}</template>')
    # Лента прокручивается вбок: без tabindex клавиатура до неё не достаёт
    # (проверка axe: scrollable-region-focusable).
    return (f'<div class="uw-ribbon" data-uw-ribbon="{active}"><div class="uw-tabs" role="tablist">'
            f'{tab_row}</div>'
            f'<div class="uw-groups" tabindex="0" role="group" aria-label="Команды ленты">'
            f'{ "".join(out) }</div>{"".join(sets)}</div>')


def _tree(items):
    """items: (name, level, selected, badge) либо dict с children."""
    rows = []
    for item in items:
        name, level, sel, badge = (list(item) + [False, ""])[:4]
        rows.append(
            f'<div class="uw-node{" sel" if sel else ""}" style="padding-left:{4 + level * 12}px">'
            f'<i aria-hidden="true">{"▾" if level == 0 or badge else "·"}</i>'
            f'<span>{esc(name)}</span>'
            + (f'<span class="uw-badge">{esc(badge)}</span>' if badge else "")
            + "</div>")
    return "".join(rows)


def _tree_from_nodes(nodes, level=0, selected=None):
    """Дерево из структуры сценария: id/name/children."""
    out = []
    for node in nodes or []:
        nid = node.get("id")
        out.append((node.get("name", ""), level, nid == selected, ""))
        out.extend(_tree_from_nodes(node.get("children") or [], level + 1, selected))
    return out


def _doctabs(items, active=0):
    """Вкладки документов внутри окна (A2: Engineering Data, Engineering Data Sources)."""
    out = []
    for i, (label, closable) in enumerate(items):
        cls = "uw-doctab on" if i == active else "uw-doctab"
        cross = '<span class="uw-doctab-x" aria-hidden="true">×</span>' if closable else ""
        # role=tab обязателен: tablist без детей-вкладок даёт critical в axe
        sel = "true" if i == active else "false"
        out.append(f'<div class="{cls}" role="tab" aria-selected="{sel}">'
                   f'<span>{esc(label)}</span>{cross}</div>')
    return '<div class="uw-doctabs" role="tablist">' + "".join(out) + "</div>"


def _sheet(headers, rows, cols):
    """Таблица окна: заголовок и строки в общей сетке колонок."""
    head = "".join(f"<span>{esc(h)}</span>" for h in headers)
    body = "".join(
        ('<div class="uw-srow uw-sgroup">' if str(row[0]).startswith("▾") else '<div class="uw-srow">')
        + "".join(f"<span>{esc(c)}</span>" for c in row) + "</div>"
        for row in rows)
    return (f'<div class="uw-sheet" style="grid-template-columns:{cols}">'
            f'<div class="uw-srow uw-shead">{head}</div>{body}</div>')


def _kv(pairs):
    return "".join(f'<div class="uw-kv"><span>{esc(k)}</span><b>{esc(v)}</b></div>'
                   for k, v in pairs)


def _details(title, pairs, note=""):
    tail = f'<div class="uw-kv" style="grid-template-columns:1fr"><span>{esc(note)}</span></div>' if note else ""
    return f'<div class="uw-pane-h">{esc(title)}</div>{_kv(pairs)}{tail}'


def _status(*parts):
    if not parts:
        return ""
    head, tail = parts[0], parts[1:]
    return '<div class="uw-status"><span>' + esc(head) + "</span>" + "".join(
        f'<span class="uw-sp">{esc(x)}</span>' for x in tail) + "</div>"


def _console(lines):
    """Строки консоли/сообщений: (класс, текст), класс ok/warn или пусто."""
    body = "".join(
        f'<div class="{esc(cls)}">{esc(text)}</div>' for cls, text in lines)
    return f'<div class="uw-console">{body}</div>'


def _scene(kind, base):
    return f'<div class="uw-view">{viewport_html(kind, base)}</div>'


def _scenario_tree(product, module_id):
    sc = scenario(product, module_id) or {}
    tree = sc.get("tree") or []
    if not tree:
        return ""
    return _tree(_tree_from_nodes(tree, selected="model"))


def _scenario_fields(product, module_id):
    sc = scenario(product, module_id) or {}
    panels = sc.get("panels") or {}
    for _, panel in panels.items():
        fields = panel.get("fields") or []
        pairs = [(f.get("label", ""), f.get("value", "")) for f in fields[:7]]
        if pairs:
            return panel.get("title") or "Details", pairs
    return "Details", []


def _doc_pairs(product, module_id, limit=7):
    doc = module_doc(product, module_id) or {}
    pairs = []
    if doc.get("inputs"):
        pairs.append(("Входы", ", ".join(doc["inputs"])[:60]))
    if doc.get("outputs"):
        pairs.append(("Выходы", ", ".join(doc["outputs"])[:60]))
    return pairs[:limit]


# --------------------------------------------------------------- ANSYS окна

# Вкладка Environment: группы по ANSYS Help (2.2.3 Context Tabs —
# ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/wb_sim/ds_Context_Toolbar.html:
# «Tab groups and options vary depending on the type of analysis»; вставка идёт через
# Inertial / Loads / Supports / Conditions — ds_Loads_and_Supports_o_r.html).
# Модальный анализ (5.6.5 Modal Analysis): из нагрузок допустимы Rotational Velocity и
# Thermal Condition, все опоры кроме ненулевого Displacement, Remote Displacement и
# Velocity; Compression Only не рекомендуется.
ENV_GROUPS = {
    "Inertial": ["Acceleration", "Standard Earth Gravity", "Rotational Velocity",
                 "Rotational Acceleration"],
    "Loads": ["Force", "Pressure", "Moment", "Line Pressure", "Hydrostatic Pressure",
              "Bolt Pretension", "Remote Force", "Imported Loads"],
    "Supports": ["Fixed Support", "Frictionless Support", "Compression Only Support",
                 "Cylindrical Support", "Elastic Support", "Simply Supported",
                 "Fixed Rotation", "Displacement", "Remote Displacement"],
    # «Symmetry Plane» восстановлен: справка ANSYS v261 (mech_obj/ds_Loads_and_Supports_o_r.html)
    # перечисляет Symmetry Plane в группе «Loads, Supports, and Conditions», а вставка идёт
    # через Inertial / Load / Supports / Conditions. Иконки с дословным именем в наборе нет —
    # остаётся нейтральная заглушка, это честнее выдуманной пары.
    "Conditions": ["Symmetry Plane", "Constraint Equation", "Coupling", "Thermal Condition"],
    # Direct FE — отдельная группа Environment (справка ANSYS 17.6: «The Environment Context
    # Tab groups … Inertial, Loads, Supports, Conditions, Direct FE»; 17.6.5 Direct FE Type
    # Boundary Conditions: Nodal Orientation / Nodal Force / Nodal Pressure / Nodal Displacement /
    # Nodal Rotation / EM Transducer). Иконок с дословными именами в наборе нет — нейтральные
    # заглушки честнее выдуманных пар.
    "Direct FE": ["Nodal Orientation", "Nodal Force", "Nodal Pressure", "Nodal Displacement",
                  "Nodal Rotation", "EM Transducer"],
    # Tools и Views — последние группы Environment по официальному кадру справки
    # (v242 wb_sim/graphics/gds_environmentcontext.png: Inertial, Loads, Supports,
    # Conditions, Direct FE, Tools, Views). Кнопка группы — раскрывающийся список.
    "Tools": ["Tools"],
    "Views": ["Views"],
    "Thermal Loads": ["Temperature", "Convection", "Radiation", "Heat Flow", "Heat Flux",
                      "Internal Heat Generation", "Perfectly Insulated", "Mass Flow Rate"],
    "Conductor": ["Source Conductor", "Current", "Voltage"],
    "Conditions EM": ["Magnetic Flux Parallel"],
    "Optimization": ["Optimization Region", "Exclusion Region", "Objective",
                     "Response Constraint", "Design Constraint"],
}

MECH_NO_MODAL = {"Displacement", "Remote Displacement", "Compression Only Support",
                 "Velocity"}


def _env_plan(cls):
    """(группы, что исключить в каждой) по классу анализа."""
    if cls == "modal":
        return [("Inertial", {"Acceleration", "Standard Earth Gravity", "Rotational Acceleration"}),
                ("Supports", MECH_NO_MODAL),
                ("Conditions", {"Symmetry Plane", "Constraint Equation", "Coupling"}),
                ("Direct FE", set()), ("Tools", set()), ("Views", set())]
    if cls == "thermal":
        return [("Thermal Loads", set()), ("Conditions", {"Coupling"})]
    if cls == "em":
        return [("Conductor", set()), ("Conditions EM", set())]
    if cls == "explicit":
        return [("Loads", {"Bolt Pretension", "Imported Loads"}), ("Supports", set()),
                ("Conditions", {"Thermal Condition"})]
    if cls == "optimization":
        return [("Optimization", set())]
    return [("Inertial", set()), ("Loads", set()), ("Supports", set()),
            ("Conditions", set()), ("Direct FE", set()), ("Tools", set()), ("Views", set())]


ENV_ICONS = {
    # Подписи, у которых имя файла не совпадает дословно: сверено с набором иконок
    # установленного Mechanical (проверка существования — в _icon).
    "Bolt Pretension": "ansys/icon_environment_structural_bolt_pretension_24x24.png",
    # Базовые группы ленты Environment: файлы есть в наборе, но имена не совпадали
    # с подписями, поэтому кнопки стояли с заглушкой (vision 12.12).
    "Force": "ansys/icon_environment_structural_force_24x24.png",
    "Moment": "ansys/icon_environment_structural_moment_24x24.png",
    "Line Pressure": "ansys/icon_environment_structural_line_pressure_24x24.png",
    "Pressure": "ansys/icon_environment_structural_pressure_24x24.png",
    "Fixed Support": "ansys/icon_environment_structural_fixed_24x24.png",
    "Frictionless Support": "ansys/icon_environment_structural_frictionless_24x24.png",
    "Cylindrical Support": "ansys/icon_environment_structural_cylindrical_support_24x24.png",
    "Elastic Support": "ansys/icon_environment_structural_elastic_support_24x24.png",
    "Acceleration": "ansys/icon_environment_inertial_acceleration_24x24.png",
    "Standard Earth Gravity": "ansys/icon_environment_inertial_standard_earth_gravity_24x24.png",
    "Rotational Velocity": "ansys/icon_environment_inertial_rotational_velocity_24x24.png",
    "Rotational Acceleration": "ansys/icon_environment_inertial_rotational_acceleration_24x24.png",
    "Fixed Rotation": "ansys/icon_environment_structural_fixed_rotation_24x24.png",
    "Heat Flow": "ansys/icon_environment_thermal_heat_flow_24x24.png",
    "Heat Flux": "ansys/icon_environment_external_heat_flux_24x24.png",
    "Internal Heat Generation": "ansys/icon_environment_external_heat_generation_24x24.png",
    "Perfectly Insulated": "ansys/icon_environment_thermal_perfectly_insulated_24x24.png",
    "Remote Displacement": "ansys/icon_environment_structural_remote_displacement_24x24.png",
    "Remote Force": "ansys/icon_environment_structural_remote_force_24x24.png",
    "Simply Supported": "ansys/icon_environment_structural_simply_supported_24x24.png",
    "Symmetry Plane": "ansys/icon_symmetry_symmetric_24x24.png",
    "Hydrostatic Pressure": "ansys/icon_environment_structural_hydrostatic_pressure_24x24.png",
    "Elastic Support": "ansys/icon_environment_structural_elastic_support_24x24.png",
    # Точные имена файлов из установленного Mechanical (v241): подпись кнопки
    # совпадает с именем файла, поэтому соответствие проверяемое, а не по догадке.
    "Acceleration": "ansys/icon_environment_inertial_acceleration_24x24.png",
    "Standard Earth Gravity": "ansys/icon_environment_inertial_standard_earth_gravity_24x24.png",
    "Rotational Velocity": "ansys/icon_environment_inertial_rotational_velocity_24x24.png",
    "Rotational Acceleration": "ansys/icon_environment_inertial_rotational_acceleration_24x24.png",
    "Line Pressure": "ansys/icon_environment_structural_line_pressure_24x24.png",
    "Fixed Support": "ansys/icon_environment_structural_fixed_24x24.png",
    "Frictionless Support": "ansys/icon_environment_structural_frictionless_24x24.png",
    "Compression Only Support": "ansys/icon_environment_structural_compression_only_support_24x24.png",
    "Cylindrical Support": "ansys/icon_environment_structural_cylindrical_support_24x24.png",
    "Constraint Equation": "ansys/icon_environment_structural_constraint_equation_24x24.png",
    "Coupling": "ansys/icon_environment_structural_coupling_24x24.png",
    "Thermal Condition": "ansys/icon_environment_structural_thermal_condition_24x24.png",
    "Nodal Force": "ansys/icon_environment_structural_nodal_force_24x24.png",
    "Nodal Orientation": "ansys/icon_environment_structural_nodal_orientation_24x24.png",
    "Nodal Pressure": "ansys/icon_environment_structural_nodal_pressure_24x24.png",
    "Nodal Displacement": "ansys/icon_environment_structural_nodal_displacement_24x24.png",
    "Nodal Rotation": "ansys/icon_environment_structural_nodal_rotation_24x24.png",
    "Moment": "ansys/icon_environment_structural_moment_24x24.png",
    "Force": "ansys/icon_environment_structural_force_24x24.png",
    "Pressure": "ansys/icon_environment_structural_pressure_24x24.png",
    "Displacement": "ansys/icon_environment_structural_displacement_24x24.png",
    "Temperature": "ansys/icon_environment_thermal_temperature_24x24.png",
    "Convection": "ansys/icon_environment_thermal_convection_24x24.png",
    "Radiation": "ansys/icon_environment_thermal_radiation_24x24.png",
    "Mass Flow Rate": "ansys/icon_environment_thermal_mass_flow_rate_24x24.png",
    "Magnetic Flux Parallel": "ansys/icon_environment_magnetostatic_magnetic_flux_parallel_24x24.png",
    "Source Conductor": "ansys/icon_environment_magnetostatic_source_conductor_24x24.png",
    "Conductor": "ansys/icon_environment_magnetostatic_source_conductor_24x24.png",
    "Voltage": "ansys/icon_environment_magnetostatic_voltage_24x24.png",
    "EM Transducer": "ansys/icon_environment_structural_em_transducer_24x24.png",
    "Imported Loads": "ansys/icon_environment_external_imported_loads_24x24.png",
    "Exclusion Region": "ansys/icon_environment_optimization_exclusion_region_24x24.png",
    "Objective": "ansys/icon_environment_optimization_objective_24x24.png",
    "Response Constraint": "ansys/icon_environment_optimization_response_constraint_24x24.png",
}


def _env_icon_index(app_data):
    """Подпись → файл иконки из данных ленты (берём Mechanical, вкладка Environment)."""
    idx = {}
    for t in (app_data or {}).get("tabs") or []:
        for g in t.get("groups") or []:
            for b in g.get("buttons") or []:
                if b.get("icon"):
                    idx.setdefault(b.get("label", ""), b["icon"])
    # Проверенная карта важнее автоподбора по словам: имена файлов сверены с этими
    # подписями (FreeSupport → fixed, Compression Only → compression_only_support и т.д.).
    idx.update(ENV_ICONS)
    return idx


def _mech_env(app_data, cls):
    """(индекс вкладки, группы) для Environment: состав по классу анализа,
    иконки — из данных ленты, группы называются как в Mechanical."""
    tabs = (app_data or {}).get("tabs") or []
    env = next((t for t in tabs if (t.get("name") or "") == "Environment"), None)
    if not env:
        return None, None
    icons = _env_icon_index(app_data)
    out = []
    for name, drop in _env_plan(cls):
        labels = [l for l in ENV_GROUPS.get(name, []) if l not in drop]
        if not labels:
            continue
        out.append({"name": name,
                    "buttons": [{"label": l, "icon": icons.get(l, ""),
                                 "what": l} for l in labels]})
    return tabs.index(env), out


MECH_TREE = {
    "structural": ["Mesh", "Fixed Support", "Force", "Solution", "Equivalent Stress"],
    "modal": ["Mesh", "Fixed Support", "Solution", "Total Deformation"],
    "thermal": ["Mesh", "Temperature", "Convection", "Radiation", "Solution", "Temperature"],
    "explicit": ["Mesh", "Fixed Support", "Velocity", "Solution", "Total Deformation"],
    "em": ["Mesh", "Current", "Solution", "Magnetic Flux Density"],
    "optimization": ["Mesh", "Optimization Region", "Objective", "Solution"],
    "hydro": ["Mesh", "Wave", "Solution", "Added Mass"],
    "mesh": ["Mesh", "Named Selections"],
    "apdl": ["Solution"],
}


MECH_ANALYSIS = {"structural": "Static Structural", "modal": "Modal",
                 "thermal": "Steady-State Thermal", "explicit": "Explicit Dynamics",
                 "em": "Magnetostatic", "optimization": "Shape Optimization",
                 "hydro": "Hydrostatic", "mesh": "Mesh", "apdl": "APDL"}


def _mech_tree(m, cls):
    """Дерево Outline: сценарий модуля, иначе ветки, подходящие классу анализа.

    В Mechanical граничные условия и решение лежат ВНУТРИ системы анализа
    (Model → Static Structural → Fixed Support, Force, Solution → результат),
    а не на одном уровне с Geometry и Mesh. Плоский список читался как ошибка
    сборки (рецензия Gemini 10.12, п.2)."""
    tree = _scenario_tree("ansys", m["id"])
    if tree:
        return tree
    analysis = MECH_ANALYSIS.get(cls, "Static Structural")
    items = [("Model", 0, False, ""), ("Geometry", 1, False, ""), ("Solid", 2, True, ""),
             ("Coordinate Systems", 1, False, ""), ("Connections", 1, False, ""),
             ("Mesh", 1, False, ""), ("Named Selections", 1, False, ""),
             (analysis, 1, False, "")]
    for leaf in MECH_TREE.get(cls, MECH_TREE["structural"]):
        if leaf == "Mesh":
            continue
        if leaf == "Solution":
            items.append(("Solution", 2, False, ""))
            continue
        # результаты идут под Solution, остальные ветки — под системой анализа
        items.append((leaf, 3 if len(items) and items[-1][0] == "Solution" else 2, False, ""))
    return _tree(items)



STRESS_LEGEND = {"structural": ("312,4", "0,02", "МПа", "Equivalent (von-Mises) Stress"),
                 "modal": ("48,7", "0,0", "мм", "Total Deformation"),
                 "thermal": ("96,3", "22,0", "°C", "Temperature"),
                 "explicit": ("1 480", "0", "МПа", "Equivalent Stress")}


def _field_legend(cls):
    """Легенда поля под сценой: в Mechanical она есть, без неё картинка
    результатов не читается (рецензия Gemini 10.12, п.6). Числа условные —
    это сказано плашкой макета в самом окне."""
    hi, lo, unit, title = STRESS_LEGEND.get(cls, STRESS_LEGEND["structural"])
    return (f'<div class="uw-legend" role="img" aria-label="Легенда поля: {esc(title)}">'
            f'<span class="uw-leg-hi">{esc(hi)}</span>'
            f'<span class="uw-leg-bar" aria-hidden="true"></span>'
            f'<span class="uw-leg-lo">{esc(lo)}</span>'
            f'<span class="uw-leg-unit">{esc(unit)}</span></div>')


def _ansys_mech(m, base, app_data, scene_kind, module_title):
    cls = mech_class(m.get("id", ""), module_title or m.get("title", ""))
    tree = _mech_tree(m, cls)
    # Details выделенного тела в Mechanical: Definition (подавление, поведение
    # жёсткости, система координат), Material, Reference Temperature. Поля
    # Source/Format/Units относятся к импорту геометрии и в теле не выводятся
    # (рецензия Gemini 10.12, п.4).
    cls_title = {"structural": "Static Structural", "modal": "Modal",
                 "thermal": "Steady-State Thermal", "mesh": "Mesh",
                 "explicit": "Explicit Dynamics"}.get(cls, "Analysis")
    title = "Details of «Solid»"
    pairs = [
        ("Suppressed", "No"),
        ("Stiffness Behavior", "Flexible"),
        ("Coordinate System", "Default"),
        ("Reference Temperature", "By Environment"),
        ("Material", "Structural Steel"),
        ("Nonlinear Effects", "Yes"),
    ]
    env_idx, env_groups = _mech_env(app_data, cls)
    # вкладки динамических типов расчёта показываем только в них самих
    hide = () if cls in ("random", "response") else ("Random Vibration", "Response Spectrum")
    # Где кнопка: та же строка, что в общем окне (R-13), — вкладка → группа → кнопка.
    _ent = ribbon_map().get(m.get("id") or "") or {}
    _tname = _ent.get("tab") or "Environment"
    _gname = _ent.get("group") or "—"
    _blabel = _ent.get("button") or "—"
    loc = (f'<div class="uw-loc"><span>Где кнопка модуля:</span> '
           f'{esc(_tname)} → {esc(_gname)} → <b>{esc(_blabel)}</b></div>')
    return (
        _titlebar((app_data or {}).get("title", "ANSYS Mechanical"),
                  module_title, m.get("icon"), base)
        + _ribbon_html(app_data, base, active=(env_idx if env_idx is not None else 1),
                       max_groups=7, max_btns=4, groups_override=env_groups, hide_tabs=hide)
        + loc
        + '<div class="uw-body">'
        + f'<div class="uw-pane"><div class="uw-pane-h">Outline</div><div class="uw-tree">{tree}</div></div>'
        + '<div class="uw-scene-wrap">' + _scene(scene_kind or "plate", base)
        + _field_legend(cls) + "</div>"
        + f'<div class="uw-details">{_details(title, pairs)}</div>'
        + "</div>"
        + _console([
            ("ok", "Сетка: 19 106 элементов, 38 214 узлов, качество 0.82"),
            ("", "Решение: MAPDL, 2 шага, сходимость 1.0"),
            ("warn", "Контакт: 2 пары, проверено вручную"),
        ])
        + _status("Готово · 2 мин 14 с", "Units: mm, N, MPa", "3D")
    )


def _ansys_workbench(m, base, app_data):
    cells = _wb_cells()
    tb = _wb_toolbox(base)
    # Схема проекта в Workbench — вертикальная цепочка ячеек одной системы:
    # Engineering Data → Geometry → Model → Setup → Solution → Results.
    chain = ""
    for i, (name, note, st) in enumerate(cells):
        if i:
            chain += '<div class="uw-conn" aria-hidden="true"></div>'
        # Состояние ячейки — иконкой (справка v242 «Systems and Cells»: Icons for each
        # cell indicate the state), текст остаётся подписью для читаемости.
        sym = {"ok": "✓", "run": "⟳", "wait": "⏳"}.get(st, "")
        chain += (f'<div class="uw-cell {st}"><b>{esc(name)}</b>'
                  f'<span>{esc(sym)} {esc(note)}</span></div>')
    ready = sum(1 for _, _, st in cells if st == "ok")
    running = sum(1 for _, _, st in cells if st == "run")
    # Лента Workbench: Project (Home-группы данных) + View (видимость панелей);
    # справка: View управляет панелями Toolbox/Properties/Messages.
    home = next((t for t in (app_data or {}).get("tabs") or [] if t.get("name") == "Home"), None)
    ribbon_app = {"title": (app_data or {}).get("title", ""),
                  "tabs": [{"name": "Project", "groups": (home or {}).get("groups") or []},
                           {"name": "View", "groups": [
                               {"name": "Panels", "buttons": [{"label": "Toolbox"},
                                                             {"label": "Properties"},
                                                             {"label": "Messages"}]}]}]}
    return (
        _titlebar((app_data or {}).get("title", "ANSYS Workbench"), m.get("title", "Workbench"),
                  m.get("icon"), base)
        + _menubar(["File", "View", "Tools", "Units", "Extensions", "Jobs", "Help"])
        + _ribbon_html(ribbon_app, base, active=0, max_groups=4, max_btns=4)
        + '<div class="uw-wb">'
        + f'<div class="uw-toolbox"><div class="uw-pane-h">Toolbox</div>'
          f'<div class="uw-tb-scroll">{tb}</div>'
          '<div class="uw-tb-foot"><span>+ Create a workflow…</span>'
          '<span>View All · Customize…</span></div></div>'
        + '<div class="uw-schematic"><div class="uw-sch-head">Project Schematic'
          '<span class="uw-mock" style="margin-left:auto">макет</span></div>'
          f'<div class="uw-sys"><div class="uw-sys-head">A: Static Structural</div>{chain}</div></div>'
        + f'<div class="uw-details">{_details("Properties of Schematic A", [("Analysis Type", "Static Structural"), ("Solver", "ANSYS MAPDL"), ("Units", "Metric (mm, N, MPa)")])}</div>'
        + "</div>"
        + _status(f"Готово: {ready} из {len(cells)} · обновляется: {running}",
                  "Metric (mm, N, MPa)")
    )


def _wb_toolbox(base):
    """Toolbox из установки: 78 систем в четырёх группах, иконки 48 px → 14 px."""
    doc = load_json(os.path.join(DATA, "toolbox.json"), {}) or {}
    systems = doc.get("systems") or []
    order = ["Analysis Systems", "Component Systems", "Custom Systems", "Design Exploration"]
    out = []
    for g in order:
        items = [s for s in systems if s.get("group") == g]
        if not items:
            continue
        rows = "".join(
            f'<div class="uw-tb-item" title="{esc(s.get("ru") or s.get("title") or "")}">'
            f'{_icon(s.get("icon"), base, 14, s.get("title") or "")}'
            f'<span>{esc(s.get("install_id") or s.get("title") or "")}</span></div>'
            for s in items)
        out.append(f'<div class="uw-tb-group">{esc(g)} · {len(items)}</div>{rows}')
    return "".join(out)


def _wb_cells():
    doc = load_json(os.path.join(DATA, "workbench-cells.json"), {}) or {}
    order = (doc.get("cells") or {}).get("_order") or []
    cells = doc.get("cells") or {}
    out = []
    for key in order:
        item = cells.get(key) or {}
        state = item.get("state", "")
        cls = "ok" if "готов" in state else ("run" if "обнов" in state else "wait")
        note = state or "ожидает"
        out.append((item.get("name", key), note, cls))
    if out:
        return out
    return [("Engineering Data", "готово", "ok"), ("Geometry", "готово", "ok"),
            ("Model", "обновляется", "run"), ("Setup", "ожидает", "wait"),
            ("Solution", "ожидает", "wait"), ("Results", "ожидает", "wait")]


def _ansys_ed(m, base, app_data):
    """Окно Engineering Data по референсу 2024 R1: две вкладки документа, Outline таблицей,
    свойства строки тремя колонками, справа — 11 библиотек-источников из данных."""
    outline = _sheet(
        ["Contents of Engineering Data", "Source", "Description"],
        [("Material", "", ""),
         ("Structural Steel", "General_Materials.xml",
          "Данные усталости при нулевом среднем напряжении — ASME BPV, разд. 8, табл. 5-110.1"),
         ("Click here to add a new material", "", "")],
        "1.1fr 1fr 1.6fr")
    # Свойства сгруппированы раскрываемыми категориями, как в окне Engineering Data:
    # строка-категория с треугольником, под ней значения.
    props = _sheet(
        ["Property", "Value", "Unit"],
        [("▾ Density", "", ""), ("Density", "7850", "kg m^-3"),
         ("▾ Coefficient of Thermal Expansion", "", ""),
         ("Coefficient of Thermal Expansion", "1.2E-05", "C^-1"),
         ("▾ Isotropic Elasticity", "", ""),
         ("Young's Modulus", "2E+11", "Pa"),
         ("Poisson's Ratio", "0.3", ""),
         ("Bulk Modulus", "1.6667E+11", "Pa"),
         ("Shear Modulus", "7.6923E+10", "Pa"),
         ("▾ Tensile Yield Strength", "", ""),
         ("Tensile Yield Strength", "2.5E+08", "Pa"),
         ("Compressive Yield Strength", "2.5E+08", "Pa"),
         ("Tensile Ultimate Strength", "4.6E+08", "Pa"),
         ("Compressive Ultimate Strength", "0", "Pa"),
         ("▾ Thermal", "", ""),
         ("Isotropic Thermal Conductivity", "60.5", "W m^-1 C^-1"),
         ("Specific Heat, Cp", "434", "J kg^-1 C^-1"),
         ("▾ Electromagnetics", "", ""),
         ("Isotropic Relative Permeability", "10000", ""),
         ("Isotropic Resistivity", "1.7E-07", "ohm m")],
        "1.5fr .7fr .9fr")
    glyph = {"загружено": "✓", "выбрано": "◉", "есть": "○"}
    libs = "".join(
        f'<div class="uw-layer" title="{esc(n)} — {esc(v)}"><i style="background:{c}"></i>'
        f'<span>{esc(n)}</span>'
        f'<span class="uw-badge" style="margin-left:auto">{glyph.get(v, "○")}</span></div>'
        for n, v, c in _ed_rows())
    return (
        _titlebar((app_data or {}).get("title", "Ansys Workbench 2024 R1"), "Engineering Data",
                  m.get("icon"), base)
        + _doctabs([("A2: Engineering Data", True), ("Engineering Data Sources", False)])
        + '<div class="uw-toolrow">'
          '<div class="uw-field"><span aria-hidden="true">⌕</span>Filter Engineering Data</div>'
          '<span class="uw-tool">Add Material</span><span class="uw-tool">Refresh</span>'
          '<span class="uw-tool">Engineering Data Sources</span></div>'
        + '<div class="uw-body uw-ed">'
        + '<div class="uw-ed-left">'
        + f'<div class="uw-pane"><div class="uw-pane-h">Outline of Schematic A2: Engineering Data</div>{outline}</div>'
        + f'<div class="uw-pane uw-ed-props"><div class="uw-pane-h">Properties of Outline Row 3: Structural Steel</div>{props}</div>'
        + "</div>"
        + f'<div class="uw-layers"><div class="uw-pane-h">Engineering Data Sources</div>{libs}</div>'
        + "</div>"
        + _status("Units: SI", "Библиотек-источников: 11", "Материал: Structural Steel")
    )


def _ed_rows():
    """Библиотеки-источники Engineering Data из данных страницы: 11 штук, статус загрузки."""
    doc = load_json(os.path.join(DATA, "deep", "engineering-data.json"), {}) or {}
    status = {"General Materials": ("загружено", "#3fb950"),
              "Magnetic B-H Curves": ("выбрано", "#58a6ff"),
              "General Nonlinear Materials": ("есть", "#d29922"),
              "GeoMechanical Materials": ("есть", "#6b7684")}
    out = []
    for sec in doc.get("sections") or []:
        if "Библиотеки" in (sec.get("title") or ""):
            for row in sec.get("rows") or []:
                name = row[0]
                out.append((name,) + status.get(name, ("есть", "#6b7684")))
            break
    return out


def _ansys_sc(m, base, app_data, scene_kind):
    """SpaceClaim Engineer по референсу: Structure слева, Layers / Options / Selection справа."""
    layers = "".join(
        f'<div class="uw-layer"><i style="background:{c}"></i><span>{esc(n)}</span></div>'
        for n, c in [("Layer0", "#58a6ff"), ("Annotations", "#3fb950"),
                     ("Dimensions", "#d29922"), ("Construction", "#6b7684")])
    return (
        _titlebar((app_data or {}).get("title", "Ansys SpaceClaim 2024 R1"), "SpaceClaim Engineer",
                  m.get("icon"), base)
        + _ribbon_html(app_data, base, active=0, max_groups=5, max_btns=4,
                       tab_names=["Design", "Display", "Measure", "Detail", "Repair",
                                  "Prepare", "Sheet Metal"])
        + '<div class="uw-body uw-cols-sc">'
        + '<div class="uw-pane"><div class="uw-pane-h">Structure</div><div class="uw-tree">'
          + _tree([("Design1", 0, False, ""), ("Components", 1, False, ""),
                   ("Bracket", 2, True, ""), ("Origin", 2, False, ""),
                   ("Planes", 2, False, ""), ("Sketch1", 2, False, ""),
                   ("Annotations", 1, False, "")])
          + '</div></div>'
        + _scene(scene_kind or "geometry", base)
        + '<div class="uw-stack">'
          + f'<div class="uw-pane"><div class="uw-pane-h">Layers</div>{layers}</div>'
          + '<div class="uw-pane"><div class="uw-pane-h">Options — активный инструмент</div>'
          + _kv([("Active tool", "Select"), ("Tolerance", "0.01 мм"),
                 ("Show preview", "on"), ("Units", "mm")]) + "</div>"
          + '<div class="uw-pane"><div class="uw-pane-h">Selection</div>'
          + _kv([("All Types", "on"), ("All bodies", "on"),
                 ("Фильтр", "Bodies с объёмом ≤ 0.702 мм³")]) + "</div>"
        + "</div></div>"
        + _status("Click an object. Double-click to select an edge loop.", "1 Body", "mm")
    )


def _ansys_dm(m, base, app_data, scene_kind):
    """DesignModeler по референсу: меню File/Create/Concept/Tools/View/Help,
    дерево B: Mesh с плоскостями и импортом, Details of Import1, статус Ready."""
    return (
        _titlebar((app_data or {}).get("title", "Ansys DesignModeler 2024 R1"), "DesignModeler",
                  m.get("icon"), base)
        + _menubar(["File", "Create", "Concept", "Tools", "Units", "View", "Help"])
        + _toolbar_groups(app_data, base, max_groups=6, max_btns=3)
        + '<div class="uw-body">'
        + '<div class="uw-pane"><div class="uw-pane-h">Tree Outline</div><div class="uw-tree">'
          + _tree([("B: Mesh", 0, False, ""), ("XYPlane", 1, False, ""),
                   ("ZXPlane", 1, False, ""), ("YZPlane", 1, False, ""),
                   ("Import1", 1, True, ""), ("7 Parts, 7 Bodies", 2, False, ""),
                   ("Extrude1", 1, False, "")])
          + '</div><div class="uw-doctabs" style="border-top:1px solid var(--uw-line)">'
          + '<div class="uw-doctab">Sketching</div><div class="uw-doctab on">Modeling</div>'
          + '</div></div>'
        + _scene(scene_kind or "geometry", base)
        + f'<div class="uw-details">{_details("Details of Import1", [("Source", "SepsisFlowcell_3_Layer.STEP"), ("Base Plane", "XYPlane"), ("Operation", "Add Material"), ("Process Solid Bodies", "Yes"), ("Process Surface Bodies", "Yes"), ("Simplify Geometry", "No"), ("Simplify Topology", "No")])}</div>'
        + "</div>"
        + _status("Ready", "No Selection", "Millimeter")
    )



def _quality_legend():
    """Шкала метрики качества сетки: в Meshing при Skewness она есть на экране."""
    return ('<div class="uw-legend" role="img" aria-label="Шкала метрики Skewness">'
            '<span class="uw-leg-hi">1,00</span>'
            '<span class="uw-leg-bar" aria-hidden="true"></span>'
            '<span class="uw-leg-lo">0,00</span>'
            '<span class="uw-leg-unit">Skewness</span></div>')


def _mesh_groups_override(app_data):
    """Группы вкладки Mesh по официальному кадру справки ANSYS v242
    (wb_sim/graphics/gds_meshing_toolbar.png): Mesh Workflow, Detect, Mesh, Preview,
    Meshing (Method, Sizing, Face Meshing, Mesh Copy, Match Control), Controls
    (Contact Sizing, Refinement, Inflation, Weld, Quad Layer, Pinch, Feature Suppress,
    Gasket, Connect, Deviation), Mesh Edit, Quality Worksheet, Metrics Display.
    В выгрузке dsactions.xml Method/Sizing/Face Meshing лежат в группе Controls —
    это было расхождение с лентой."""
    tabs = (app_data or {}).get("tabs") or []
    mesh = next((t for t in tabs if (t.get("name") or "") == "Mesh"), None)
    if not mesh:
        return None
    idx = {}
    for g in mesh.get("groups") or []:
        for b in g.get("buttons") or []:
            if b.get("icon"):
                idx.setdefault(b.get("label", ""), b["icon"])
    plan = [
        ("Mesh Workflow", ["Mesh Workflows"]),
        ("Detect", ["Feature Detection"]),
        ("Mesh", ["Update", "Generate"]),
        ("Preview", ["Surface Mesh", "Source/Target"]),
        ("Meshing", ["Method", "Sizing", "Face Meshing", "Mapped Meshing", "Mesh Copy",
                     "Match Control"]),
        ("Controls", ["Contact Sizing", "Refinement", "Inflation", "Weld", "Quad Layer",
                      "Pinch", "Feature Suppress", "Gasket", "Connect", "Deviation"]),
        ("Mesh Edit", ["Mesh Edit"]),
        ("Quality Worksheet", ["Quality Worksheet"]),
        ("Metrics Display", ["Metrics Display"]),
    ]
    return [{"name": n, "buttons": [{"label": l, "icon": idx.get(l, ""), "what": l} for l in ls]}
            for n, ls in plan]


def _ansys_mesh(m, base, app_data, scene_kind):
    # В окне сетки на ленте нет вкладок решателя (Environment, Solution и тем более
    # Random Vibration) — это набор Mechanical. Оставляем те, где живут команды сетки
    # (рецензия Gemini 10.12, п.1).
    return (
        _titlebar((app_data or {}).get("title", "ANSYS Meshing"), "Mechanical · Mesh",
                  m.get("icon"), base)
        + _ribbon_html(app_data, base, active=0, max_groups=9, max_btns=16,
                       only_tabs=("Mesh", "Selection"),
                       groups_override=_mesh_groups_override(app_data))
        + '<div class="uw-body">'
        + '<div class="uw-pane"><div class="uw-pane-h">Outline</div><div class="uw-tree">'
          # операции измельчения — внутри Mesh, Named Selections отдельной ветвью
          # (рецензия Gemini 10.12, п.2; справка: Named Selections — объект уровня Model)
          + _tree([("Mesh", 0, True, ""), ("Sizing", 1, False, ""),
                   ("Inflation", 1, False, ""), ("Body Sizing", 1, False, ""),
                   ("Face Sizing", 1, False, ""), ("Named Selections", 0, False, "")])
          + '</div></div>'
        + '<div class="uw-scene-wrap">' + _scene(scene_kind or "mesh", base)
        + _quality_legend() + "</div>"
        + f'<div class="uw-details">{_details("Details of Mesh", [("Physics Preference", "Mechanical"), ("Element Order", "Program Controlled"), ("Element Size", "4 мм"), ("Use Adaptive Sizing", "No"), ("Capture Curvature", "Yes"), ("Capture Proximity", "Yes"), ("Use Automatic Inflation", "None"), ("Mesh Metric", "None"), ("Nodes", "38 214"), ("Elements", "19 106")])}</div>'
        + "</div>"
        + _console([("ok", "Mesh: 38 214 nodes, 19 106 elements"), ("", "Quality: min 0.12 · avg 0.82"),
                    ("warn", "2 элемента ниже порога качества")])
        + _status("Сетка построена", "19 106 элементов", "No Selection")
    )


OPTS_NODES = [("Sensitivity", 0), ("MOP", 1), ("NLPQL", 2), ("Validator", 3),
              ("Robustness", 4)]


def _opts_graph():
    """Сцена optiSLang — граф процесса: узлы исследования и их порядок, а не поле МКЭ."""
    boxes, xs = [], []
    x = 14
    for name, i in OPTS_NODES:
        w = int(round(52 + 6.2 * len(name)))
        xs.append((x, w, i))
        top = 30 + (i % 2) * 54
        boxes.append(
            f'<div class="uw-node-box" style="left:{x}px;top:{top}px;width:{w}px">'
            f'<i class="uw-st" aria-hidden="true"></i><span>{esc(name)}</span></div>')
        x += w + 26
    cy = lambda i: 30 + (i % 2) * 54 + 11
    paths = []
    for a in range(len(xs) - 1):
        x1 = xs[a][0] + xs[a][1]
        x2 = xs[a + 1][0]
        paths.append(f'<path d="M{x1} {cy(xs[a][2])} C{x1 + 14} {cy(xs[a][2])}, '
                     f'{x2 - 14} {cy(xs[a + 1][2])}, {x2} {cy(xs[a + 1][2])}" '
                     f'stroke="#5f6b7a" stroke-width="1.4" fill="none"/>')
    links = ('<svg style="position:absolute;inset:0;width:100%;height:100%" aria-hidden="true">'
             + "".join(paths) + "</svg>")
    return (f'<div class="uw-view"><div class="uw-flow"><div style="position:relative;height:170px">'
            f'{links}{"".join(boxes)}</div>'
            '<div class="uw-flow-note">макет: граф процесса и числа условные</div></div></div>')


def _ansys_opts(m, base, app_data, scene_kind):
    """optiSLang по справке (Project Screen, v242): меню, панель инструментов,
    слева Wizards/Modules/Favorites/Templates, в центре Scenery, внизу Message log и Python."""
    wiz = "".join(f'<div class="uw-layer"><i style="background:#58a6ff"></i><span>{esc(w)}</span></div>'
                  for w in ["Solver wizard", "Sensitivity wizard", "Optimization wizard",
                            "Robustness wizard", "Reevaluation wizard"])
    mods = _tree([("Systems", 0, False, ""), ("Process chain elements", 1, False, ""),
                  ("Analysis", 1, False, ""), ("Advanced", 1, False, "")])
    fav = "".join(f'<div class="uw-layer"><i style="background:#3fb950"></i><span>{esc(t)}</span></div>'
                  for t in ["My Solvers", "ANSYS Workbench", "MOP Solver", "My Systems"])
    log = _sheet(["Date", "Time", "Log level", "Actor", "Message"],
                 [("10.12.2026", "03:41:02", "INFO", "MOP", "Metamodel trained: CoP 0.94"),
                  ("10.12.2026", "03:41:05", "INFO", "NLPQL", "Iteration 38, σ 176 МПа"),
                  ("10.12.2026", "03:41:07", "WARN", "Validator", "2 designs dropped as outliers")],
                 ".9fr .7fr .6fr .8fr 2fr")
    tb = "".join(f'<span class="uw-tool">{esc(t)}</span>'
                 for t in ["New", "Open", "Save", "Copy", "Paste", "Layout", "Run/Pause", "Halt"])
    # Status overview (справка v242, opti_ug_status_overview.html): таблица «узел × проект»,
    # ячейки окрашены по состоянию (белый/оранжевый/зелёный/красный/серый), внизу статистика.
    цвет = {"ok": "rgba(63,185,80,.22)", "run": "rgba(232,179,45,.25)",
            "err": "rgba(248,81,73,.22)", "skip": "rgba(107,118,132,.25)", "": ""}
    st_rows = [("D1", "ok", "ok", "ok", "ok"), ("D2", "ok", "ok", "run", ""),
               ("D3", "ok", "err", "ok", "ok"), ("D4", "ok", "ok", "skip", "ok"),
               ("D5", "run", "", "", "")]
    st = ('<div class="uw-sheet" style="grid-template-columns:.5fr 1fr 1fr 1fr 1fr">'
          '<div class="uw-srow uw-shead"><span>Design</span><span>MOP</span>'
          '<span>NLPQL</span><span>Validator</span><span>Robustness</span></div>')
    for did, *cells in st_rows:
        st += ('<div class="uw-srow"><span>' + esc(did) + "</span>"
               + "".join(f'<span style="background:{цвет[c]};border-radius:2px">{esc(c and {"ok":"OK","run":"RUN","err":"FAIL","skip":"—"}[c] or "")}</span>'
                         for c in cells) + "</div>")
    st += '</div>'
    return (
        _titlebar("Ansys optiSLang 2024 R1", "optiSLang 4",
                  m.get("icon"), base)
        + _doctabs([("oscillator", False), ("Scenery", True)], active=1)
        + _menubar(["File", "Edit", "Project", "View", "Help"])
        + f'<div class="uw-toolrow">{tb}</div>'
        + '<div class="uw-body uw-opts">'
        + '<div class="uw-stack" style="border-left:none;border-right:1px solid var(--uw-line)">'
          + f'<div class="uw-pane"><div class="uw-pane-h">Wizards</div>{wiz}</div>'
          + '<div class="uw-pane"><div class="uw-pane-h">Modules · F8 — поиск</div>'
            f'<div class="uw-tree">{mods}</div></div>'
          + f'<div class="uw-pane"><div class="uw-pane-h">Favorites</div>{fav}</div>'
          + '<div class="uw-pane"><div class="uw-pane-h">Templates</div>'
            '<div class="uw-layer"><span>Шаблонов нет</span></div></div>'
        + "</div>"
        + '<div class="uw-right">'
          + _opts_graph()
          + f'<div class="uw-pane" style="max-height:146px;overflow:auto"><div class="uw-pane-h">Status overview · D3 NLPQL · 00:12:41 · OK / RUN / FAIL / —</div>{st}</div>'
          + f'<div class="uw-pane" style="max-height:96px;overflow:auto"><div class="uw-pane-h">Message log</div>{log}</div>'
          + '<div class="uw-pane"><div class="uw-pane-h">Python</div>'
            '<div class="uw-field" style="font-family:monospace">&gt;&gt;&gt; import optislang</div></div>'
        + "</div>"
        + "</div>"
        + _status("Left-click to select nodes. Double-click to edit a node.", "CoP 0.94",
                  "38 итераций")
    )


def _ansys_fluent(m, base, app_data, scene_kind):
    """Fluent по ANSYS Help 1.1 (GUI Components): лента с вкладками Domain / Physics /
    User-Defined / Solution / Results / View, слева Outline View с полем фильтра,
    справа Task Page, снизу консоль."""
    tree = _tree([("Setup", 0, False, ""), ("General", 1, False, ""), ("Models", 1, False, ""),
                  ("Materials", 1, False, ""), ("Cell Zone Conditions", 1, False, ""),
                  ("Boundary Conditions", 1, False, ""), ("inlet", 2, False, ""),
                  ("outlet", 2, True, ""), ("wall", 2, False, ""),
                  ("Mesh Interfaces", 1, False, ""), ("Dynamic Mesh", 1, False, ""),
                  # Solution — верхняя ветвь того же уровня, Methods внутри Solution
                  # (справка 1.1 Outline View; рецензия Perplexity 11.12).
                  ("Solution", 0, False, ""), ("Methods", 1, False, ""),
                  ("Controls", 1, False, ""), ("Monitors", 1, False, ""),
                  ("Report Definitions", 1, False, ""), ("Initialization", 1, False, ""),
                  ("Run Calculation", 1, False, ""),
                  ("Results", 0, False, ""), ("Graphics", 1, False, ""),
                  ("Plots", 1, False, ""), ("Animations", 1, False, ""),
                  ("Reports", 1, False, "")])
    only = ("Domain", "Physics", "User-Defined", "Solution", "Results", "View", "Parallel",
            "Design", "Parametric", "Learning and Support", "Transient Postprocessing")
    tab_names = [t.get("name", "") for t in (app_data or {}).get("tabs") or []
                 if t.get("name", "") in only]
    return (
        _titlebar((app_data or {}).get("title", "Ansys Fluent 2024 R1"), "Fluent · стационарный поток",
                  m.get("icon"), base)
        + _ribbon_html(app_data, base, active=0, max_groups=7, max_btns=8,
                       tab_names=tab_names,
                       only_tabs=("Domain", "Physics", "User-Defined", "Solution",
                                  "Results", "View", "Parallel", "Design", "Parametric",
                                  "Learning and Support", "Transient Postprocessing"))
        + '<div class="uw-body uw-cols-3r">'
        + '<div class="uw-pane"><div class="uw-pane-h">Outline View</div>'
          '<div class="uw-toolrow" style="border:0"><div class="uw-field">Filter Text</div></div>'
          f'<div class="uw-tree">{tree}</div></div>'
        + '<div class="uw-view" style="display:flex;flex-direction:column">'
          # Шкала поля уже нарисована в самой сцене (viewport_html: |v| 0…12 м/с), вторая
          # легенда была бы дублем с другим диапазоном (проверка 11.12 по снимку).
          f'<div style="flex:1;min-height:0">{viewport_html(scene_kind or "flow", base)}</div>'
          + '<div class="uw-console" style="font-family:ui-monospace,Consolas,monospace">'
            '<div class="mono">iter&nbsp; continuity&nbsp; x-velocity&nbsp; y-velocity&nbsp; z-velocity&nbsp; k&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; epsilon&nbsp;&nbsp; time/iter</div>'
            '<div class="ok">&nbsp;248&nbsp; 1.2e-05&nbsp;&nbsp;&nbsp;&nbsp; 3.4e-06&nbsp;&nbsp;&nbsp;&nbsp; 2.9e-06&nbsp;&nbsp;&nbsp;&nbsp; 1.1e-07&nbsp;&nbsp;&nbsp;&nbsp; 4.1e-05&nbsp; 3.8e-05&nbsp; 0:00:12</div>'
            '<div>Mass Flow Rate (kg/s): inlet 12.4 · outlet −12.4</div>'
            '<div class="warn">Reversed flow on 3 faces (outlet).</div></div></div>'
        + f'<div class="uw-details">{_details("Task Page · Boundary Conditions — outlet", [("Type", "pressure-outlet"), ("Gauge Pressure", "0 Pa"), ("Backflow Direction", "Normal to Boundary"), ("Turbulence", "Intensity 5 %, D_h 40 мм")])}</div>'
        + "</div>"
        + _status("Итерация 248 · continuity 1.2e-05", "3D", "double precision")
    )


# --------------------------------------------------------------- KiCad окна

KICAD_MENUS = ["File", "Edit", "View", "Place", "Route", "Inspect", "Tools", "Preferences", "Help"]
# У схемного и символьного редакторов пункта Route нет: трассировка — работа платы
KICAD_MENUS_SCH = ["File", "Edit", "View", "Place", "Inspect", "Tools", "Preferences", "Help"]


def _kicad_common(m, base, app_data, layout_kind):
    title = KICAD_TITLE.get(layout_kind, (app_data or {}).get("title", "KiCad"))
    return _titlebar(title, m.get("title", ""), "kicad/", base)


def _toolbar_groups(app_data, base, max_groups=8, max_btns=3, drop=()):
    """Панель инструментов по данным установленной программы: группы и подписи.

    KiCad и KNIME держат команды не в ленте с вкладками, а в панели с
    разделителями: File | Edit | View | Place … Группы берутся из первого
    раздела data/ribbon (у KiCad он один на редактор, у KNIME — Workbench).
    Плоский список из 12 кнопок терял и подписи групп, и деление по смыслу
    (находки R5 №3, №4, №5).
    """
    tabs = (app_data or {}).get("tabs") or []
    if not tabs:
        return ""
    all_groups = [g for g in (tabs[0].get("groups") or [])
                  if (g.get("name") or "") not in drop]
    tl = (_CURRENT_TARGET or "").strip().lower()

    def is_t(label):
        a = str(label or "").strip().lower()
        return bool(a and tl and (a == tl or a.startswith(tl) or tl.startswith(a)))

    if tl:
        for gi, g in enumerate(all_groups):
            if any(is_t(b.get("label")) for b in (g.get("buttons") or [])):
                max_groups = min(14, max(max_groups, gi + 1))
                break
    groups = all_groups[:max_groups]
    if tl:
        have = any(is_t(b.get("label")) for g in groups for b in (g.get("buttons") or []))
        if not have:
            found = None
            for g in all_groups:
                for b in g.get("buttons") or []:
                    if is_t(b.get("label")):
                        found = b
                        break
                if found:
                    break
            groups = list(groups) + [{"name": _CURRENT_GROUP or "Модуль",
                                      "buttons": [found or {"label": _CURRENT_TARGET,
                                                            "icon": "", "what": ""}]}]
    out = []
    for g in groups:
        all_btns = g.get("buttons") or []
        keep = max_btns
        for bi, b in enumerate(all_btns):
            if is_t(b.get("label")) and bi >= keep:
                keep = bi + 1
        buttons = all_btns[:keep]
        # Панель инструментов в KiCad и KNIME — иконки с подсказкой. Текстовых подписей
        # групп под иконками в KiCad 9 нет (официальный снимок 9.0: панели без подписей),
        # поэтому подпись спрятана визуально (uw-sr), а в DOM остаётся для прибора и
        # чтения с экрана; группы разделены вертикальными линиями.
        inner = "".join(
            f'<span class="uw-btn uw-btn-ico{" on" if is_t(b.get("label")) else ""}"'
            f'{" aria-current=\"true\"" if is_t(b.get("label")) else ""}'
            f' title="{esc(b.get("label", ""))}'
            f'{(" — " + esc(b.get("what"))) if b.get("what") else ""}" '
            f'role="img" aria-label="{esc(b.get("label", ""))}">'
            f'{_icon(b.get("icon"), base, 16, b.get("label", ""))}</span>'
            for b in buttons)
        out.append(f'<div class="uw-group"><div class="uw-btns">{inner}</div>'
                   f'<div class="uw-glabel uw-sr">{esc(g.get("name", ""))}</div></div>')
    return (f'<div class="uw-ribbon uw-toolbar"><div class="uw-groups" style="height:62px" '
            f'tabindex="0" role="toolbar" aria-label="Панель инструментов">'
            f'{"".join(out)}</div></div>')


def _layers(rows):
    """Панель слоёв. Первая строка — активный слой: в KiCad он подсвечен."""
    out = []
    for i, (n, v, c) in enumerate(rows):
        cls = "uw-layer act" if i == 0 else "uw-layer"
        out.append(f'<div class="{cls}"><i style="background:{c}"></i><span>{esc(n)}</span>'
                   f'<span class="uw-badge" style="margin-left:auto">{esc(v)}</span></div>')
    return '<div class="uw-pane-h">Слои</div>' + "".join(out)


KICAD_LAYERS = [("F.Cu · сигнал", "L1", "#c83434"), ("In1.Cu · земля", "L2", "#2b6cb0"),
                ("In2.Cu · питание", "L3", "#2b6cb0"), ("B.Cu · сигнал", "L4", "#2f855a"),
                ("F.Silkscreen", "", "#e2e8f0"), ("Edge.Cuts", "", "#e8b32d")]


KICAD_UNITS = ("in", "mil", "mm")


def _kicad_units(active="mm"):
    """Левая полоса единиц KiCad: in / mil / mm, активная подсвечена."""
    rows = "".join(f'<span class="uw-unit{" on" if u == active else ""}">{esc(u)}</span>'
                   for u in KICAD_UNITS)
    return f'<div class="uw-units" role="toolbar" aria-label="Единицы">{rows}</div>'


def _kicad_sch(m, base, app_data):
    return (
        _titlebar(KICAD_TITLE["sch"], m.get("title", "Schematic Editor"), "kicad/", base)
        + _menubar(KICAD_MENUS_SCH)
        + _toolbar_groups(app_data, base, max_groups=8, max_btns=3)
        + '<div class="uw-body uw-cols-sch">'
        + _kicad_units()
        + _scene("sch", base)
        + '<div class="uw-details">'
        + _details("Symbol Properties", [("Reference", "U1"), ("Value", "LM358"),
                                         ("Footprint", "Package_SO:SOIC-8"), ("Datasheet", "LM358.pdf"),
                                         ("Description", "Dual operational amplifier"),
                                         ("Keywords", "opamp dual 1MHz"),
                                         ("Sim.*", "Spice_Model: LM358")])
        + '</div>'
        + _kicad_rtools(base)
        + "</div>"
        + _status("Ref: U1 · Value: LM358 · Name: U · Lib: Device",
                  "Z 1.93", "X 118,42  Y 52,07", "grid 1.27", "mm")
    )



KICAD_RTOOLS = [("kicad/add_tracks_16.png", "Провести дорожку"),
                ("kicad/add_via_16.png", "Переходное отверстие"),
                ("kicad/add_zone_16.png", "Медный полигон"),
                ("kicad/add_graphical_polygon_16.png", "Графический многоугольник"),
                ("kicad/add_aligned_dimension_16.png", "Размер"),
                ("kicad/add_textbox_16.png", "Текст")]


def _kicad_rtools(base):
    """Вертикальная панель черчения справа: без неё окно редактора платы
    выглядит недоделанным (рецензия Gemini 10.12, п.7)."""
    items = "".join(f'<span class="uw-rtool" title="{esc(t)}">{_icon(ref, base, 16, t)}</span>'
                    for ref, t in KICAD_RTOOLS)
    return f'<div class="uw-rtools" role="toolbar" aria-label="Инструменты черчения">{items}</div>'


KICAD_CONTROLS = [("F.Cu (PgUp)", "активный слой"), ("Track: 0.25 мм", "ширина дорожки"),
                  ("Via: 0.6/0.3 мм", "переходное отверстие"), ("Grid: 0.25 мм", "шаг сетки"),
                  ("Zoom Auto", "масштаб")]


def _kicad_controls(items=None, label="Параметры платы"):
    """Строка выпадающих списков под меню: слой, дорожка, переходное отверстие, сетка, масштаб.
    В PCB Editor это первые элементы после меню (референс KiCad_V6_PCB.png). У Footprint
    Editor референс (kicad_fpeditor_ui.png) показывает два списка — Grid 0.0500 mm и Zoom
    Auto; у Symbol Editor — один Unit A (kicad_symeditor_ui.png).
    """
    items = items if items is not None else KICAD_CONTROLS
    return (f'<div class="uw-controls" role="toolbar" aria-label="{esc(label)}">'
            + "".join(f'<span class="uw-select" title="{esc(h)}">{esc(t)}<b aria-hidden="true">▾</b></span>'
                      for t, h in items) + "</div>")


def _kicad_pcb(m, base, app_data):
    return (
        _titlebar(KICAD_TITLE["pcb"], m.get("title", "PCB Editor"), "kicad/", base)
        + _menubar(KICAD_MENUS)
        + _toolbar_groups(app_data, base, max_groups=8, max_btns=3)
        + _kicad_controls()
        + '<div class="uw-body uw-cols-pcb">'
        + _kicad_rtools(base)
        + _scene("pcb", base)
        + '<div class="uw-appearance">'
          + '<div class="uw-doctabs" style="padding:2px 4px 0">'
          + '<div class="uw-doctab on">Layers</div><div class="uw-doctab">Objects</div>'
          + '<div class="uw-doctab">Nets</div></div>'
          + f'<div class="uw-layers">{_layers(KICAD_LAYERS)}</div>'
          + '<div class="uw-pane-h">Layer Display Options</div>'
          + _kv([("Inactive layers (H)", "Normal"), ("Flip board view", "off"),
                 ("Presets (Ctrl+Tab)", "—")])
          + '<div class="uw-pane-h">Selection Filter</div>'
          + _kv([("All items", "on"), ("Footprints", "on"), ("Tracks", "on"),
                 ("Vias", "on"), ("Zones", "off")])
        + "</div></div>"
        # Строка состояния KiCad 9 (официальный снимок docs.kicad.org/9.0/en/pcbnew/
        # images/pcbnew_user_interface.png): слева счётчики Pads · Vias · Track Segments ·
        # Nodes · Nets · Unrouted, затем zoom Z, координаты, сетка по X и Y, единицы,
        # сообщение о выборе. Подписей под иконками панелей в KiCad нет — группы отделены
        # линиями, подписи спрятаны визуально (uw-sr) и остаются для чтения с экрана.
        + _status("Pads 42 · Vias 118 · Track Segments 486 · Nets 37 · Unrouted 0",
                  "Z 20.9", "X 118,42  Y −52,07", "grid X 0.25  Y 0.25", "mm", "Select item(s)")
    )


def _kicad_fp(m, base, app_data):
    return (
        _titlebar(KICAD_TITLE["fp"], m.get("title", "Footprint Editor"), "kicad/", base)
        + _menubar(KICAD_MENUS_SCH)
        # В Footprint Editor нет трассировки: группа Route принадлежит плате
        # (референс kicad_fpeditor_ui.png — в меню редактора посадочного места Route нет).
        + _toolbar_groups(app_data, base, max_groups=8, max_btns=3, drop=("Route",))
        + _kicad_controls([("F.Cu", "активный слой"), ("Grid: 0.05 мм", "шаг сетки"),
                           ("Zoom Auto", "масштаб")], "Параметры посадочного места")
        + '<div class="uw-body uw-cols-fp">'
        + _kicad_units()
        + '<div class="uw-pane"><div class="uw-pane-h">Посадочное место</div><div class="uw-tree">'
          + _tree([("SOIC-8_3.9x4.9mm_P1.27mm", 0, True, ""), ("Pads 1–8", 1, False, ""),
                   ("F.SilkS", 1, False, ""), ("F.Fab", 1, False, ""), ("F.CrtYd", 1, False, "")])
          + "</div></div>"
        + _scene("footprint", base)
        + f'<div class="uw-layers">{_layers([("F.Cu", "L1", "#c83434"), ("F.Paste", "", "#8b98a8"), ("F.Mask", "", "#8b98a8"), ("F.SilkS", "", "#e2e8f0"), ("F.Fab", "", "#e8b32d")])}</div>'
        + "</div>"
        + _status("Z 4.00", "X 0,00  Y 0,00", "grid 0.05", "mm", "8 площадок")
    )


def _kicad_sym(m, base, app_data):
    return (
        _titlebar(KICAD_TITLE["sym"], m.get("title", "Symbol Editor"), "kicad/", base)
        + _menubar(KICAD_MENUS_SCH)
        + _toolbar_groups(app_data, base, max_groups=8, max_btns=3)
        + _kicad_controls([("Unit A", "блок символа")], "Параметры символа")
        + '<div class="uw-body uw-cols-sch">'
        + _kicad_units()
        + _scene("symbol8", base)
        + f'<div class="uw-details">{_details("Symbol Properties", [("Name", "LM358"), ("Library", "Amplifier_Operational"), ("Pins", "8"), ("Units", "2")])}</div>'
        + "</div>"
        + _status("Z 2.50", "X 0,00  Y 0,00", "grid 1.27", "mm", "8 выводов")
    )


# ----------------------------------------------------------------- KNIME окно

KNIME_NODES = [
    ("Excel Reader", "knime/org_knime_ext_poi_node_readsheets_xlssheetreader_png.png", "ok"),
    ("Missing Value", "knime/org_knime_base_node_preproc_missingval_missing_png.png", "ok"),
    ("Column Filter", "knime/org_knime_base_node_preproc_filter_column_columnfilter_png.png", "ok"),
    ("Decision Tree Learner", "knime/org_knime_base_node_mine_decisiontree2_learner_dectree_png.png", "ok"),
    # Предиктор между обучением и Scorer: в KNIME Scorer принимает данные и предсказание,
    # напрямую из Learner он не получает таблицу (рецензия Gemini 11.12, п.5).
    ("Decision Tree Predictor", "", "ok"),
    ("Scorer", "knime/org_knime_base_node_mine_scorer_scorer_png.png", "ok"),
]
KNIME_STEP_X = 12         # левый край первого узла (порт выступает на 10 px)
KNIME_GAP = 12            # зазор между узлами
KNIME_ROW_Y = 45          # высота ряда в рабочем поле
KNIME_NODE_H = 22


def _knime_w(label):
    """Ширина плашки узла. Замер в браузере (10.12): подпись при 10 px — 4,6 px
    на литера, служебная часть (точка 7 + зазор 4 + иконка 14 + зазор 4 +
    отступы 12 + рамка 2) — 43 px. Берём 53 + 4,6·len: запас 10 px на
    широкие литеры. Было 34 + 5,55·len — подпись упиралась в край (Gemini, п.4)."""
    return int(round(48 + 4.6 * len(label)))


def _knime_flow(base, target="", nodes=None):
    """Поток KNIME двумя рядами: чтение–подготовка сверху, модель и оценка снизу.
    Один ряд из шести узлов занимал 766 px и не помещался рядом с панелью Outline
    и консолью (холст 538 px при окне 990): панель приходилось прятать, и в макете
    не было ни Outline, ни консоли. Два ряда по три узла — 490 px, панель справа
    видна (замер 11.12)."""
    nodes = nodes or KNIME_NODES
    # Ряды по три узла: при добавленном целевом узле (8 узлов) четвёртый узел
    # второго ряда уходил за правый край холста (замер 12.12: Scorer обрезан).
    rows = [nodes[i:i + 3] for i in range(0, len(nodes), 3)]
    boxes, geo = [], []
    for ri, row in enumerate(rows):
        x = KNIME_STEP_X
        y = KNIME_ROW_Y + ri * (KNIME_NODE_H + 34)
        coords = []
        for name, ref, state in row:
            w = _knime_w(name)
            coords.append((x, w))
            hi = " hi" if target and name.strip().lower() == target.strip().lower() else ""
            boxes.append(
                f'<div class="uw-node-box st-{state}{hi}" style="left:{x}px;top:{y}px;width:{w}px">'
                f'<i class="uw-st" aria-hidden="true"></i>{_icon(ref, base, 14, name)}'
                f'<span>{esc(name)}</span></div>')
            x += w + KNIME_GAP
        geo.append((coords, y))
    # горизонтальные связи внутри ряда + вертикальный переход со первого ряда на второй
    paths = []
    for coords, y in geo:
        cy = y + KNIME_NODE_H // 2
        for i in range(len(coords) - 1):
            x1 = coords[i][0] + coords[i][1]
            x2 = coords[i + 1][0]
            paths.append(f'<path d="M{x1} {cy} H{x2}" stroke="#5f6b7a" stroke-width="1.4" fill="none"/>')
    # Переход между рядами: от последнего узла ряда к первому узлу следующего.
    for ri in range(len(geo) - 1):
        last_x, last_w = geo[ri][0][-1]
        first2_x, first2_w = geo[ri + 1][0][0]
        down_x = last_x + last_w // 2
        in_x = first2_x + first2_w // 2
        y1 = geo[ri][1] + KNIME_NODE_H
        y2 = geo[ri + 1][1]
        mid_y = (y1 + y2) // 2
        paths.append(f'<path d="M{down_x} {y1} V{mid_y} H{in_x} V{y2 - 8}" stroke="#5f6b7a" '
                     f'stroke-width="1.4" fill="none" marker-end="url(#uw-arr)"/>')
    links = ('<svg style="position:absolute;inset:0;width:100%;height:100%" aria-hidden="true">'
             '<defs><marker id="uw-arr" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" '
             'orient="auto"><path d="M0 0 L8 4 L0 8 z" fill="#5f6b7a"/></marker></defs>'
             + "".join(paths) + "</svg>")
    return (f'<div class="uw-flow"><div style="position:relative;height:100%;min-height:{max(170, len(rows) * 68)}px">'
            f'{links}{"".join(boxes)}</div></div>')


def _knime(m, base, app_data):
    cats = [("I/O", ["Excel Reader", "CSV Reader", "Table Writer"]),
            ("Manipulation", ["Joiner", "Missing Value", "Column Filter"]),
            ("Analytics", ["Decision Tree Learner", "k-Means", "PCA"]),
            ("Views", ["Scatter Plot", "Bar Chart"])]
    # Иконки узлов в репозитории: берём файл из набора KNIME по имени узла;
    # где файла нет — буквенный знак (тот же _icon). Точки вместо пиктограмм
    # читались как «список без иконок» (рецензия Gemini 10.12, п.5).
    # Целевой узел модуля должен быть в потоке: иначе на странице Row Filter
    # подсвечивать нечего, а поток заканчивается Column Filter.
    tgt = (_CURRENT_TARGET or "").strip()
    nodes = list(KNIME_NODES)
    if tgt and all(tgt.lower() != n.lower() for n, _r, _s in nodes):
        ref = ""
        for _t in (app_data or {}).get("tabs") or []:
            for _g in _t.get("groups") or []:
                for _b in _g.get("buttons") or []:
                    if (_b.get("label") or "").strip().lower() == tgt.lower() and _b.get("icon"):
                        ref = _b["icon"]
                        break
                if ref:
                    break
            if ref:
                break
        nodes.insert(2, (tgt, ref, "ok"))
    known = {n: r for n, r, _ in nodes}

    def _repo_icon(name):
        ref = known.get(name, "")
        if not ref:
            slug = name.lower().replace(" ", "_")
            guess = f"knime/org_knime_base_node_preproc_{slug}_{slug}_png.png"
            ref = guess if icon_ok(guess) else ""
        return _icon(ref, base, 12, name)

    repo = "".join(
        f'<div class="uw-repo-cat">{esc(c)}</div>' + "".join(
            f'<div class="uw-node">{_repo_icon(n)}<span>{esc(n)}</span></div>' for n in items)
        for c, items in cats)
    return (
        _titlebar((app_data or {}).get("title", "KNIME Analytics Platform"),
                  (m.get("title", "Workbench") or "Workbench"),
                  m.get("icon"), base)
        + _menubar(["File", "Edit", "View", "Node", "Analytics", "Help"])
        + _toolbar_groups(app_data, base, max_groups=8, max_btns=3)
        + (lambda _e: f'<div class="uw-loc"><span>Где узел:</span> Node Repository → '
           f'{esc(_e.get("group") or "—")} → <b>{esc(tgt or _e.get("button") or "—")}</b></div>')(
            ribbon_map().get(m.get("id") or "") or {})
        + '<div class="uw-body">'
        + f'<div class="uw-repo"><div class="uw-pane-h">KNIME Explorer</div>'
          f'<div class="uw-repo-list" style="border-bottom:1px solid var(--uw-line);padding:4px 0 6px">'
          f'<div class="uw-node sel"><i class="uw-st" aria-hidden="true"></i>'
          f'<span>LOCAL · испытания_опоры</span></div>'
          f'<div class="uw-node"><span style="padding-left:16px">Workflow</span></div>'
          f'<div class="uw-node"><span style="padding-left:16px">Data</span></div></div>'
          f'<div class="uw-pane-h">Node Repository</div>'
          f'<div class="uw-repo-search"><span class="uw-ph">Search starter nodes</span></div><div class="uw-repo-list">{repo}</div></div>'
        + _knime_flow(base, tgt, nodes)
        + '<div class="uw-pane" style="border-left:1px solid var(--uw-line);border-right:0">'
          '<div class="uw-tabsline"><b>Outline</b><span>Description</span><span>Console</span></div>'
          # Outline — дерево узлов потока (ТЗ: node repository, workflow editor, консоль,
          # outline). Было: сводка счётчиков вместо дерева.
          + '<div class="uw-tree" style="padding:4px 6px;border-bottom:1px solid var(--uw-line)">'
          + "".join(f'<div class="uw-trow{(" sel" if _CURRENT_TARGET and n.strip().lower() == _CURRENT_TARGET.strip().lower() else "")}" style="display:flex;gap:6px;align-items:center">'
                    f'<i class="uw-st" aria-hidden="true"></i><span>{esc(n)}</span></div>'
                    for n, _r, _s in nodes)
          + '</div>'
          + _kv([("Узлов", str(len(nodes))), ("Связей", str(len(nodes) - 1)),
                 ("Строк", "1 284"), ("Признаков", "12")])
          + '<div class="uw-console" style="height:118px;border-top:1px solid var(--uw-line)">'
            '<div class="ok">INFO  Workflow loaded: испытания_опоры</div>'
            '<div>INFO  Excel Reader: 1 284 rows × 12 columns</div>'
            '<div class="ok">INFO  Column Filter: 12 → 9 columns</div>'
            '<div class="warn">WARN  Missing Value: 14 cells imputed</div>'
            '<div class="ok">INFO  Decision Tree: depth 6, 38 nodes</div></div>'
          + "</div>"
        + "</div>"
        # Нижняя панель данных KNIME 5.x: вкладка таблицы и переменные потока
        # (референс Knime_5.2_GUI.png: «1: Concatenated table», «Flow Variables»).
        + '<div class="uw-knime-bottom"><div class="uw-tabsline"><b>1: Column Filter — result</b>'
          '<span>Console</span><span>Node Monitor</span>'
          '<span class="uw-sp">Rows: 3 · Columns: 3</span></div>'
        + _sheet(["RowID", "Item", "Amount"],
                 [("Row0", "Подшипник 6204", "1 240"), ("Row1", "Втулка", "860"),
                  ("Row2", "Опора", "2 100")], ".6fr 1.6fr .8fr")
        + "</div>"
        + _status("Выполнено · %d узлов" % len(KNIME_NODES), "1.8 с", "Workflow: испытания_опоры")
    )


# ------------------------------------------------------------------- сборка

_MAP = None


def ribbon_map():
    """Модуль → {app, tab, group, button}: снято из установленных программ."""
    global _MAP
    if _MAP is None:
        try:
            with open(os.path.join(DATA, "ribbon-map.json"), encoding="utf-8") as f:
                _MAP = json.load(f) or {}
        except (OSError, ValueError):
            _MAP = {}
    return _MAP


def _find_target(app_data, tab, button):
    """(индекс вкладки, группа, кнопка) для целевой кнопки модуля."""
    tabs = (app_data or {}).get("tabs") or []
    if not tabs:
        return 0, None, None
    tab = (tab or "").strip().lower()
    button = (button or "").strip().lower()
    order = list(range(len(tabs)))
    if tab:
        order.sort(key=lambda i: 0 if str(tabs[i].get("name", "")).strip().lower() == tab else 1)
    for i in order:
        for g in tabs[i].get("groups") or []:
            for b in g.get("buttons") or []:
                if str(b.get("label", "")).strip().lower() == button:
                    return i, g, b
    return order[0], None, None


def _generic_window(product, m, base, app_data, module_id):
    """Окно модуля без отдельного профиля: лента из данных установленной программы,
    целевая кнопка модуля выделена, остальные приглушены (требование владельца:
    видно, где кнопка стоит относительно соседних)."""
    entry = ribbon_map().get(module_id) or {}
    target = entry.get("button") or ""
    tab_name = entry.get("tab") or ""
    active, group, btn = _find_target(app_data, tab_name, target)
    title = m.get("title") or module_id
    app_title = (app_data or {}).get("title") or {
        "ansys": "ANSYS", "kicad": "KiCad", "knime": "KNIME"}.get(product, product)

    ribbon = _ribbon_html(app_data, base, active=active, max_groups=7, max_btns=4,
                          target=target or (btn or {}).get("label"))
    what = (btn or {}).get("what") or ""
    gname = (group or {}).get("name") or entry.get("group") or "—"
    tname = (tab_name or ((app_data or {}).get("tabs") or [{}])[active].get("name", "")) or "—"
    # Заголовок окна: «KiCad 9.0.3 — GerbView», а не «PCB Editor · GerbView».
    head_title = str(app_title).split(" — ")[0] if " — " in str(app_title) else app_title

    # Дерево: оболочка модуля → его узлы. Имена узлов условные, это макет.
    tree = _tree([(title, 0, False, ""),
                  ("Geometry", 1, False, ""),
                  ("Model", 1, True, ""),
                  ("Mesh", 2, False, ""),
                  ("Setup", 2, False, ""),
                  ("Solution", 1, False, ""),
                  ("Results", 1, False, "")])

    # Где кнопка — отдельной строкой под лентой: это пояснение к макету, а не
    # свойство объекта в панели Details.
    loc = (f'<div class="uw-loc"><span>Где кнопка модуля:</span> '
           f'{esc(tname)} → {esc(gname)} → <b>{esc(target or "—")}</b>'
           + (f' · {esc(what)}' if what else "") + "</div>")

    pairs = [("Пакет", str(app_title)),
             ("Раздел", tname),
             ("Группа", gname)]
    if what:
        pairs.append(("Что делает", (what[:110] + "…") if len(what) > 110 else what))
    doc = _doc_pairs(product, module_id, limit=2)
    pairs += doc
    pairs = pairs[:6]

    field = (f'<div class="uw-gen-field"><div class="uw-gen-title">{esc(title)}</div>'
             f'<div class="uw-gen-sub">поле модели · макет, числа условные</div>'
             f'<div class="uw-gen-frame"></div></div>')

    return (
        _titlebar(head_title, title, m.get("icon"), base)
        + _menubar(["File", "Edit", "View", "Units", "Tools", "Help"])
        + ribbon
        + loc
        + '<div class="uw-body uw-cols-gen">'
        + f'<div class="uw-pane"><div class="uw-pane-h">Outline</div>{tree}</div>'
        + field
        + f'<div class="uw-pane"><div class="uw-pane-h">Свойства</div>'
          f'{_kv(pairs)}</div>'
        + "</div>"
        + _status(f"{tname} · {gname} · {target or '—'}", "макет", "готово")
    )


RENDER = {
    "mech": _ansys_mech,
    "wb": _ansys_workbench,
    "ed": _ansys_ed,
    "sc": _ansys_sc,
    "dm": _ansys_dm,
    "mesh": _ansys_mesh,
    "opts": _ansys_opts,
    "fluent": _ansys_fluent,
    "sch": _kicad_sch,
    "pcb": _kicad_pcb,
    "fp": _kicad_fp,
    "sym": _kicad_sym,
    "knime": _knime,
}


def window(product, module_id, base="../../", m=None):
    global _CURRENT_TARGET, _CURRENT_GROUP
    m = m or {}
    entry = ribbon_map().get(module_id) or {}
    _CURRENT_TARGET = entry.get("button") or ""
    _CURRENT_GROUP = entry.get("group") or ""
    prof = profile_for(product, module_id)
    # Все страницы KNIME собираются окном KNIME (поток узлов, репозиторий,
    # описание), а не общим шаблоном с лентой Environment и Units из ANSYS:
    # смешение контекстов ловила рецензия 12.12.
    if not prof and product == "knime":
        prof = ("knime", "knime", "knime")
    if not prof:
        # Модуль без отдельного профиля: окно собирается из данных установленной
        # программы (лента, вкладка, группа, кнопка модуля). Это снимает старую
        # сцену-заготовку «Лента приложения не описана» со 113 страниц.
        app_key = entry.get("app") or ""
        app_data = (ribbon(product) or {}).get("apps", {}).get(app_key)
        if not app_data:
            return ""
        inner = _generic_window(product, m, base, app_data, module_id)
        label = f"Макет окна {app_data.get('title') or product}"
        if (m.get("title") or "").strip():
            label += f" · {m['title'].strip()}"
        return (f'<div class="uw uw-win-gen" role="group" aria-label="{esc(label)}">'
                f'{inner}</div>')
    app_key, layout, scene_kind = prof
    app_data = (ribbon(product) or {}).get("apps", {}).get(app_key)
    if scene_kind is None:
        scene_kind = {"structural": "plate", "thermal": "thermal", "modal": "modal",
                      "explicit": "explicit", "hydro": "flow", "em": "circuit",
                      "optimization": "chart", "mesh": "mesh", "apdl": "dialog"}.get(
            mech_class(module_id, m.get("title", "")), "plate")
    fn = RENDER.get(layout)
    if not fn:
        return ""
    if layout in ("sc", "dm", "mesh", "opts", "fluent"):
        inner = fn(m, base, app_data, scene_kind)
    elif layout == "mech":
        inner = fn(m, base, app_data, scene_kind, m.get("title", "Mechanical"))
    else:
        inner = fn(m, base, app_data)
    note = ('<p class="uw-note">Узкий экран: лента листается вбок, часть панелей скрыта. '
            'Полный вид — при ширине окна от 900 px.</p>')
    app_title = (app_data or {}).get("title") or {
        "ansys": "ANSYS", "kicad": "KiCad", "knime": "KNIME"}.get(product, product)
    label = f"Макет окна {app_title}"
    if (m.get("title") or "").strip():
        label += f" · {m['title'].strip()}"
    return (f'<div class="uw uw-win-{layout}" role="group" aria-label="{esc(label)}">'
            f'{inner}{note}</div>')
