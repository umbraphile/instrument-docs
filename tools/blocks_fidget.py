"""Фиджет-игрушки в шапке: разметка + подключение canvas-скриптов.

Задача блока — отдать сборщику ровно тот контейнер, который ждут скрипты
`site/assets/fidget-<product>.js`: `.fidget .fidget-<product> > canvas`
128x64 CSS-пикселя. Поведение живёт в JS, здесь только HTML и теги script.

Публично:
    fidget_block(product, base="")  -> HTML одного контейнера
    fidget_zone(base="")            -> весь блок .fid-zone (kicad, ansys, knime)
    fidget_scripts(base="")         -> <script defer> для существующих файлов
    FIDGETS                         -> порядок продуктов
"""

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "site", "assets")

FIDGETS = ("kicad", "ansys", "knime")

TITLES = {
    "kicad": "Проведи по ячейкам",
    "ansys": "Пугни рыбок",
    "knime": "Собери пазл",
}

LABELS = {
    "kicad": "Сетка дорожек: проведи по ячейкам",
    "ansys": "Аквариум: пугни рыбок",
    "knime": "Пазл: собери детали",
}


def fidget_block(product, base=""):
    """Контейнер одной игрушки; ширина/высота холста — 128x64."""
    if product not in TITLES:
        return ""
    return (
        f'<div class="fidget fidget-{product}" data-fid="{product}" '
        f'title="{TITLES[product]}">'
        f'<canvas width="128" height="64" aria-label="{LABELS[product]}">'
        f'</canvas></div>'
    )


def fidget_zone(base=""):
    """Шапка: зона игрушек. Пусто, если ни одного скрипта ещё нет."""
    scripts = [p for p in FIDGETS
               if os.path.exists(os.path.join(ASSETS, f"fidget-{p}.js"))]
    if not scripts:
        return ""
    inner = "\n  ".join(fidget_block(p, base) for p in scripts)
    return (
        f'<div class="fid-zone" id="fid-zone" aria-label="Игрушки атласа" '
        f'data-fidgets="{",".join(scripts)}" '
        f'style="flex:1 1 auto;min-width:0;overflow:hidden">\n  {inner}\n</div>'
    )


def fidget_strip(product, base=""):
    """Игра в шапке: контейнер для одного продукта.

    Ширина не задаётся здесь — её считает app.js по геометрии шапки.
    Нет продукта — нет зоны: на главной и служебных страницах игры нет.
    """
    if product not in TITLES:
        return ""
    if not os.path.exists(os.path.join(ASSETS, f"fidget-{product}.js")):
        return ""
    return (
        f'<div class="fid-strip" data-fid-strip data-fid="{product}" '
        f'role="group" aria-label="{LABELS[product]}">'
        f'{fidget_block(product, base)}</div>'
    )


def fidget_scripts(base=""):
    """Теги script для файлов, которые реально лежат в site/assets."""
    out = []
    for p in FIDGETS:
        name = f"fidget-{p}.js"
        if os.path.exists(os.path.join(ASSETS, name)):
            out.append(f'<script src="{base}assets/{name}" defer></script>')
    return "\n".join(out)
