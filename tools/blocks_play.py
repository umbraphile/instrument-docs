"""Мини-игры: страницы site/play/<product>.html из шаблонов tools/play/.

Шаблоны — самостоятельные страницы; файлы tools/play не правим. Всё, что
нужно атласу (шапка, возврат к модулю и на главную), добавляется при сборке
пост-обработкой текста: навигация после <body>, eyebrow и <title> под продукт.
"""

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAY_DIR = os.path.join(ROOT, "tools", "play")
SITE_DIR = os.path.join(ROOT, "site")

PRODUCT_NAMES = {"ansys": "ANSYS", "kicad": "KiCad", "knime": "KNIME"}

# Название демо, «модульная» страница (проверяется наличие в site/) и запасная
# страница продукта, если отдельной страницы модуля нет.
PLAY_META = {
    "ansys": {"title": "ANSYS Fluent", "module": "modules/ansys/fluent.html",
              "fallback": "products/ansys.html"},
    "kicad": {"title": "KiCad", "module": "modules/kicad/kicad.html",
              "fallback": "products/kicad.html"},
    "knime": {"title": "KNIME", "module": "modules/knime/knime.html",
              "fallback": "products/knime.html"},
}

PLAY_NAV_STYLE = """<style>
.play-nav{display:flex;flex-wrap:wrap;gap:8px;max-width:640px;margin:0 auto;padding:12px 20px 0}
.play-nav a{font:12px/1.3 "Segoe UI",Inter,system-ui,sans-serif;color:#9aa7b6;
text-decoration:none;border:1px solid #26303c;border-radius:999px;padding:6px 12px;
background:#161c24;transition:color .12s,border-color .12s}
.play-nav a:hover{color:#e6edf3;border-color:#ffb71b}
.play-nav a:focus-visible{outline:2px solid #ffb71b;outline-offset:2px}
@media (max-width:520px){.play-nav{padding:10px 12px 0}}
</style>"""

PLAY_NOTES = {
    "ansys": "Водяная игрушка с кольцами: поток поднимает кольца, а игрок управляет "
             "напором и положением сопла. Упрощённая модель поля показывает, как "
             "перестраивается распределение скорости при движении источника.",
    "kicad": "Змейка-трассировщик: ведите дорожку по плате, собирайте контакты и "
             "обходите чужие проводники и препятствия. Механика повторяет раскладку "
             "трасс с учётом зазоров.",
    "knime": "2048 узлов: сдвигайте плитки-узлы по полю и собирайте цепочки обработки "
             "данных. Механика 2048 показывает, как отдельные узлы складываются в поток анализа.",
}


def _module_href(product, module_id=None):
    """Путь модуль-страницы от корня сайта; проверяем, что файл реально есть."""
    meta = PLAY_META.get(product) or {}
    candidates = []
    if module_id:
        candidates.append("modules/%s/%s.html" % (product, module_id))
    if meta.get("module"):
        candidates.append(meta["module"])
    for rel in candidates:
        if os.path.exists(os.path.join(SITE_DIR, rel.replace("/", os.sep))):
            return rel
    return meta.get("fallback") or ("products/%s.html" % product)


def _decorate(body, product):
    """Шапка и возврат наружу для самостоятельной страницы игры."""
    meta = PLAY_META.get(product)
    if not meta:
        return body
    title = meta["title"]
    module_rel = _module_href(product)

    nav = (
        '<nav class="play-nav" aria-label="Навигация атласа">\n'
        ' <a href="../%s">Модуль %s</a>\n'
        ' <a href="../index.html">Атлас инструментов</a>\n'
        '</nav>\n' % (module_rel, title)
    ) + PLAY_NAV_STYLE + "\n"

    body = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + "\n" + nav,
                  body, count=1)
    body = re.sub(r"<title>.*?</title>",
                  "<title>%s · демо-пример — атлас инструментов</title>" % title,
                  body, count=1, flags=re.S)
    # og:title должен совпадать с <title>: расхождение ловит прибор мета-полей.
    body = re.sub(r'(<meta property="og:title" content=")[^"]*(")',
                  lambda m: m.group(1) + "%s · демо-пример — атлас инструментов" % title + m.group(2),
                  body, count=1)
    body = re.sub(r'(<div[^>]*class="eyebrow"[^>]*>).*?(</div>)',
                  lambda m: m.group(1) + "%s · демо-пример" % title + m.group(2),
                  body, count=1, flags=re.S)
    return body


def pages(head, finish, base_site):
    """Возвращает {относительный путь: html}. Пусто, пока шаблонов нет."""
    out = {}
    if not os.path.isdir(PLAY_DIR):
        return out
    for name in sorted(os.listdir(PLAY_DIR)):
        if not name.endswith(".html"):
            continue
        product = os.path.splitext(name)[0]
        with open(os.path.join(PLAY_DIR, name), encoding="utf-8") as f:
            body = f.read()
        out[os.path.join("play", name)] = _decorate(body, product)
    return out


def play_block(product, base, module_id=None):
    """Блок встраивания игры на странице продукта."""
    if product not in PRODUCT_NAMES:
        return ""
    title = PLAY_META[product]["title"]
    note = PLAY_NOTES[product]
    src = f"{base}play/{product}.html"
    module_href = f"{base}{_module_href(product, module_id)}"
    atlas_href = f"{base}index.html"
    return f"""<h2>{title} · демо-пример</h2>
<p class="muted">{note}</p>
<figure class="play-embed" style="margin:0 0 10px">
 <iframe src="{src}" loading="lazy" title="Мини-игра: {title}" sandbox="allow-scripts allow-same-origin" style="width:100%;max-width:920px;height:auto;aspect-ratio:4/3;border:1px solid var(--line);border-radius:10px;background:#0b0f14;display:block"></iframe>
 <figcaption class="small muted" style="margin-top:8px">макет игры · <a href="{module_href}">Модуль {title}</a> · <a href="{atlas_href}">Атлас инструментов</a> · <a href="{src}" target="_blank" rel="noopener">открыть отдельно</a> · три уровня сложности, рекорды в браузере, пауза Space, сброс R, свайпы на телефоне</figcaption>
</figure>"""
