"""Сборка статического атласа: JSON -> HTML.

Запуск: python3 tools/build_site.py
Выход: site/index.html, site/products/*.html, site/modules/<product>/<id>.html,
       site/assets/search.js
"""
import datetime
import glob
from mockups import mockup, MOCK_BADGE
from icons_page import page as icons_page, collect as icons_collect
from blocks_ribbon import ribbon_html
try:  # блок гайда шагов пишет отдельная волна; без файла страница собирается как раньше
    from blocks_guide import guide_block
except ImportError:  # pragma: no cover
    def guide_block(product, module_id, base=""):
        return ""
try:  # функциональный макет окна (волна 1207b, F1)
    from taskmock import taskmock_block
except ImportError:  # pragma: no cover
    def taskmock_block(product, module_id, base="", m=None, icons_ok=None):
        return ""
try:  # разбор типичных ошибок задачи: data/scenarios/<product>/<module>.json
    from blocks_errors import block as scenario_errors_block
except ImportError:  # pragma: no cover
    def scenario_errors_block(product, module_id):
        return ""
from blocks_deep import deep_page_html
from blocks_diagrams import diagram_block
from blocks_viewport import workbench_mock_html, wb_cells_json
from blocks_play import pages as play_pages, play_block
from blocks_toolbox import toolbox_page
from blocks_practice import practice_page, practice_for_module
from blocks_protocols import protocols_page
from blocks_fit import fit_block
from blocks_picker import picker_block
from blocks_fidget import fidget_block, fidget_scripts, fidget_strip
try:  # новые функции волн C1–C3: калькуляторы, конвертер, трекер
    from blocks_calc import calc_block
except ImportError:  # pragma: no cover
    def calc_block(data_dir=None):
        return ""
try:
    from blocks_units import units_block
except ImportError:  # pragma: no cover
    def units_block(data_dir=None):
        return ""
try:
    from blocks_tracker import tracker_bar, tracker_progress
except ImportError:  # pragma: no cover
    def tracker_bar(*a, **k):
        return ""

    def tracker_progress(*a, **k):
        return ""
try:  # волна W1: страница «Связки инструментов»
    from blocks_transfers import transfers_body
except ImportError:  # pragma: no cover
    def transfers_body(esc=None, data_dir=None):
        return ""
try:  # волна W3: страница «Конспект по закладкам»
    from blocks_conspect import conspect_page
except ImportError:  # pragma: no cover
    conspect_page = None
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SITE = os.environ.get("ATLAS_SITE") or os.path.join(ROOT, "site")

PRODUCT_ORDER = ["ansys", "kicad", "knime"]
GROUP_ORDER = {
    "ansys": ["platform", "structure", "coupled", "dynamics", "thermal", "fluids", "turbo",
              "em", "optics"],
    "kicad": ["editors", "utilities"],
    "knime": ["basics", "analytics"],
}
PRODUCT_NAMES = {"ansys": "ANSYS", "kicad": "KiCad", "knime": "KNIME"}
PRODUCT_TITLES = {
    "ansys": "ANSYS 2024 R1",
    "kicad": "KiCad 9.0.3",
    "knime": "KNIME 5.12.1",
}
PRODUCT_COLORS = {"ansys": "#ffb71b", "kicad": "#2a9df4", "knime": "#f5d000"}
PRODUCT_LEAD = {
    "ansys": "Расчётная платформа: прочность, тепло, течение, электромагнетизм, оптика. "
             "Модули собраны под одной оболочкой Workbench.",
    "kicad": "Проектирование печатных плат: схема, посадочные места, трассировка, 3D, "
             "выпуск Gerber и STEP. Открытый код, бесплатно, без ограничений на слои.",
    "knime": "Обработка данных узлами вместо кода: импорт, очистка, модели, графики, отчёты. "
             "Поток собирается мышью и повторяется кнопкой.",
}


def ru_num(n):
    return f"{n:,}".replace(",", " ")


def plural(n, forms):
    if n % 10 == 1 and n % 100 != 11:
        return forms[0]
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return forms[1]
    return forms[2]


def shorten(text, n):
    if len(text) <= n:
        return text
    cut = text[:n].rsplit(" ", 1)[0]
    return cut + "…"




_TERMS = None


def gloss_terms():
    global _TERMS
    if _TERMS is not None:
        return _TERMS
    g = load_json(os.path.join(DATA, "glossary.json"), {})
    terms = []
    for grp in g.get("groups", []):
        for t in grp["terms"]:
            name = t["t"].split(" (")[0]
            if len(name) > 30 or len(name) < 4:
                continue
            terms.append((name, t["d"]))
    terms.sort(key=lambda x: -len(x[0]))
    _TERMS = terms
    return terms


def annotate(text):
    """Экранирует текст и подчёркивает первое вхождение терминов из словаря."""
    out = esc(text)
    for name, definition in gloss_terms():
        name_esc = esc(name)
        pat = re.compile(r"(?<![\w-])" + re.escape(name_esc) + r"(?![\w-])", re.IGNORECASE)
        m = None
        for cand in pat.finditer(out):
            before = out.rfind("<", 0, cand.start())
            if before > out.rfind(">", 0, cand.start()):
                continue
            m = cand
            break
        if not m:
            continue
        out = out[:m.start()] + f'<abbr class="term-tip" title="{esc(definition)}">{m.group(0)}</abbr>' + out[m.end():]
    return out


def a11y_landmarks(html_text):
    """Ссылка «к содержанию» и id у main: со страницы модуля до текста иначе сотня ссылок
    в навигации. Вставка идёт по готовому HTML, чтобы работала на всех страницах сразу."""
    m = re.search(r"<body[^>]*>", html_text)
    if m and 'class="skip"' not in html_text:
        html_text = (html_text[:m.end()]
                     + '\n<a class="skip" href="#main">Перейти к содержанию</a>'
                     + html_text[m.end():])
    # tabindex="-1": после «Перейти к содержанию» фокус реально уходит в main,
    # иначе браузер только прокручивает и оставляет фокус на ссылке
    if "<main" in html_text and not re.search(r"<main[^>]*\bid=", html_text):
        html_text = re.sub(r"<main", '<main id="main" tabindex="-1"', html_text, count=1)
    return html_text


def finish(html_text):
    html_text = theme_prepaint(a11y_landmarks(html_text))
    # Общие ассеты новых функций (трекер, калькуляторы, конвертер): один вход на
    # все страницы. Каждый скрипт без своих элементов на странице выходит сразу.
    mb = re.search(r'<body[^>]*data-base="([^"]*)"', html_text)
    fbase = mb.group(1) if mb else ""
    if "assets/features.css" not in html_text and os.path.exists(
            os.path.join(SITE, "assets", "features.css")):
        html_text = html_text.replace(
            "</head>", f'<link rel="stylesheet" href="{fbase}assets/features.css?v={ASSET_V}">\n</head>', 1)
    fextra = "".join(
        f'<script src="{fbase}assets/{name}.js?v={ASSET_V}" defer></script>\n'
        for name in ("tracker", "calc", "units")
        if os.path.exists(os.path.join(SITE, "assets", name + ".js")))
    stamp = datetime.date.today().strftime("%d.%m.%Y")
    # Штамп сборки: дата + ревизия ассетов. Владелец по нему видит, какой
    # артефакт открыт, не сверяясь с файлами.
    foot = (f'<footer style="margin:60px auto 24px;max-width:1080px;padding:16px 44px 0;'
            f'border-top:1px solid var(--line);color:var(--dim);font-size:12px">'
            f'Атлас собран {stamp} · сборка <b style="color:#c8d0dc;font-weight:600">{ASSET_V}</b>. '
            f'Иконки извлечены из установленных программ, '
            f'скриншоты — из Викисклада по свободным лицензиям.</footer>')
    return html_text.replace("</body>", foot + fextra + "</body>")


def esc(s):
    return html.escape(str(s), quote=True)


def load_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_explain():
    blocks = {}
    for path in glob.glob(os.path.join(DATA, "explain", "*.json")):
        try:
            doc = load_json(path, {})
        except Exception:
            continue
        product = (doc.get("product") or "").strip()
        for k, v in (doc.get("blocks") or {}).items():
            blocks[f"{product}|{k}"] = v
    return blocks


def collect():
    inventory = load_json(os.path.join(DATA, "inventory.json"))["products"]
    icons = load_json(os.path.join(DATA, "icons.json"), {})
    groups = {p: [] for p in PRODUCT_ORDER}
    for path in glob.glob(os.path.join(DATA, "*", "*.json")):
        product = os.path.basename(os.path.dirname(path))
        if product not in groups:
            continue
        if os.path.basename(path) == "systems.json":
            continue
        doc = load_json(path)
        if not doc.get("modules"):
            continue
        doc["_file"] = os.path.basename(path)
        groups[product].append(doc)
    for p in groups:
        order = GROUP_ORDER.get(p, [])
        groups[p].sort(key=lambda d: order.index(d["group"]) if d["group"] in order else 99)
    return inventory, icons, groups


def icon_count(icons):
    n = 0
    for k, v in icons.items():
        if isinstance(v, list):
            n += len(v)
    return n


def icon_img(path, size, base=""):
    return f'<img src="{base}assets/icons/{esc(path)}" width="{size}" height="{size}" alt="" loading="lazy">'


def asset_version(names=("app.js", "app.css", "search.js", "content.css",
                         "viewport.js", "viewport.css",
                         "taskmock.js", "taskmock.css",
                         "fidget-ansys.js", "fidget-kicad.js", "fidget-knime.js",
                         "features.css", "tracker.js", "calc.js", "units.js")):
    """Короткий хеш содержимого ассетов: сбрасывает кэш браузера при правках."""
    import hashlib
    h = hashlib.sha256()
    for name in names:
        path = os.path.join(SITE, "assets", name)
        try:
            with open(path, "rb") as f:
                h.update(f.read())
        except OSError:
            h.update(name.encode("utf-8"))
    return h.hexdigest()[:8]


ASSET_V = "dev"


def _short_title(title, limit=68):
    """Заголовок вкладки не длиннее limit знаков: длинное имя модуля режется по словам."""
    if len(title) <= limit:
        return title
    head, _, tail = title.partition(" — ")
    if head and len(head) <= limit:
        return head
    words, out = title.split(), ""
    for w in words:
        nxt = (out + " " + w).strip()
        if len(nxt) > limit - 1:
            break
        out = nxt
    return (out or title[:limit - 1]).rstrip(" ,;:") + "…"



def img_dims(path):
    """Ширина и высота картинки по заголовку файла (PNG/JPEG), без внешних библиотек."""
    import struct
    try:
        with open(path, "rb") as f:
            head = f.read(26)
            if head[:8] == bytes((0x89, 80, 78, 71, 13, 10, 26, 10)):
                w, h = struct.unpack(">II", head[16:24])
                return int(w), int(h)
            if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
                f.seek(12)
                fmt = f.read(4)
                # rest = размер чанка (4) + полезные байты заголовка
                rest = f.read(16)
                if fmt == b"VP8X":
                    # 4 размера, 4 флага, 3 ширины-1, 3 высоты-1
                    w = 1 + int.from_bytes(rest[8:11], "little")
                    h = 1 + int.from_bytes(rest[11:14], "little")
                    return int(w), int(h)
                if fmt == b"VP8 ":
                    # 3 байта сигнатуры, 2+2 размера после
                    w = int.from_bytes(rest[6:8], "little") & 0x3FFF
                    h = int.from_bytes(rest[8:10], "little") & 0x3FFF
                    return int(w), int(h)
                if fmt == b"VP8L":
                    # 4 размера, 1 байт сигнатуры 0x2F, 4 байта упакованных размеров
                    bits = int.from_bytes(rest[5:9], "little")
                    return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
                return None
            if head[:2] == b"\xff\xd8":
                f.seek(2)
                while True:
                    marker = f.read(2)
                    if len(marker) < 2:
                        return None
                    if marker[0] != 0xFF:
                        continue
                    m = marker[1]
                    if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB):
                        f.read(3)
                        h, w = struct.unpack(">HH", f.read(4))
                        return int(w), int(h)
                    seg = f.read(2)
                    if len(seg) < 2:
                        return None
                    f.seek(int.from_bytes(seg, "big") - 2, 1)
    except (OSError, ValueError):
        return None
    return None


def _clean_title(title):
    """Заголовок вкладки не начинается со значка: эмодзи и пиктограммы в начале
    ломают закладку, поисковую выдачу и чтение диктором. Оставляем буквы, цифры
    и открывающую кавычку/скобку."""
    t = (title or "").strip()
    while t and not (t[0].isalnum() or t[0] in "\"«(['"):
        t = t[1:].lstrip()
    return t or "Атлас инструментов"


# Тема ставится до первой отрисовки: атрибут data-theme на <html> выставляет
# крошечный скрипт в <head> ДО ссылок на CSS. Без него сборка отдавала тёмную
# тему и светлая возвращалась только после app.js — видимая вспышка.
# Страницы без app.js (404, словарь, сравнение, иконки, игры) получают ту же тему.
THEME_PREPAINT = (
    '<script>/* atlas-theme: до CSS, без вспышки */'
    '(function(){var d=document.documentElement,t=null;'
    'try{t=localStorage.getItem("atlas-theme");}catch(e){}'
    'd.setAttribute("data-theme",t==="light"?"light":"dark");})();</script>'
)

# Светлая палитра для страниц со своим <style> и без app.css (игры play/*):
# их тёмные переменные объявлены локально, поэтому переопределяем их здесь же.
STANDALONE_LIGHT = (
    '<style>[data-theme="light"]{--bg:#f6f8fa;--bg-soft:#eef1f5;--panel:#ffffff;'
    '--panel-2:#f2f5f8;--panel2:#f2f5f8;--line:#d8dee6;--line-soft:#e6ebf1;--line2:#e6ebf1;'
    '--text:#1c2430;--muted:#51606f;--dim:#566070;--accent:#4f46e5;--ok:#167a32;'
    '--blue:#4338ca;color-scheme:light}'
    # у игр фон задан градиентом с тёмным стопом прямо в разметке
    '[data-theme="light"] body{background-color:var(--bg);background-image:none}</style>'
)


def theme_prepaint(html_text):
    """Атрибут темы ставит только скрипт из <head>, а не шаблон.

    Вызывается после сборки каждой страницы: убирает зашитый data-theme="dark"
    и вставляет скрипт первым в <head>, перед стилями. Для страниц без app.css
    добавляет светлую палитру: иначе их локальные тёмные переменные не переключить.
    """
    if "atlas-theme" in html_text:
        return html_text
    html_text = re.sub(r'(<html[^>]*?)\s+data-theme="[^"]*"', r"\1", html_text, count=1)
    m = re.search(r"<head[^>]*>", html_text)
    if not m:
        return html_text
    html_text = html_text[:m.end()] + "\n" + THEME_PREPAINT + html_text[m.end():]
    if "assets/app.css" not in html_text:
        end = html_text.find("</head>")
        if end >= 0:
            html_text = html_text[:end] + STANDALONE_LIGHT + html_text[end:]
    return html_text


def _fidget_tags(base, product=None):
    """Скрипт игры: на странице продукта и его модулей — только свой.

    Раньше грузились все три файла (~98 КБ) на каждой странице с шапкой,
    хотя холст один: лишний вес и лишние таймеры на чужой игре.
    """
    names = [product] if product in ("ansys", "kicad", "knime") else ["ansys", "kicad", "knime"]
    out = []
    for p in names:
        if os.path.exists(os.path.join(SITE, "assets", f"fidget-{p}.js")):
            out.append(f'<script src="{base}assets/fidget-{p}.js" defer></script>')
    return "\n".join(out)


def head(title, base, extra_css="", desc="", fidget=False, product=None):
    """Голова страницы. Скрипты игр подключаются только там, где игра есть:
    на страницах продукта и его модулей (fidget=True), не на главной."""
    short = _short_title(_clean_title(title), 110 if product else 68)
    # Заголовок вкладки и выдачи: 50–70 знаков (аудит R3: 188/195 короче 50,
    # прибор мета держит верхнюю границу 70).
    if product:
        label = {"ansys": "ANSYS 2024 R1", "kicad": "KiCad 9.0.3",
                 "knime": "KNIME 5.12.1"}.get(product, product)
        core = short[:-len(" — Атлас")] if short.endswith(" — Атлас") else short
        core = _short_title(core, 46)
        short = f"{core} · {label} — атлас инструментов"
        if len(short) < 50:
            short += " · когда брать"
        short = _short_title(short, 70)
    elif len(short) < 50 and not ("ANSYS" in short and "KiCad" in short):
        core = short[:-len(" — Атлас")] if short.endswith(" — Атлас") else short
        short = f"{core} — атлас инженерных инструментов ANSYS, KiCad, KNIME"
    short = _short_title(short, 70)
    if not desc:
        desc = (f"{short}. Назначение, когда брать, ограничения и пример — инженерный атлас "
                f"ANSYS, KiCad и KNIME.")
    desc = " ".join(desc.split())[:180]
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{THEME_PREPAINT}
<title>{esc(short)}</title>
<meta name="description" content="{esc(desc)}">
<meta property="og:title" content="{esc(short)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="article">
<meta name="theme-color" content="#12151c">
<link rel="icon" href="{base}assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{base}assets/app.css?v={ASSET_V}">
<link rel="stylesheet" href="{base}assets/content.css?v={ASSET_V}">
{extra_css}
{_fidget_tags(base, product) if fidget else ""}
</head>
<body data-base="{base}">"""


SEARCH_ENHANCE = r"""
/* --- Слой результатов поиска: тип, фрагмент с подсветкой, счётчик -------------
   app.js перерисовывает #search-results сам. Здесь тот же список дополняется:
   у записи есть поле y (module/case/term/play/product), по нему ставится тип,
   а совпадение подсвечивается <mark>. Разметку app.js не трогаем: наблюдаем
   за контейнером и заменяем строки после его вывода. */
(function () {
  var res = document.getElementById('search-results');
  var inp = document.getElementById('search-input');
  if (!res || !inp) return;
  var BASE = (document.body && document.body.getAttribute('data-base')) || '';
  var TYPES = { module: 'Модуль', case: 'Пример', term: 'Словарь', play: 'Игра', product: 'Программа', tr: 'Связка' };
  var MARKS = { module: 'М', case: 'П', term: 'С', play: 'И', product: 'П', tr: 'К' };
  /* Вес по типу результата. Игры стояли первыми (1.4 против 1 у модуля),
     и Enter сразу после ввода «Fluent» открывал play/ansys.html вместо
     страницы модуля (проба n43, 10.12). Вопрос «где это в программе»
     отвечает модуль, поэтому модуль идёт первым. */
  var BONUS = { module: 1.15, product: 1.1, case: 1.05, term: 1, play: 1, tr: 1.05 };

  function norm(s) { return (s || '').toLowerCase().replace(/ё/g, 'е'); }
  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  }
  function escRe(s) { return String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }

  function wordsOf(q) {
    var syn = window.ATLAS_SYNONYMS || {};
    return norm(q).split(/\s+/).filter(Boolean).map(function (w) {
      return { w: w, all: [w].concat(syn[w] || []) };
    });
  }

  function hit(text, cands) {
    var low = norm(text), best = 0;
    for (var i = 0; i < cands.length; i++) {
      var c = norm(cands[i]);
      if (!c) continue;
      var stem = c.length > 5 ? c.slice(0, 5) : c;
      /* Короткие запросы (ERC, CSV, DRC) ищем только целым словом: иначе «erc»
         находится внутри «lumercal» и фотоника обгоняет электрические правила. */
      if (c.length <= 4) {
        var re = new RegExp('(^|[^\\p{L}\\p{N}])' + escRe(c) + '($|[^\\p{L}\\p{N}])', 'iu');
        if (re.test(low)) return 3;
        continue;
      }
      if (low.indexOf(c) >= 0) return 3;
      if (stem.length >= 4 && low.indexOf(stem) >= 0) best = Math.max(best, 1);
    }
    return best;
  }

  function hasWord(low, c) {
    if (c.length > 4) return low.indexOf(c) >= 0;
    var re = new RegExp('(^|[^\\p{L}\\p{N}])' + escRe(c) + '($|[^\\p{L}\\p{N}])', 'iu');
    return re.test(low);
  }

  function score(m, groups) {
    var total = 0;
    for (var i = 0; i < groups.length; i++) {
      var g = groups[i], s = 0;
      var t = norm(m.t);
      for (var j = 0; j < g.all.length; j++) {
        var c = norm(g.all[j]);
        if (t.indexOf(c) === 0) s = Math.max(s, 9);
        else if (t.indexOf(c) > 0 && hasWord(t, c)) s = Math.max(s, 7);
      }
      if (!s) s = hit((m.g || '') + ' ' + (m.s || ''), g.all) * 2;
      if (!s) s = hit((m.k || '') + ' ' + (m.x || ''), g.all);
      if (!s) return 0;
      total += s;
    }
    return total * (BONUS[m.y] || 1);
  }

  function mark(text, groups) {
    var out = esc(text), seen = {};
    groups.forEach(function (g) {
      g.all.forEach(function (c) {
        c = norm(c);
        if (c.length < 3 || seen[c]) return;
        seen[c] = 1;
        var needle = c;
        /* «кольцо» в тексте стоит как «кольца»: если слово целиком не найдено,
           подсвечиваем основу без последней буквы, иначе совпадение не видно. */
        if (norm(text).indexOf(c) < 0 && c.length >= 5) needle = c.slice(0, -1);
        out = out.replace(new RegExp('(' + escRe(needle) + ')', 'gi'), '<mark>$1</mark>');
      });
    });
    return out;
  }

  function snippet(m, groups) {
    var fields = [m.s || '', m.x || '', m.g || ''];
    for (var f = 0; f < fields.length; f++) {
      var text = fields[f];
      if (!text) continue;
      var low = norm(text), pos = -1, len = 0;
      groups.forEach(function (g) {
        g.all.forEach(function (c) {
          var cc = norm(c), p = low.indexOf(cc);
          if (p >= 0 && (pos < 0 || p < pos)) { pos = p; len = cc.length; }
        });
      });
      if (pos >= 0) {
        var start = Math.max(0, pos - 48), end = Math.min(text.length, pos + len + 80);
        /* Начало фрагмента — по границе слова: иначе «…дого решение» режет слово. */
        if (start > 0) {
          var sp = text.indexOf(' ', start);
          if (sp >= 0 && sp < pos - 2) start = sp + 1;
        }
        var frag = (start > 0 ? '…' : '') + text.slice(start, end).trim() +
                   (end < text.length ? '…' : '');
        return mark(frag, groups);
      }
    }
    var short = (m.s || m.g || '').slice(0, 120);
    return mark(short, groups);
  }

  /* Фильтры по программе и типу. Кнопки стоят в оверлее (search_overlay), клик
     перекрашивает выдачу; без нажатых фильтров поведение как раньше. */
  var filtP = 'all', filtT = 'all';
  var boxFilters = document.getElementById('search-filters');
  function pass(m) {
    if (filtT !== 'all' && (m.y || 'module') !== filtT) return false;
    if (filtP !== 'all') {
      var hay = norm((m.p || '') + ' ' + (m.g || ''));
      if (hay.indexOf(filtP) < 0) return false;
    }
    return true;
  }
  function setChip(attr, val) {
    if (!boxFilters) return;
    var list = boxFilters.querySelectorAll('[' + attr + ']');
    for (var i = 0; i < list.length; i++) {
      var on = list[i].getAttribute(attr) === val;
      list[i].classList.toggle('on', on);
      list[i].setAttribute('aria-pressed', on ? 'true' : 'false');
    }
  }
  if (boxFilters) {
    boxFilters.addEventListener('click', function (ev) {
      var b = ev.target && ev.target.closest ? ev.target.closest('button') : null;
      if (!b) return;
      if (b.hasAttribute('data-sf-p')) { filtP = b.getAttribute('data-sf-p'); setChip('data-sf-p', filtP); }
      if (b.hasAttribute('data-sf-t')) { filtT = b.getAttribute('data-sf-t'); setChip('data-sf-t', filtT); }
      paint();
    });
  }

  function paint() {
    var idx = window.ATLAS_INDEX || [];
    var q = norm(inp.value || '').trim();
    var pool = idx.filter(pass);
    var total = pool.length;
    var groups = q ? wordsOf(q) : [];
    var found = [];
    if (q) {
      pool.forEach(function (m) {
        var s = score(m, groups);
        if (s > 0) found.push({ m: m, s: s });
      });
      found.sort(function (a, b) { return b.s - a.s; });
    } else {
      found = pool.slice(0, 12).map(function (m) { return { m: m, s: 0 }; });
    }
    var count = found.length;
    var shown = q ? found.slice(0, 40) : found;
    var head = '<div class="sr-count">' +
      (q ? ('Найдено ' + count + ' из ' + total)
         : ('Показаны первые ' + count + ' из ' + total + ' — начните вводить')) + '</div>';
    if (!count) {
      res.innerHTML = head + '<div class="sr-empty">' +
        ((filtP !== 'all' || filtT !== 'all')
          ? 'Под выбранные фильтры ничего не нашлось. Верните «Все программы» и «Любой тип», чтобы искать по всему атласу.'
          : 'Ничего не найдено. Попробуйте «гибка», «запас», «кольцо» или «сетка»: поиск смотрит модули, примеры практики, словарь и игры.') +
        '</div>';
      return;
    }
    res.innerHTML = head + shown.map(function (x, i) {
      var m = x.m, y = m.y || 'module';
      var pic = m.i
        ? '<img src="' + BASE + m.i + '" alt="">'
        : '<span class="sr-ic" aria-hidden="true">' + (MARKS[y] || 'М') + '</span>';
      return '<a class="sr sr-' + y + (i === 0 ? ' sel' : '') + '" data-y="' + y +
        '" href="' + BASE + m.u + '">' + pic +
        '<span class="sr-body"><span class="sr-t">' + mark(m.t, groups || [{ all: [] }]) +
        '</span><span class="sr-s">' + snippet(m, groups || [{ all: [] }]) + '</span></span>' +
        '<span class="sr-p sr-tag">' + (TYPES[y] || 'Модуль') + '</span></a>';
    }).join('');
  }

  var painting = false;
  function repaint() {
    if (painting) return;
    if (res.querySelector('.sr[data-y]')) return;   /* уже наш вывод */
    if (!window.ATLAS_INDEX) return;                 /* индекс ещё не загружен */
    painting = true;
    try { paint(); } finally { painting = false; }
  }

  if (window.MutationObserver) {
    new MutationObserver(function () { setTimeout(repaint, 0); })
      .observe(res, { childList: true });
  }
  /* Первый показ: app.js рисует результат в своём onload, наш слой — следом. */
  setTimeout(repaint, 80);
})();
"""


def search_overlay(base):
    return f"""<div class="search-overlay" id="search-overlay" role="dialog" aria-modal="true"
     aria-label="Поиск по атласу">
 <div class="search-box">
  <label class="vh" for="search-input">Поиск по атласу: модуль, задача, слово</label>
  <input id="search-input" type="search" placeholder="Модуль, задача, слово: «удар», «сетка», «вибрация»" autocomplete="off">
  <div class="sf" id="search-filters" role="group" aria-label="Фильтр результатов поиска">
   <span class="sf-grp" role="group" aria-label="Программа">
    <button type="button" class="sf-chip on" data-sf-p="all" aria-pressed="true">Все программы</button>
    <button type="button" class="sf-chip" data-sf-p="ansys" aria-pressed="false">ANSYS</button>
    <button type="button" class="sf-chip" data-sf-p="kicad" aria-pressed="false">KiCad</button>
    <button type="button" class="sf-chip" data-sf-p="knime" aria-pressed="false">KNIME</button>
   </span>
   <span class="sf-grp" role="group" aria-label="Тип результата">
    <button type="button" class="sf-chip on" data-sf-t="all" aria-pressed="true">Любой тип</button>
    <button type="button" class="sf-chip" data-sf-t="module" aria-pressed="false">Модули</button>
    <button type="button" class="sf-chip" data-sf-t="case" aria-pressed="false">Примеры</button>
    <button type="button" class="sf-chip" data-sf-t="term" aria-pressed="false">Словарь</button>
    <button type="button" class="sf-chip" data-sf-t="tr" aria-pressed="false">Связки</button>
    <button type="button" class="sf-chip" data-sf-t="product" aria-pressed="false">Программы</button>
   </span>
  </div>
  <div class="search-results" id="search-results" role="listbox" aria-live="polite"
       aria-label="Результаты поиска"></div>
  <div class="search-error" id="search-error" hidden>
    <span>Индекс поиска не загрузился.</span>
    <button type="button" class="btn" id="search-retry">Повторить</button>
  </div>
 </div>
</div>"""


# Игрушек в шапке нет: каждая программа когда-то имела свою (ячейки — KiCad,
# рыбки — ANSYS, пазл — KNIME), но зона 64 px в шапке 56 px вылезала за край и
# отнимала ширину у крошек. Игры остались отдельными страницами play/<продукт>.html.


def topbar(crumbs, base, product=None, mock_href=""):
    """Шапка: бренд — крошки на всю свободную ширину — кнопки.

    Игрушка живёт только на страницах своего продукта (product задан);
    на главной и служебных страницах зоны игры нет вовсе.
    Инлайновых flex-стилей здесь нет: раскладка целиком в app.css.
    """
    parts = []
    last = len(crumbs) - 1
    for i, (text, href) in enumerate(crumbs):
        inner = f'<a href="{base}{href}">{esc(text)}</a>' if href else f"<span>{esc(text)}</span>"
        # На узких экранах средняя ступень (группа) скрывается: путь остаётся
        # «Атлас / Продукт / Модуль» и не режется многоточием.
        cls = "crm crm-mid" if len(crumbs) >= 4 and i == last - 1 else "crm"
        if i == last:
            cls += " crm-cur"
            if mock_href:
                inner += (f'<a class="to-mock" href="{mock_href}" aria-label="Перейти к макету">'
                          f'<span aria-hidden="true">↓</span>К макету</a>')
        parts.append(f'<span class="{cls}">{inner}</span>')
        if i != last:
            parts.append('<span class="crm-sep" aria-hidden="true">/</span>')
    crumb_html = "".join(parts)

    return f"""<header class="topbar">
 <a class="brand" href="{base}index.html"><span class="brand-mark"></span>Атлас инструментов</a>
 <nav class="crumbs" aria-label="Хлебные крошки">{crumb_html}</nav>
 {fidget_strip(product, base) if product else ""}
 <div class="top-actions">
  <a class="badge" href="{base}compare.html">Сравнить</a>
  <a class="badge" href="{base}faq.html">Вопросы</a>
  <a class="badge" href="{base}glossary.html">Словарь</a>
  <button class="icon-btn" id="sound-toggle" title="Звук" aria-pressed="true">
   <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 5 6 9H2v6h4l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M18.5 5.5a9 9 0 0 1 0 13"/></svg>
  </button>
  <button type="button" class="search-btn" id="search-open"><span>Поиск по атласу</span><kbd>Ctrl K</kbd></button>
  <button class="icon-btn" id="theme-toggle" title="Тема">◐</button>
 </div>
</header>"""


def sidebar(product, groups, active_id, base):
    parts = [f'<aside class="sidebar"><div class="side-group"><div class="side-title">Продукты</div>']
    for p in PRODUCT_ORDER:
        cls = "side-link side-prod active" if p == product else "side-link side-prod"
        parts.append(f'<a class="{cls}" href="{base}products/{p}.html">{esc(PRODUCT_TITLES[p])}</a>')
    parts.append("</div>")
    for doc in groups.get(product, []):
        parts.append(f'<div class="side-group"><div class="side-title">{esc(doc["group_title"])}</div>')
        for m in doc["modules"]:
            cls = "side-link active" if m["id"] == active_id else "side-link"
            parts.append(
                f'<a class="{cls}" href="{base}modules/{product}/{m["id"]}.html">'
                f'{icon_img(m["icon"], 18, base)}<span>{esc(m["title"])}</span></a>'
            )
        parts.append("</div>")
    parts.append("</aside>")
    return "".join(parts)


def facts_row(facts):
    if not facts:
        return ""
    items = "".join(
        f'<div class="hero-stat"><div class="n" style="font-size:15px">{esc(f["value"])}</div>'
        f'<div class="l">{esc(f["label"])}</div></div>'
        for f in facts
    )
    return f'<div class="hero-stats" style="margin:6px 0 18px">{items}</div>'


def toolbar_mock(m, product, base="", icons_ok=None):
    items = m.get("toolbar") or []
    if not items:
        return ""
    items = [t for t in items if (icons_ok is None or icons_ok(t["icon"]))]
    btns = "".join(
        f'<div class="rb-btn">{icon_img(t["icon"], 22, base)}{esc(t.get("label", ""))}</div>'
        for t in items
    )
    TITLES = {
        "fluent": "ANSYS Fluent 2024 R1", "cfx": "ANSYS CFX 2024 R1",
        "icepak": "ANSYS Icepak 2024 R1", "maxwell": "ANSYS Maxwell 2024 R1",
        "hfss": "ANSYS HFSS 2024 R1", "siwave": "ANSYS SIwave 2024 R1",
        "q3d": "ANSYS Q3D Extractor 2024 R1", "ls-dyna": "ANSYS LS-DYNA 2024 R1",
        "autodyn": "ANSYS Autodyn 2024 R1", "motion": "Ansys Motion 2024 R1",
        "optislang": "optiSLang 2024 R1", "sherlock": "Ansys Sherlock 2024 R1",
        "spaceclaim": "ANSYS SpaceClaim 2024 R1", "designmodeler": "ANSYS DesignModeler 2024 R1",
        "discovery": "ANSYS Discovery 2024 R1", "mapdl": "Mechanical APDL 2024 R1",
        "workbench": "ANSYS Workbench 2024 R1", "aqwa": "ANSYS Aqwa 2024 R1",
        "ensight": "ANSYS EnSight 2024 R1", "turbogrid": "ANSYS TurboGrid 2024 R1",
        "icem-cfd": "ANSYS ICEM CFD 2024 R1", "cfd-post": "ANSYS CFD-Post 2024 R1",
        "meshing": "ANSYS Meshing 2024 R1", "speos": "Ansys Speos 2024 R1",
        "lumerical-fdtd": "Lumerical FDTD", "lumerical-mode": "Lumerical MODE",
        "lumerical-device": "Lumerical DEVICE", "lumerical-interconnect": "Lumerical INTERCONNECT",
        "forte": "ANSYS Forte 2024 R1", "chemkin": "ANSYS Chemkin 2024 R1",
        "polyflow": "ANSYS Polyflow 2024 R1", "fensap-ice": "ANSYS FENSAP-ICE 2024 R1",
        "acp": "ANSYS ACP 2024 R1", "additive": "ANSYS Additive 2024 R1",
        "electronics-reliability": "ANSYS Electronics Reliability 2024 R1",
        "system-coupling": "ANSYS System Coupling 2024 R1",
        "rsm": "ANSYS Remote Solve Manager",
        "ansys-viewer": "ANSYS Viewer 2024 R1",
        "cad-interop": "ANSYS CAD Configuration Manager",
        "designxplorer": "ANSYS DesignXplorer 2024 R1",
        "acoustics": "ANSYS Acoustics 2024 R1",
        "thermal-electric": "ANSYS Thermal-Electric 2024 R1",
        "steady-state-thermal": "ANSYS Steady-State Thermal 2024 R1",
        "transient-thermal": "ANSYS Transient Thermal 2024 R1",
        "electric": "ANSYS Electric 2024 R1",
        "rigid-dynamics": "ANSYS Rigid Dynamics 2024 R1",
        "random-vibration": "ANSYS Random Vibration 2024 R1",
        "response-spectrum": "ANSYS Response Spectrum 2024 R1",
        "eigenvalue-buckling": "ANSYS Eigenvalue Buckling 2024 R1",
        "substructure": "ANSYS Substructure 2024 R1",
        "shape-optimization": "ANSYS Shape Optimization 2024 R1",
    }
    tabs = {"ansys": ["Главная", "Модель", "Решение", "Результаты"],
            "kicad": ["Файл", "Правка", "Вид", "Инструменты"],
            "knime": ["Редактор", "Описание", "Переменные"]}[product]
    fallback = {"ansys": "ANSYS 2024 R1", "kicad": "KiCad 9.0.3",
                "knime": "KNIME Analytics Platform 5.12.1"}[product]
    title = TITLES.get(m["id"], fallback) if product == "ansys" else fallback
    return f"""<div class="winmock">
 <div class="wm-title">{icon_img(m["icon"], 16, base)}<b>{esc(title)}</b><span class="muted">— {esc(m["title"])}</span>{MOCK_BADGE}</div>
 <div class="wm-tabs">{"".join(f'<div class="wm-tab{" active" if i == 0 else ""}">{esc(t)}</div>' for i, t in enumerate(tabs))}</div>
 <div class="ribbon"><div class="rb-group"><div class="rb-items">{btns}</div><div class="rb-label">{esc(m.get("subtitle", ""))}</div></div></div>
</div>"""




def deep_block(m, deep):
    b = deep.get(m["id"]) if deep else None
    if not b:
        return ""
    watch = "".join(f"<li>{esc(x)}</li>" for x in b.get("how_to_read", []))
    traps = "".join(f"<li>{esc(x)}</li>" for x in b.get("traps", []))
    return f"""<section>
 <h2>Глубже</h2>
 <p class="lead" style="margin-bottom:8px">{esc(b.get("why_it_works", ""))}</p>
 <div class="two-col">
  <div><h3>Как читать результат</h3><ul class="clean ok">{watch}</ul></div>
  <div><h3>Ловушки</h3><ul class="clean bad">{traps}</ul></div>
 </div>
</section>"""


def explain_block(m, explain, product=""):
    b = explain.get(f"{product}|{m['id']}") if explain else None
    if not b:
        return ""
    steps = "".join(f"<li>{esc(x)}</li>" for x in b.get("steps", []))
    watch = "".join(f"<li>{esc(x)}</li>" for x in b.get("watch", []))
    analogy = f'<blockquote class="assoc">{esc(b["analogy"])}</blockquote>' if b.get("analogy") else ""
    mistake = (f'<div class="panel note" style="margin-top:14px"><h3>Частая ошибка</h3>'
               f'<p style="margin:0">{esc(b["mistake"])}</p></div>') if b.get("mistake") else ""
    return f"""<section class="explain">
 <h2>Простыми словами</h2>
 <p class="lead" style="margin-bottom:6px">{esc(b.get("plain", ""))}</p>
 {analogy}
 <div class="two-col">
  <div><h3>По шагам</h3><ol class="steps">{steps}</ol></div>
  <div><h3>На что смотреть</h3><ul class="clean ok">{watch}</ul></div>
 </div>
 {mistake}
</section>"""


def safe_guide(product, module_id, base, m=None, icons_ok=None):
    """Гайд шагов: модуль из другой волны; любая несовместимость не ломает сборку."""
    try:
        return guide_block(product, module_id, base, m, icons_ok)
    except TypeError:
        try:
            return guide_block(product, module_id, base)
        except Exception:
            return ""
    except Exception:
        return ""


def shot_dims(fn):
    """width/height по заголовку файла: без них кадр дёргает вёрстку при загрузке.
    Замер 10.12 (проба n19): 144 кадра на страницах модулей шли без размеров."""
    d = img_dims(os.path.join(SITE, "assets", "shots", fn))
    return f' width="{d[0]}" height="{d[1]}"' if d else ""


def module_shots_block(product, module_id, base):
    """Реальные кадры интерфейса этого модуля (data/modules-shots.json)."""
    doc = load_json(os.path.join(DATA, "modules-shots.json"), {}) or {}
    items = doc.get(f"{product}/{module_id}") or []
    product_shot = ""
    if not items:
        # Своего кадра у модуля нет: показываем общий вид программы, честно
        # подписав, что это окно продукта, а не отдельного модуля.
        pool = (load_json(os.path.join(DATA, "shots.json"), {}) or {}).get(product) or []
        pool += (load_json(os.path.join(DATA, "shots-extra.json"), {}) or {}).get(product) or []
        if pool:
            x = pool[0]
            product_shot = (
                f'<figure class="shot" style="margin:0" data-title="{esc(x["title"])}">'
                f'<img src="{base}assets/shots/{esc(x["file"])}" alt="{esc(x["title"])}"{shot_dims(x["file"])} loading="lazy" '
                f'style="width:100%;border-radius:8px;border:1px solid var(--line)">'
                f'<figcaption class="small muted" style="margin-top:6px">Окно программы, общий вид: '
                f'{esc(x["title"])}. Не отдельный модуль — модуль показан макетом ниже. '
                f'<a href="{esc(x["source"])}" target="_blank" rel="noopener">источник</a> · '
                f'{esc(x["license"])}</figcaption></figure>')
            return f'<h2 id="shots">Скриншоты программы</h2>{product_shot}'
        return ""
    found = [x for x in items if x.get("found", True) and x.get("file")]
    missing = [x for x in items if not (x.get("found", True) and x.get("file"))]
    cards = ""
    for x in found:
        page = x.get("source") or x.get("page") or ""
        cards += (
            f'<figure class="shot" style="margin:0" data-title="{esc(x["title"])}">'
            f'<img src="{base}assets/shots/{esc(x["file"])}" alt="{esc(x["title"])}"{shot_dims(x["file"])} loading="lazy" '
            f'style="width:100%;border-radius:8px;border:1px solid var(--line)">'
            f'<figcaption class="small muted" style="margin-top:6px">{esc(x["title"])}. '
            f'{esc(x.get("note", ""))} '
            + (f'Автор: {esc(x["author"])}, ' if x.get("author") else "")
            + f'<a href="{esc(page)}" target="_blank" rel="noopener">источник</a>'
            + (f' · {esc(x["license"])}' if x.get("license") else "")
            + "</figcaption></figure>")
    gap = ""
    for x in missing:
        gap += (f'<p class="small muted">Реального кадра этого окна в открытых источниках нет: '
                f'{esc(x.get("reason") or x.get("note") or "производитель не публикует полный вид окна")}. '
                f'Ниже — макет, собранный по установленной версии.</p>')
    body = (f'<div class="grid cols-2">{cards}</div>' if cards else "") + gap
    return f'<h2 id="shots">Скриншоты интерфейса</h2>{body}'


def module_page(product, doc, m, groups, prev_m, next_m, icons_ok=None, cases=(), explain=None, deep=None):
    base = "../../"
    title = f'{m["title"]} — {PRODUCT_TITLES[product]}'
    badges = (f'<span class="badge accent">{esc(PRODUCT_NAMES[product])}</span>'
              f'<a class="badge" style="text-decoration:none" href="{base}products/{product}.html#{esc(doc["group"])}">{esc(doc["group_title"])}</a>')
    if m.get("tags"):
        badges += "".join(f'<span class="badge">{esc(t)}</span>' for t in m["tags"][:4])

    use = "".join(f"<li>{annotate(x)}</li>" for x in m.get("use_when", []))
    dont = "".join(
        f"<li><b>{annotate(x['text'])}</b><br><span class=\"muted\">{annotate(x['because'])}</span></li>"
        for x in m.get("dont_use", [])
    )
    limits = "".join(f"<li>{annotate(x)}</li>" for x in m.get("limits", []))
    assoc = "".join(f"<blockquote class=\"assoc\">{esc(x)}</blockquote>" for x in m.get("associations", []))
    steps = "".join(f"<li>{annotate(s)}</li>" for s in m["example"].get("steps", []))
    compare = "".join(
        f'<a class="card pad-sm" href="{base}modules/{product}/{esc(c["id"])}.html">'
        f'<div class="card-title">{esc(next((x["title"] for d in groups[product] for x in d["modules"] if x["id"] == c["id"]), c["id"]))}</div>'
        f'<div class="card-sub">{esc(c["why"])}</div></a>'
        for c in m.get("compare", [])
    )
    links = "".join(
        f'<li><a href="{esc(l["url"])}" target="_blank" rel="noopener">{esc(l["title"])}</a></li>'
        for l in m.get("links", [])
    )
    inputs = ", ".join(m.get("inputs", []))
    outputs = ", ".join(m.get("outputs", []))
    facts = m.get("facts", [])

    pager = ""
    if prev_m or next_m:
        left = (f'<a href="{base}modules/{product}/{prev_m["id"]}.html">'
                f'<div class="p-dir">Предыдущий</div><div class="p-name">{esc(prev_m["title"])}</div></a>'
                if prev_m else "<span></span>")
        right = (f'<a href="{base}modules/{product}/{next_m["id"]}.html" style="text-align:right">'
                 f'<div class="p-dir">Следующий</div><div class="p-name">{esc(next_m["title"])}</div></a>'
                 if next_m else "<span></span>")
        pager = f'<div class="pager">{left}{right}</div>'

    # Гид по макету: шаги действий по окну. Блок собирался в blocks_guide, но вызов
    # потерялся при переписывании сборки — на страницах гида не было совсем
    # (проверка 10.12: class="guide" 0 из 13 ключевых модулей).
    guide_html = safe_guide(product, m["id"], base, m, icons_ok)

    ui_html = ""
    try:
        from uimock import window as uimock_window
        _ui = uimock_window(product, m["id"], base, m)
        if _ui:
            ui_html = ('<h2 id="window">Как выглядит окно модуля</h2>'
                       '<p class="muted">Раскладка повторяет окно программы: лента с вкладками и '
                       'группами, дерево, поле, панель свойств, строка состояния. Подписи и иконки '
                       'взяты из установленной версии, содержимое полей условное.</p>'
                       '<div id="mock" class="uw-anchor"></div>'
                       + _ui)
    except Exception:
        ui_html = ""

    # Один макет на страницу (добавки владельца 22:25, п.2). Актуальный компонент —
    # окно-макет: по нему работает гид (app.js, buildSteps(uw)). Общая сцена
    # «Решение задачи в окне программы» — старый шаблон на 17 сцен, она остаётся
    # только там, где окно-макета ещё нет.
    tm_html = "" if ui_html else taskmock_block(product, m["id"], base, m, icons_ok)

    # Разбор типичных ошибок: на страницах с окном-макетом старая сцена подавлена,
    # вместе с ней пропадал и разбор ошибок (data/scenarios/*.json, 5–11 на модуль).
    # Блок текстовый, без второго макета (добавки владельца 22:25, п.2).
    err_html = scenario_errors_block(product, m["id"]) if ui_html else ""

    # Кнопка «К макету» в крошках: ведёт к первому макету на странице.
    # «К макету» ведёт к самому окну, а не к заголовку над ним: иначе макет
    # оказывался на 127 px ниже верха экрана (замер 10.12).
    mock_href = "#mock" if ui_html else ("#tm" if tm_html else "")

    return f"""{head(title, base, f'<link rel="stylesheet" href="{base}assets/taskmock.css?v={ASSET_V}">'
                                     f'<link rel="stylesheet" href="{base}assets/uimock.css?v={ASSET_V}">'
                                     f'<link rel="stylesheet" href="{base}assets/errors.css?v={ASSET_V}">',
                                fidget=True, product=product)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), (PRODUCT_NAMES[product], f"products/{product}.html"),
         (doc["group_title"], f"products/{product}.html"), (m["title"], "")], base, product,
        mock_href=mock_href)}
<div class="layout">
{sidebar(product, groups, m["id"], base)}
<main>
 <div style="display:flex;gap:16px;align-items:flex-start">
  <div class="icon-block" style="width:64px;height:64px">{icon_img(m["icon"], 40, base)}</div>
  <div>
   <div class="chips" style="margin-bottom:8px">{badges}</div>
   <h1>{esc(m["title"])}</h1>
   <div class="muted">{esc(m.get("subtitle", ""))}</div>
  </div>
 </div>
 {tracker_bar(product, m["id"], m["title"], base)}
 {fit_block(product, m["id"])}
 <p class="lead" style="margin-top:18px">{annotate(m["purpose"])}</p>
 {facts_row(facts)}
 {diagram_block(product, m["id"], esc)}
 <div class="small muted" style="margin:14px 0 4px">Входы</div>
 <div class="chips" style="margin-bottom:2px">
  {''.join(f'<span class="badge">→ {esc(x)}</span>' for x in m.get("inputs", []))}
 </div>
 <div class="small muted" style="margin:10px 0 4px">Выходы</div>
 <div class="chips" style="margin-bottom:6px">
  {''.join(f'<span class="badge accent">← {esc(x)}</span>' for x in m.get("outputs", []))}
 </div>

 {explain_block(m, explain, product)}

 {deep_page_html(m, esc)}

 {deep_block(m, deep)}

 <div class="two-col" style="margin-top:22px">
  <div class="panel good"><h3>Когда брать</h3><ul class="clean ok">{use}</ul></div>
  <div class="panel bad"><h3>Когда нельзя</h3><ul class="clean bad">{dont}</ul></div>
 </div>

 <h2>Пример</h2>
 <div class="panel">
  <p><b>Задача.</b> {esc(m["example"].get("task", ""))}</p>
  <p class="small muted">Числа примера условные и показывают порядок величин.</p>
  <ol class="steps">{steps}</ol>
  <div class="result-line"><b>Результат.</b> {esc(m["example"].get("result", ""))}</div>
 </div>

 {ui_html}

 {tm_html}

 {module_shots_block(product, m["id"], base)}

 {guide_html}

 {err_html}

 <h2>Что выбрать вместо</h2>
 <div class="grid cols-3">{compare or '<p class="muted">Соседние модули не указаны.</p>'}</div>

 <h2>Связь с вашим опытом</h2>
 {assoc or '<p class="muted">Связь не указана.</p>'}

 {practice_for_module(m["id"], base, esc)}

 <h2>Ограничения</h2>
 <ul class="clean">{limits}</ul>

 <p class="small" style="margin-top:18px"><a href="{base}compare.html?a={esc(m["id"])}">Открыть сравнение с соседними модулями</a></p>

 <h2>Где применяется</h2>
 <ul class="clean">{"".join(f'<li><a href="{base}cases/{c["id"]}.html">{esc(c["title"])}</a> — {esc(c["lead"])}</li>' for c in cases) or '<li class="muted">Отдельных сценариев с этим модулем нет.</li>'}</ul>

 <h2>Документация</h2>
 <ul class="clean">{links}</ul>

 {pager}
</main>
</div>

<script src="{base}assets/taskmock.js?v={ASSET_V}" defer></script>
<script src="{base}assets/app.js?v={ASSET_V}" defer></script>
</body></html>"""



def flow_block(product, base, icons_ok):
    flows = load_json(os.path.join(DATA, "flows.json"), {})
    f = flows.get(product)
    if not f:
        return ""
    steps = []
    for i, s in enumerate(f["steps"]):
        ref = s["i"]
        img = icon_img(ref, 34, base) if icons_ok(ref) else ""
        steps.append(f'<div class="flow-step">{img}<div class="fs-t">{esc(s["t"])}</div>'
                     f'<div class="fs-n">{esc(s["n"])}</div></div>')
        if i < len(f["steps"]) - 1:
            steps.append('<div class="flow-arrow">→</div>')
    return (f'<h2>{esc(f["title"])}</h2><p class="muted">{esc(f["note"])}</p>'
            f'<div class="flow-wrap" tabindex="0" role="group" aria-label="Порядок работы с модулем: прокрутите или используйте стрелки">'
            f'<div class="flow">{"".join(steps)}</div></div>')


def systems_block(product, groups, base, icons_ok):
    if product != "ansys":
        return ""
    doc = load_json(os.path.join(DATA, "ansys", "systems.json"), {})
    tiles = []
    for s in doc.get("systems", []):
        ref = f'ansys/{s["icon"].split("/")[-1]}'
        if not icons_ok(ref):
            continue
        href = f'{base}modules/ansys/{s["module"]}.html' if s.get("module") else "#"
        tiles.append(
            f'<a class="card pad-sm" href="{href}" style="display:flex;gap:10px;align-items:center">'
            f'<div class="icon-block" style="width:40px;height:40px">{icon_img(ref, 26, base)}</div>'
            f'<div><div class="card-title" style="font-size:13.5px">{esc(s["title"])}</div>'
            f'<div class="card-sub" style="font-size:12px">{esc(s["note"])}</div></div></a>'
        )
    return f"""<h2>Расчётные системы Workbench</h2>
<p class="muted">Шестнадцать систем, которые видны в панели Analysis Systems. Иконки взяты из установленного Workbench.</p>
<div class="grid cols-4" style="gap:8px">{''.join(tiles)}</div>"""


FIDGET_CARD = {
    "ansys": ("Пугни рыбок",
              "Щёлкните по аквариуму: рыбки шарахнутся, от третьего щелчка пойдёт трещина. "
              "Возмущение в потоке расходится так же — от точки и во все стороны."),
    "kicad": ("Проведи по дорожкам",
              "Проведите курсором по сетке: линия тянется за курсором, потом скатывается "
              "от конца к началу. Так читается трасса на слое — от вывода к выводу."),
    "knime": ("Собери пазл",
              "Перетащите детали на место: у каждой свой разъём, и мимо он не встанет. "
              "Поток данных в KNIME собирается из таких же совместимых выходов."),
}


def fidget_card(product):
    """Карточка «Понять руками» на странице продукта.

    Игрушка одна — того продукта, чья это страница. В шапке игрушек больше
    нет: разметка .fid-zone не создаётся, блок живёт в теле страницы.
    """
    block = fidget_block(product)
    if not block:
        return ""
    title, caption = FIDGET_CARD.get(product, ("Понять руками", ""))
    return (
        f'<section class="fidget-card" aria-labelledby="fid-card-title">\n'
        f' <div class="fidget-head"><h2 id="fid-card-title">Понять руками</h2>'
        f'<span class="fidget-tag">{esc(title)}</span></div>\n'
        f' <div class="fidget-stage">{block}</div>\n'
        f' <p class="small fidget-cap">{esc(caption)}</p>\n'
        f'</section>'
    )


def product_page(product, groups, base, icons_ok, icon_total=0):
    docs = groups.get(product, [])
    intro = load_json(os.path.join(DATA, "groups.json"), {}).get(product, {})
    total = sum(len(d["modules"]) for d in docs)
    tiles = ""
    for doc in docs:
        mods = "".join(
            f'<a class="side-link" href="{base}modules/{product}/{m["id"]}.html">'
            f'{icon_img(m["icon"], 18, base)}<span>{esc(m["title"])}</span></a>'
            for m in doc["modules"][:6]
        )
        more = ""
        if len(doc["modules"]) > 6:
            more = f'<div class="small muted" style="padding:4px 10px">и ещё {len(doc["modules"]) - 6}</div>'
        gi = intro.get(doc["group"], {})
        intro_html = ""
        if gi:
            intro_html = (f'<details style="margin:2px 0 8px"><summary class="small" style="cursor:pointer;color:var(--blue)">'
                          f'Простыми словами</summary><p class="small" style="margin:8px 0 4px">{esc(gi.get("plain", ""))}</p>'
                          f'<p class="small muted" style="margin:0 0 4px">{esc(gi.get("why", ""))}</p>'
                          f'<p class="small muted" style="margin:0">{esc(gi.get("limits", ""))}</p></details>')
        tiles += f"""<div class="card" id="{esc(doc["group"])}">
 <div class="card-title">{esc(doc["group_title"])}</div>
 <div class="card-sub" style="margin-bottom:8px">{esc(doc.get("group_note", ""))}</div>
 {intro_html}
 {mods}{more}
</div>"""

    # Блок «Как выглядит интерфейс» на странице ANSYS не рендерится (решение владельца),
    # поэтому и тяжёлые макеты/скрипты для ansys не собираем вовсе.
    # Окна интерфейса на странице продукта: те же макеты, что на страницах
    # модулей (uimock), по одному-два на программу. У ANSYS раздела нет:
    # на его странице остаются 3D-вид и схемы (решение владельца).
    show_interface = product != "ansys"
    interactive_mock = ""
    mock_html = ""
    if show_interface:
        try:
            from uimock import window as uimock_window
            primary = {"kicad": [("eeschema", "Schematic Editor"), ("pcbnew", "PCB Editor")],
                       "knime": [("workbench", "Workbench")]}.get(product, [])
            for mid, label in primary:
                mock_html += uimock_window(product, mid, base, {"id": mid, "title": label})
        except Exception:
            mock_html = ""

    interface_section = ""
    if show_interface:
        interface_section = f"""<h2>Как выглядит интерфейс</h2>
 <p class="muted">Схема окна собрана из иконок установленной версии. Расположение панелей повторяет программу, содержимое условное.</p>
 {mock_html}

 {interactive_mock}"""

    rows = ""
    for doc in docs:
        for m in doc["modules"]:
            rows += (f'<tr data-g="{esc(doc["group"])}">'
                     f'<td style="width:44px">{icon_img(m["icon"], 20, base)}</td>'
                     f'<td><a href="{base}modules/{product}/{m["id"]}.html"><b>{esc(m["title"])}</b></a>'
                     f'<div class="small muted">{esc(m.get("subtitle", ""))}</div></td>'
                     f'<td class="muted">{esc(doc["group_title"])}</td>'
                     f'<td class="small">{esc(shorten(m.get("purpose", ""), 150))}</td></tr>')
    chips = '<span class="chip on" data-filter="all">Все</span>' + "".join(
        f'<span class="chip" data-filter="{esc(d["group"])}">{esc(d["group_title"])}</span>' for d in docs
    )

    inv = load_json(os.path.join(DATA, "inventory.json"))["products"][product]
    return f"""{head(PRODUCT_TITLES[product] + " — Атлас", base, f'<link rel="stylesheet" href="{base}assets/uimock.css?v={ASSET_V}">',
                                fidget=True, product=product)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), (PRODUCT_NAMES[product], "")], base, product)}
<div class="layout">
{sidebar(product, groups, None, base)}
<main>
 <div class="eyebrow">{esc(inv.get("version", ""))}</div>
 <h1 style="display:flex;align-items:center;gap:14px">
  <img src="{base}assets/logos/{product}.png" width="40" height="40" alt="">
  {esc(inv["name"])}
 </h1>
 <p class="lead">{esc(PRODUCT_LEAD[product])}</p>
 <p class="small muted">Установлен: <span class="mono">{esc(inv.get("root", ""))}</span></p>
 <div class="hero-stats">
  <div class="hero-stat"><div class="n">{icon_total}</div><div class="l">иконок в программе</div></div>
  <div class="hero-stat"><div class="n">{len(docs)}</div><div class="l">{plural(len(docs), ("группа", "группы", "групп"))}</div></div>
  <div class="hero-stat"><div class="n">{sum(len(d["modules"]) for d in docs)}</div><div class="l">инструментов</div></div>
 </div>

 <p class="small" style="margin-top:14px">
  <a href="{base}start/{product}.html">Первые шаги</a>
  {f' · <a href="{base}course/{product}.html">Мини-курс</a>' if os.path.exists(os.path.join(DATA, "course", f"{product}.json")) else ""}
  {f' · <a href="{base}labels/{product}.html">Подписи интерфейса</a>' if os.path.exists(os.path.join(DATA, "labels", f"{product}.json")) else ""}
  · <a href="{base}icons/{product}.html">Каталог иконок: {icon_total} шт.</a></p>

 {tracker_progress(product, base=base)}

 {play_block(product, base)}

 <h2>Карта</h2>
 <div class="grid cols-3">{tiles}</div>

 {interface_section}

 {systems_block(product, groups, base, icons_ok)}

 {picker_block(product=product, head_title=f"{PRODUCT_NAMES[product]}: подбор по задаче")}

 {flow_block(product, base, icons_ok)}

 {hotkeys_block(product)}

 {budget_block(product)}

 {errors_block(product)}

 {shots_block(product, base)}

 {diagrams_block(product, base)}

 <h2>Все модули</h2>
 <div class="chips" style="margin-bottom:10px">{chips}</div>
 <input id="table-search" placeholder="Фильтр по названию и описанию" style="width:100%;padding:10px 12px;border-radius:8px;border:1px solid var(--line);background:var(--panel);color:var(--text);font:inherit;margin-bottom:8px">
 <div class="table-wrap"><table id="modules-table"><thead><tr><th scope="col"><span class="vh">Иконка</span></th><th>Модуль</th><th>Группа</th><th>Назначение</th></tr></thead><tbody>{rows}</tbody></table></div>
 <p class="small muted">Полный список установленных продуктов: {", ".join(esc(p["name"]) for p in inv.get("products", []))}.</p>
</main>
</div>

<script src="{base}assets/app.js?v={ASSET_V}" defer></script>
</body></html>"""




def more_block(base):
    items = [
        ("start/ansys.html", "Первые шаги", "короткий вход в каждый продукт", True),
        ("course/ansys.html", "Мини-курсы", "кронштейн, плата, протоколы", bool(glob.glob(os.path.join(DATA, "course", "*.json")))),
        ("labels/ansys.html", "Подписи интерфейса", "английские кнопки по-русски", bool(glob.glob(os.path.join(DATA, "labels", "*.json")))),
        ("glossary.html", "Словарь", "термины с определениями", True),
        ("compare.html", "Сравнение", "до трёх модулей рядом", True),
        ("faq.html", "Вопросы", "частые вопросы", True),
        ("materials.html", "Материалы", "свойства марок", os.path.exists(os.path.join(DATA, "materials.json"))),
        ("mesh.html", "Сетки", "типы и качество", os.path.exists(os.path.join(DATA, "mesh.json"))),
        ("exercises.html", "Задачи", "проверить себя", os.path.exists(os.path.join(DATA, "exercises.json"))),
        ("alternatives.html", "Альтернативы", "когда хватает SolidWorks", os.path.exists(os.path.join(DATA, "alternatives.json"))),
        ("abbr.html", "Аббревиатуры", "CFD, y+, DRC", os.path.exists(os.path.join(DATA, "abbr.json"))),
        ("solvers.html", "Решатели", "метод и цена", os.path.exists(os.path.join(DATA, "solvers.json"))),
        ("pcb-rules.html", "Правила платы", "ток, зазоры, импеданс", os.path.exists(os.path.join(DATA, "pcb-rules.json"))),
        ("heat.html", "Тепло", "h и излучение", os.path.exists(os.path.join(DATA, "heat.json"))),
        ("solvers.html", "Решатели", "метод и цена", os.path.exists(os.path.join(DATA, "solvers.json"))),
        ("pcb-rules.html", "Правила платы", "ток, зазоры, импеданс", os.path.exists(os.path.join(DATA, "pcb-rules.json"))),
        ("heat.html", "Тепло", "h и излучение", os.path.exists(os.path.join(DATA, "heat.json"))),
        ("changelog.html", "Версии", "что меняется", os.path.exists(os.path.join(DATA, "changelog.json"))),
        ("units.html", "Единицы", "СИ и мм-Н-с рядом", os.path.exists(os.path.join(DATA, "units.json"))),
        ("formulas.html", "Формулы", "шпаргалка с единицами", os.path.exists(os.path.join(DATA, "formulas.json"))),
        ("transfers.html", "Связки инструментов", "перенос данных между программами", bool(transfers_body(esc))),
        ("conspect.html", "Конспект по закладкам", "избранные модули на печать", conspect_page is not None),
        ("path.html", "План на месяц", "четыре недели до результата", os.path.exists(os.path.join(DATA, "path.json"))),
        ("icons/ansys.html", "Каталог иконок", "все иконки из программ", True),
        ("credits.html", "Источники", "лицензии скриншотов", True),
    ]
    seen = set()
    uniq = []
    for href, title, sub, ok in items:
        if href in seen:
            continue
        seen.add(href)
        uniq.append((href, title, sub, ok))
    cards = "".join(
        f'<a class="card pad-sm" href="{base}{href}"><div class="card-title" style="font-size:14px">{esc(title)}</div>'
        f'<div class="card-sub">{esc(sub)}</div></a>'
        for href, title, sub, ok in uniq if ok
    )
    return f'<h2>Ещё в атласе</h2><div class="grid cols-4" style="gap:8px">{cards}</div>'


def index_page(groups, icons, tasks):
    base = ""
    total = sum(len(d["modules"]) for p in groups for d in groups[p])
    cards = ""
    for p in PRODUCT_ORDER:
        docs = groups.get(p, [])
        n = sum(len(d["modules"]) for d in docs)
        cards += f"""<a class="card" href="products/{p}.html" style="border-top:3px solid {PRODUCT_COLORS[p]}">
 <div style="display:flex;gap:12px;align-items:center;margin-bottom:8px">
  <img src="assets/logos/{p}.png" width="30" height="30" alt="">
  <div><div class="card-title">{esc(PRODUCT_TITLES[p])}</div><div class="card-sub">{n} страниц модулей</div></div>
 </div>
 <p class="small muted" style="margin:0">{esc(PRODUCT_LEAD[p])}</p>
</a>"""

    try:
        from blocks_mock2 import mock_cells_json as _mock_cells_json, mock_js as _mock_js
        # Данные — до разметки (макеты читают их сразу), поведение — после
        # разметки: скрипт ищет .mk2-mock в момент выполнения.
        _MK_JSON = '<script>window.ATLAS_MOCK_CELLS = %s;</script>' % _mock_cells_json()
        _MK_JS = '<script>' + _mock_js() + '</script>'
    except Exception:
        _MK_JSON = ""
        _MK_JS = ""
    mk_ansys = workbench_mock_html(esc)
    def _icons_ok(ref):
        return os.path.exists(os.path.join(SITE, "assets", ref))

    try:
        from blocks_mock2 import kicad_mock_html, knime_mock_html
        mk_kicad = kicad_mock_html(esc, _icons_ok)
        mk_knime = knime_mock_html(esc, _icons_ok)
    except (ImportError, TypeError, NameError, AttributeError):
        mk_kicad = "<p class=\"muted\">Макет KiCad готовится.</p>"
        mk_knime = "<p class=\"muted\">Макет KNIME готовится.</p>"
    pk_ansys = picker_block(product="ansys", head_title="ANSYS: подбор модуля", level=3)
    pk_kicad = picker_block(product="kicad", head_title="KiCad: подбор редактора", level=3)
    pk_knime = picker_block(product="knime", head_title="KNIME: подбор узла", level=3)
    if not pk_ansys:
        pk_ansys = "<p class=\"muted\">Данные подбора ANSYS не найдены.</p>"

    # Реестр модулей для статичной разметки подбора по задаче: индекс поиска
    # грузится лениво (его может не быть в window), поэтому карточки готовим
    # на сборке, а скрипт только переключает готовые панели.
    reg = {}
    for _p in PRODUCT_ORDER:
        for _doc in groups[_p]:
            for _m in _doc["modules"]:
                reg[_m["id"]] = {
                    "t": _m["title"],
                    "u": f"modules/{_p}/{_m['id']}.html",
                    "i": f"assets/icons/{_m['icon']}" if _m.get("icon") else "",
                }
    panes = []
    for _i, _t in enumerate(tasks or []):
        _cards = []
        for _pick in _t.get("picks", []):
            _m = reg.get(_pick.get("id"))
            if not _m:
                continue
            _img = (f'<img src="{_m["i"]}" width="26" height="26" '
                    'style="object-fit:contain" alt="">') if _m["i"] else ""
            _cards.append(
                f'<a class="card pad-sm" href="{_m["u"]}">'
                '<div style="display:flex;gap:12px;align-items:center">' + _img +
                f'<div><div class="card-title">{esc(_m["t"])}</div>'
                f'<div class="card-sub">{esc(_pick.get("why", ""))}</div></div></div></a>')
        panes.append(
            f'<div class="wizard-pane" data-k="{esc(_t["key"])}"' + ("" if _i == 0 else " hidden") + '>'
            f'<p class="muted">{esc(_t.get("note", ""))}</p>' + "".join(_cards) + '</div>')
    wizard = ""
    if tasks:
        wiz_buttons = "".join(
            '<button data-k="%s">%s</button>' % (esc(t["key"]), esc(t["title"])) for t in tasks)
        wizard = (
            '<div class="wizard" id="wizard">'
            '<p class="muted">Выберите, что нужно получить. Список собран из страниц атласа, '
            'порядок — от самого прямого инструмента к обходному.</p>'
            f'<div class="wizard-q">{wiz_buttons}</div>'
            f'<div class="wizard-out">{"".join(panes)}</div></div>')

    return f"""{head("Атлас инструментов: ANSYS, KiCad, KNIME", base)}
{search_overlay(base)}
{topbar([("Атлас", "")], base)}
<div class="layout" style="grid-template-columns:1fr">
<main style="max-width:1240px;margin:0 auto">
 <section class="hero">
  <div>
   <div class="eyebrow">Инженерный атлас · {esc(PRODUCT_TITLES["ansys"])} · {esc(PRODUCT_TITLES["kicad"])} · {esc(PRODUCT_TITLES["knime"])}</div>
   <h1>Что чем считать и в чём рисовать</h1>
   <p class="lead">Разбор установленных на этой машине инструментов: зачем каждый модуль, когда он врёт, что взять вместо него. Иконки и панели взяты из самих программ.</p>
   <div class="start-here" id="start-here">
    <div class="sh-head">Начни здесь: 20 минут</div>
    <ol class="sh-list">
     <li><a href="start/ansys.html"><b>Первые шаги</b></a> <span class="sh-t">6 мин</span> — где в Workbench материалы, геометрия и сетка</li>
     <li><a href="course/ansys.html"><b>Мини-курс</b></a> <span class="sh-t">9 мин</span> — кронштейн от эскиза до запаса прочности</li>
     <li><a href="glossary.html"><b>Словарь</b></a> <span class="sh-t">5 мин</span> — 93 термина, без которых расчёт читается как шифр</li>
    </ol>
   </div>
   <div class="hero-stats">
    <div class="hero-stat"><div class="n">{total}</div><div class="l">страниц модулей</div></div>
    <div class="hero-stat"><div class="n">{ru_num(icon_count(icons))}</div><div class="l">иконок из бинарников</div></div>
    <div class="hero-stat"><div class="n">3</div><div class="l">основных пакета</div></div>
   </div>
  </div>
  <div class="card">
   <div class="card-title">Как читать</div>
   <ol class="steps" style="margin-bottom:0">
    <li>Выберите продукт карточкой ниже или поиском.</li>
    <li>На странице модуля смотрите «Когда брать» и «Когда нельзя»: этого хватает для 80 % решений.</li>
    <li>Пример показывает порядок действий на задаче, похожей на вашу.</li>
    <li>Поиск по Ctrl K ищет по названиям, тегам и описаниям.</li>
   </ol>
  </div>
 </section>

 <div id="recent" class="recent" hidden></div>

 {tracker_progress()}

 <h2 id="podbor">Подбор модуля по задаче</h2>
 <p class="muted">Выберите программу — вопросы и модули у каждой свои.</p>
 <div class="pk-tabs" role="tablist" aria-label="Программа для подбора">
  <button type="button" class="pk-tab on" data-pk="ansys" role="tab" aria-selected="true">ANSYS</button>
  <button type="button" class="pk-tab" data-pk="kicad" role="tab" aria-selected="false">KiCad</button>
  <button type="button" class="pk-tab" data-pk="knime" role="tab" aria-selected="false">KNIME</button>
  <button type="button" class="pk-tab" data-pk="task" role="tab" aria-selected="false">Или: типовая задача</button>
 </div>
 <div class="pk-panes">
  <div class="pk-pane" data-pk="ansys">{pk_ansys}</div>
  <div class="pk-pane" data-pk="kicad" hidden>{pk_kicad}</div>
  <div class="pk-pane" data-pk="knime" hidden>{pk_knime}</div>
  <div class="pk-pane" data-pk="task" hidden>{wizard}</div>
 </div>


 <h2>Продукты</h2>
 <div class="grid cols-3">{cards}</div>
 <p class="small"><a href="toolbox.html">Полный состав Toolbox Workbench: 78 систем по четырём группам</a>
  · <a href="practice.html">Практика: 20 производственных примеров от гибки до сборки</a>
  · <a href="protocols.html">Протоколы испытаний: что это и как читать</a></p>

 {_MK_JSON}
 <h2 id="interface">Как выглядит интерфейс</h2>
 <p class="muted">Выберите программу — макет окна собран из иконок установленной версии.
 Нажмите на блок — справа откроется объяснение: что это и что проверять.</p>
 <div class="pk-tabs" role="tablist" aria-label="Программа для макета">
  <button type="button" class="pk-tab on" data-mk="ansys" role="tab" aria-selected="true">ANSYS</button>
  <button type="button" class="pk-tab" data-mk="kicad" role="tab" aria-selected="false">KiCad</button>
  <button type="button" class="pk-tab" data-mk="knime" role="tab" aria-selected="false">KNIME</button>
 </div>
 <div class="mk-panes">
  <div class="mk-pane" data-mk="ansys">{mk_ansys}</div>
  <div class="mk-pane" data-mk="kicad" hidden>{mk_kicad}</div>
  <div class="mk-pane" data-mk="knime" hidden>{mk_knime}</div>
 </div>
 {_MK_JS}

 {cases_block("")}

 <h2>Что чем решается</h2>
 <div class="table-wrap"><table style="min-width:560px">
  <thead><tr><th>Задача</th><th>Инструмент</th><th>Почему он</th></tr></thead>
  <tbody>
   <tr><td>Прочность, тепло, течение, поле</td><td><b>ANSYS</b></td><td>решатели на конечных элементах и объёмах, лицензия на этой машине</td></tr>
   <tr><td>Печатная плата от схемы до Gerber</td><td><b>KiCad</b></td><td>полный цикл, без ограничений на слои и размер</td></tr>
   <tr><td>Обработка протоколов и датчиков</td><td><b>KNIME</b></td><td>поток узлов повторяется, не нужно писать скрипт заново</td></tr>
   <tr><td>Геометрия под расчёт</td><td><b>КОМПАС, SpaceClaim</b></td><td>правка модели до сетки: снятие фасок, заполнение щелей (КОМПАС вне атласа)</td></tr>
  </tbody>
 </table></div>

 {more_block("")}

 <h2>О данных</h2>
 <p class="small muted">Версии и пути взяты с этой машины: ANSYS 2024 R1 в <span class="mono">D:\\ANSYS Inc\\v241</span>,
 KiCad 9.0.3 в <span class="mono">D:\\KiCad</span>, KNIME 5.12.1 в <span class="mono">C:\\Program Files\\KNIME</span>.
 Иконки извлечены из <span class="mono">images.tar.gz</span> KiCad, jar-файлов KNIME и каталога Ribbon Workbench.
 Ссылки ведут в официальную документацию. <a href="credits.html">Источники скриншотов</a>.</p>
</main>
</div>
<script>window.ATLAS_TASKS = {json.dumps(tasks or [], ensure_ascii=False)};</script>
<script>window.ATLAS_WB_CELLS = {wb_cells_json()};</script>

<script src="assets/app.js?v={ASSET_V}" defer></script>
</body></html>"""




def quickstart_page(product, base):
    qs = load_json(os.path.join(DATA, "quickstart.json"), {}).get(product)
    if not qs:
        return ""
    steps = "".join(
        f'<div class="card pad-sm" style="display:flex;gap:12px;align-items:flex-start">'
        f'<div class="icon-block" style="width:38px;height:38px">{icon_img(s["i"], 24, base)}</div>'
        f'<div><div class="card-title" style="font-size:14px">{esc(s["t"])}</div>'
        f'<div class="card-sub">{esc(s["d"])}</div></div></div>'
        for s in qs["steps"]
    )
    pits = "".join(f"<li>{esc(x)}</li>" for x in qs.get("pitfalls", []))
    return f"""{head(qs["title"] + " — Атлас", base)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), (PRODUCT_NAMES[product], f"products/{product}.html"), ("Первые шаги", "")], base, product)}
<div class="layout" style="grid-template-columns:1fr">
<main style="max-width:860px;margin:0 auto">
 <div class="eyebrow">{esc(PRODUCT_TITLES[product])}</div>
 <h1>{esc(qs["title"])}</h1>
 <p class="lead">{esc(qs["lead"])}</p>
 <h2>Порядок</h2>
 <div class="grid" style="gap:8px">{steps}</div>
 <h2>Где обычно спотыкаются</h2>
 <div class="panel bad"><ul class="clean bad">{pits}</ul></div>
 <div class="pager"><a href="{base}products/{product}.html"><div class="p-dir">Назад</div><div class="p-name">Все модули {esc(PRODUCT_NAMES[product])}</div></a></div>
</main>
</div>
<script src="{base}assets/app.js?v={ASSET_V}" defer></script>
</body></html>"""


def glossary_terms_with_ids():
    """Все термины словаря с устойчивыми номерами: страница и поиск должны
    ссылаться на один и тот же якорь term-N."""
    g = load_json(os.path.join(DATA, "glossary.json"), {}) or {}
    extra = load_json(os.path.join(DATA, "glossary-extra.json"), {}) or {}
    groups = list(g.get("groups", [])) + list(extra.get("groups", []))
    out, n = [], 0
    for grp in groups:
        for t in grp.get("terms", []):
            n += 1
            out.append((n, grp, t))
    return out


# Пять групп словаря получают схему из assets/diagrams: термин без картинки
# читается хуже, чем схема с подписью.
GLOSS_DIAGRAMS = {
    "Прочность и динамика": ("static-vs-modal.svg",
                             "Статика и модальный расчёт: одна модель, разные вопросы к ней."),
    "Тепло и течение": ("thermal-path.svg",
                         "Тепловой путь: от источника до воздуха, сопротивления складываются."),
    "Печатные платы": ("pcb-stackup.svg",
                        "Разрез платы: слои, толщины и зазор до слоя земли."),
    "Данные": ("knime-flow.svg",
               "Поток узлов: один узел — одно преобразование таблицы."),
    "Общее": ("decision-static-dynamic.svg",
              "Выбор постановки до сетки: статика, модальный или явный расчёт."),
}


def _inline_diagram(name):
    """SVG вставляется в разметку, а не через <img>: схема рисуется currentColor
    и должна наследовать цвет текста темы.

    Внутренние id (градиенты, маркеры, aria-ссылки) разносятся с префиксом схемы:
    пять схем на одной странице иначе дают дубли id.
    """
    path = os.path.join(SITE, "assets", "diagrams", name)
    try:
        with open(path, encoding="utf-8") as f:
            svg = f.read()
    except OSError:
        return ""
    svg = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", svg)
    svg = re.sub(r"<!DOCTYPE[^>]*>\s*", "", svg, flags=re.I)
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    ids = re.findall(r'\sid="([^"]+)"', svg)
    for old in set(ids):
        new = f"gl-{slug}-{old}"
        svg = svg.replace(f'id="{old}"', f'id="{new}"')
        svg = re.sub(r"#" + re.escape(old) + r"(?![-\w])", "#" + new, svg)
    # aria-labelledby перечисляет id через пробел
    def _labels(m):
        return m.group(1) + " ".join(f"gl-{slug}-{x}" for x in m.group(2).split()) + m.group(3)
    svg = re.sub(r'(aria-labelledby=")([^"]+)(")', _labels, svg)
    return svg.strip()


def glossary_page(base):
    terms = glossary_terms_with_ids()
    total = len(terms)
    by_group = {}
    for i, grp, t in terms:
        by_group.setdefault(grp.get("title", ""), []).append((i, t))
    blocks = []
    figures = 0
    for grp in (load_json(os.path.join(DATA, "glossary.json"), {}) or {}).get("groups", []) + \
               (load_json(os.path.join(DATA, "glossary-extra.json"), {}) or {}).get("groups", []):
        title = grp.get("title", "")
        rows = ""
        for i, t in by_group.get(title, []):
            rows += (f'<div class="term" id="term-{i}" '
                     f'data-n="{esc((t["t"] + " " + t["d"]).lower())}">'
                     f'<div class="term-t">{esc(t["t"])}</div>'
                     f'<div class="term-d">{esc(t["d"])}</div></div>')
        fig_html = ""
        dg = GLOSS_DIAGRAMS.get(title)
        if dg:
            svg = _inline_diagram(dg[0])
            if svg:
                figures += 1
                fig_html = (f'<figure class="gl-fig">{svg}'
                            f'<figcaption>{esc(dg[1])}</figcaption></figure>')
        blocks.append(f'<section class="gl-group"><h2>{esc(title)}</h2>'
                      f'{fig_html}<div class="terms">{rows}</div></section>')
    return f"""{head("Словарь — Атлас", base)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), ("Словарь", "")], base)}
<div class="layout" style="grid-template-columns:1fr">
<main style="max-width:900px;margin:0 auto">
 <h1>Словарь</h1>
 <p class="lead">{total} терминов из разделов атласа: то, что требуется понимать до первого расчёта. {figures} схем при группах.</p>
 <input id="gl-search" placeholder="Фильтр: контакт, демпфирование, DRC, PSD, запас, предел" style="width:100%;padding:10px 12px;border-radius:8px;border:1px solid var(--line);background:var(--panel);color:var(--text);font:inherit;margin:10px 0 4px">
 <div class="small muted" id="gl-count" role="status" aria-live="polite">Найдено {total} из {total}</div>
 <p class="small muted" id="gl-empty" hidden>Ни одного термина по этому запросу. Проверьте слово или очистите поле.</p>
 {''.join(blocks)}
</main>
</div>
<script>
(function () {{
  var box = document.getElementById('gl-search');
  var items = Array.prototype.slice.call(document.querySelectorAll('.term'));
  var cnt = document.getElementById('gl-count');
  var empty = document.getElementById('gl-empty');
  var groups = Array.prototype.slice.call(document.querySelectorAll('.gl-group'));
  function norm(s) {{ return (s || '').toLowerCase().replace(/ё/g, 'е'); }}
  function upd() {{
    var q = norm(box.value.trim()), n = 0;
    items.forEach(function (e) {{
      var ok = !q || norm(e.dataset.n).indexOf(q) >= 0;
      e.style.display = ok ? '' : 'none'; if (ok) n++;
    }});
    groups.forEach(function (g) {{
      var shown = g.querySelectorAll('.term:not([style*="display: none"])').length;
      g.hidden = !shown;
    }});
    cnt.textContent = 'Найдено ' + n + ' из ' + items.length;
    empty.hidden = n !== 0;
  }}
  box.addEventListener('input', upd); upd();
}})();
</script>
</body></html>"""




def load_index_meta(base):
    meta = {}
    for p in PRODUCT_ORDER:
        for path in glob.glob(os.path.join(DATA, p, "*.json")):
            doc = load_json(path, {})
            for m in doc.get("modules", []):
                meta[m["id"]] = (p, m)
    return meta


def case_page(case, base, meta):
    steps = ""
    for st in case["steps"]:
        item = meta.get(st["id"])
        if not item:
            continue
        p, m = item
        steps += (f'<a class="card pad-sm" href="{base}modules/{p}/{m["id"]}.html" '
                  f'style="display:flex;gap:12px;align-items:center;margin-bottom:8px">'
                  f'<div class="icon-block" style="width:40px;height:40px">{icon_img(m["icon"], 26, base)}</div>'
                  f'<div><div class="card-title" style="font-size:14px">{esc(m["title"])}</div>'
                  f'<div class="card-sub">{esc(st["act"])}</div></div></a>')
    return f"""{head(case["title"] + " — Атлас", base)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), ("Применения", "index.html#cases"), (case["title"], "")], base)}
<div class="layout" style="grid-template-columns:1fr">
<main style="max-width:860px;margin:0 auto">
 <div class="eyebrow">Применение</div>
 <h1>{esc(case["title"])}</h1>
 <p class="lead">{esc(case["lead"])}</p>
 <h2>Порядок работы</h2>
 {steps}
 <div class="result-line"><b>Что получается на выходе.</b> {esc(case["out"])}</div>
 <div class="pager"><a href="{base}index.html#cases"><div class="p-dir">Назад</div><div class="p-name">Все применения</div></a></div>
</main>
</div>
<script src="{base}assets/app.js?v={ASSET_V}" defer></script>
</body></html>"""


def cases_block(base):
    data = load_json(os.path.join(DATA, "use-cases.json"), {})
    cards = "".join(
        f'<a class="card" href="{base}cases/{c["id"]}.html"><div class="card-title">{esc(c["title"])}</div>'
        f'<div class="card-sub">{esc(c["lead"])}</div>'
        f'<div class="small muted" style="margin-top:8px">{len(c["steps"])} {plural(len(c["steps"]), ("шаг", "шага", "шагов"))}</div></a>'
        for c in data.get("cases", [])
    )
    return f'<h2 id="cases">Применения</h2><div class="grid cols-4">{cards}</div>'




def shots_block(product, base):
    shots = load_json(os.path.join(DATA, "shots.json"), {}).get(product, [])
    shots += load_json(os.path.join(DATA, "shots-extra.json"), {}).get(product, [])
    if not shots:
        return ""
    def _wh(fn):
        d = img_dims(os.path.join(SITE, "assets", "shots", fn))
        return (f' width="{d[0]}" height="{d[1]}"' if d else "")

    items = "".join(
        f'<figure class="shot" style="margin:0" data-title="{esc(x["title"])}">'
        f'<img src="{base}assets/shots/{esc(x["file"])}" alt="{esc(x["title"])}"'
        f'{_wh(x["file"])} loading="lazy" '
        f'style="width:100%;border-radius:8px;border:1px solid var(--line)">'
        f'<figcaption class="small muted" style="margin-top:6px">{esc(x["title"])}. {esc(x["note"])} '
        f'Автор: {esc(x["author"])}, {esc(x["license"])}, '
        f'<a href="{esc(x["source"])}" target="_blank" rel="noopener">источник</a>.</figcaption></figure>'
        for x in shots
    )
    return f'<h2>Скриншоты</h2><div class="grid cols-2">{items}</div>'


def credits_page(base):
    shots = load_json(os.path.join(DATA, "shots.json"), {})
    extra = load_json(os.path.join(DATA, "shots-extra.json"), {})
    for k, v in extra.items():
        shots.setdefault(k, [])
        shots[k] = shots[k] + v
    rows = ""
    for p, items in shots.items():
        for x in items:
            rows += (f'<tr><td><a href="{base}products/{p}.html">{esc(PRODUCT_NAMES.get(p, p))}</a></td>'
                     f'<td>{esc(x["title"])}</td><td>{esc(x["author"])}</td>'
                     f'<td><a href="{esc(x["license_url"])}" target="_blank" rel="noopener">{esc(x["license"])}</a></td>'
                     f'<td><a href="{esc(x["source"])}" target="_blank" rel="noopener"> Commons</a></td></tr>')
    return f"""{head("Источники изображений — Атлас", base)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), ("Источники", "")], base)}
<div class="layout" style="grid-template-columns:1fr"><main style="max-width:900px;margin:0 auto">
 <h1>Источники изображений</h1>
 <p class="lead">Иконки взяты из установленных программ, права на них принадлежат производителям.
 Скриншоты заимствованы из Викисклада по свободным лицензиям.</p>
 <div class="table-wrap"><table><thead><tr><th>Раздел</th><th>Изображение</th><th>Автор</th><th>Лицензия</th><th scope="col"><span class="vh">Иконка</span></th></tr></thead>
 <tbody>{rows}</tbody></table></div>
 <p class="small muted">Изменения скриншотов: нет, кадры вставлены целиком.</p>
</main></div>
<script src="{base}assets/app.js?v={ASSET_V}" defer></script>
</body></html>"""




HOTKEYS = [
    ("Eeschema", [("A", "добавить символ"), ("P", "добавить питание"), ("W", "провод"),
                  ("L", "локальная метка"), ("E", "свойства элемента"), ("Ctrl+S", "сохранить")]),
    ("Pcbnew", [("X", "трассировка дорожки"), ("V", "переходное отверстие"), ("R", "поворот"),
                ("F", "перевернуть на другую сторону"), ("M", "перенос"), ("Del", "удалить")]),
]


def hotkeys_block(product):
    if product != "kicad":
        return ""
    cols = ""
    for title, keys in HOTKEYS:
        rows = "".join(f'<div class="mk-kv"><span>{esc(k)}</span><b>{esc(v)}</b></div>' for k, v in keys)
        cols += f'<div class="card"><div class="card-title">{esc(title)}</div>{rows}</div>'
    return ('<h2>Горячие клавиши</h2><p class="muted">Значения по умолчанию; полный список в '
            'Preferences, Hotkeys.</p><div class="grid cols-2">' + cols + '</div>')




def compare_page(base):
    return f"""{head("Сравнение модулей — Атлас", base)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), ("Сравнение", "")], base)}
<div class="layout" style="grid-template-columns:1fr"><main style="max-width:1240px;margin:0 auto">
 <h1>Сравнение модулей</h1>
 <p class="lead">Выберите два или три модуля из любых продуктов.</p>
 <div class="grid cols-3" style="margin-bottom:16px">
  <label class="small muted">Первый<select class="cmp-sel" id="cmp0" style="width:100%;padding:8px;margin-top:4px;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:8px"></select></label>
  <label class="small muted">Второй<select class="cmp-sel" id="cmp1" style="width:100%;padding:8px;margin-top:4px;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:8px"></select></label>
  <label class="small muted">Третий (необязательно)<select class="cmp-sel" id="cmp2" style="width:100%;padding:8px;margin-top:4px;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:8px"></select></label>
 </div>
 <div id="cmp-out"></div>
</main></div>
<script src="{base}assets/modules-data.js"></script>
<script>
(function () {{
  var data = window.ATLAS_DATA || {{}};
  var ids = Object.keys(data);
  var sels = [0,1,2].map(function (i) {{ return document.getElementById('cmp' + i); }});
  var out = document.getElementById('cmp-out');
  function fill(sel) {{
    sel.innerHTML = '<option value="">не выбрано</option>' + ids.map(function (id) {{
      var m = data[id];
      return '<option value="' + id + '">' + m.p + ' · ' + m.t + '</option>';
    }}).join('');
  }}
  sels.forEach(fill);
  function row(label, fn) {{
    var cells = sels.map(function (s) {{
      var m = data[s.value];
      return '<td>' + (m ? fn(m) : '') + '</td>';
    }}).join('');
    return '<tr><th style="width:150px">' + label + '</th>' + cells + '</tr>';
  }}
  function draw() {{
    var chosen = sels.filter(function (s) {{ return s.value; }});
    if (!chosen.length) {{ out.innerHTML = '<p class="muted">Выберите хотя бы один модуль.</p>'; return; }}
    var head = sels.map(function (s) {{
      var m = data[s.value];
      return '<th>' + (m ? '<img src="' + m.i + '" width="22" height="22" alt="" style="vertical-align:-5px;margin-right:6px">' + m.t : '') + '</th>';
    }}).join('');
    out.innerHTML = '<div class="table-wrap"><table><thead><tr><th scope="col"><span class="vh">Иконка</span></th>' + head + '</tr></thead><tbody>' +
      row('Назначение', function (m) {{ return m.u; }}) +
      row('Когда брать', function (m) {{ return '<ul class="clean ok" style="margin:0">' + m.w.map(function (x) {{ return '<li>' + x + '</li>'; }}).join('') + '</ul>'; }}) +
      row('Когда нельзя', function (m) {{ return '<ul class="clean bad" style="margin:0">' + m.n.map(function (x) {{ return '<li>' + x + '</li>'; }}).join('') + '</ul>'; }}) +
      row('Ограничения', function (m) {{ return '<ul class="clean" style="margin:0">' + m.l.map(function (x) {{ return '<li>' + x + '</li>'; }}).join('') + '</ul>'; }}) +
      row('Пример', function (m) {{ return m.e; }}) +
      row('Ссылка', function (m) {{ return '<a href="' + m.h + '">Открыть страницу</a>'; }}) +
      '</tbody></table></div>';
    out.querySelectorAll('img').forEach(function (img) {{ img.src = new URL(img.getAttribute('src'), document.baseURI).href; }});
  }}
  var pre = new URLSearchParams(location.search).get('a');
  if (pre && data[pre]) {{
    sels[0].value = pre;
    var cmp = (data[pre].c || []).filter(function (x) {{ return data[x]; }});
    if (cmp[0]) sels[1].value = cmp[0];
    if (cmp[1]) sels[2].value = cmp[1];
  }}
  sels.forEach(function (s) {{ s.addEventListener('change', draw); }});
  draw();
}})();
</script>
</body></html>"""




def budget_block(product):
    if product != "ansys":
        return ""
    rows = [
        ("Static Structural", "минуты", "один линейный расчёт на 10⁵–10⁶ элементов"),
        ("Modal", "минуты", "10 форм, тот же порядок сетки"),
        ("Harmonic Response", "десятки минут", "сотни частотных точек по модальной базе"),
        ("Transient Structural", "часы", "тысячи шагов, каждый шаг — система уравнений"),
        ("Explicit Dynamics", "часы", "миллионы шагов по времени, шаг из скорости звука"),
        ("Fluent, стационарно", "десятки минут — часы", "500–2000 итераций до стабилизации расходов"),
        ("Fluent, LES", "сутки", "мелкая сетка и малый шаг, считают на кластере"),
    ]
    body = "".join(f'<tr><td><b>{esc(a)}</b></td><td>{esc(b)}</td><td class="muted">{esc(c)}</td></tr>' for a, b, c in rows)
    return ('<h2>Сколько это займёт</h2>'
            '<p class="muted">Порядок времени на настольной машине при сетке 10⁵–10⁶ элементов. '
            'Точное время зависит от модели и числа ядер.</p>'
            '<div class="table-wrap"><table><thead><tr><th>Расчёт</th><th>Время</th><th>Из чего складывается</th></tr></thead>'
            f'<tbody>{body}</tbody></table></div>')




def faq_page(base):
    items = load_json(os.path.join(DATA, "faq.json"), {}).get("items", [])
    items += load_json(os.path.join(DATA, "faq-extra.json"), {}).get("items", [])
    meta = load_index_meta(base)
    blocks = ""
    for i, it in enumerate(items, 1):
        links = "".join(
            f'<a class="badge" href="{base}modules/{meta[x][0]}/{x}.html">{esc(meta[x][1]["title"])}</a>'
            for x in it.get("refs", []) if x in meta
        )
        blocks += (f'<details class="panel" style="margin-bottom:8px"><summary style="cursor:pointer;font-weight:600">'
                   f'{esc(it["q"])}</summary><p style="margin-top:10px">{annotate(it["a"])}</p>'
                   f'<div class="chips">{links}</div></details>')
    return f"""{head("Вопросы — Атлас", base)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), ("Вопросы", "")], base)}
<div class="layout" style="grid-template-columns:1fr"><main style="max-width:860px;margin:0 auto">
 <h1>Вопросы, которые возникают первыми</h1>
 <p class="lead">Короткие ответы со ссылками на страницы модулей. Разверните вопрос.</p>
 {blocks}
</main></div>
<script src="{base}assets/app.js?v={ASSET_V}" defer></script>
</body></html>"""




def errors_block(product):
    rows = load_json(os.path.join(DATA, "errors.json"), {}).get(product, [])
    rows = rows + load_json(os.path.join(DATA, "errors-extra.json"), {}).get(product, [])
    if not rows:
        return ""
    body = "".join(
        f'<tr><td><b>{esc(r["s"])}</b></td><td class="muted">{esc(r["c"])}</td><td>{esc(r["a"])}</td></tr>'
        for r in rows
    )
    return ('<h2>Если не работает</h2><p class="muted">Симптом, причина, действие. Проверять сверху вниз: '
            'сначала причина, потом настройка.</p>'
            '<div class="table-wrap"><table style="min-width:640px"><thead><tr>'
            '<th>Симптом</th><th>Причина</th><th>Что сделать</th></tr></thead>'
            f'<tbody>{body}</tbody></table></div>')




def labels_page(product, base):
    data = load_json(os.path.join(DATA, "labels", f"{product}.json"), None)
    if not data:
        return None
    blocks = ""
    total = 0
    for grp in data.get("groups", []):
        rows = ""
        for it in grp.get("items", []):
            total += 1
            rows += (f'<tr data-n="{esc((it["en"] + " " + it["ru"]).lower())}">'
                     f'<td class="mono">{esc(it["en"])}</td><td><b>{esc(it["ru"])}</b></td>'
                     f'<td class="muted">{esc(it.get("note", ""))}</td></tr>')
        blocks += f'<h2>{esc(grp["title"])}</h2><div class="table-wrap"><table><thead><tr><th>В программе</th><th>По-русски</th><th>Что делает</th></tr></thead><tbody>{rows}</tbody></table></div>'
    return f"""{head("Подписи интерфейса " + PRODUCT_NAMES[product] + " — Атлас", base)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), (PRODUCT_NAMES[product], f"products/{product}.html"), ("Подписи", "")], base, product)}
<div class="layout" style="grid-template-columns:1fr"><main style="max-width:900px;margin:0 auto">
 <h1>Подписи интерфейса {esc(PRODUCT_TITLES[product])}</h1>
 <p class="lead">Английские названия кнопок и пунктов меню с переводом: {total} строк. Поиск идёт по названию и описанию.</p>
 <input id="lab-search" placeholder="Фильтр: mesh, support, join" style="width:100%;padding:10px 12px;border-radius:8px;border:1px solid var(--line);background:var(--panel);color:var(--text);font:inherit;margin:10px 0 4px">
 <div class="small muted" id="lab-count"></div>
 {blocks}
</main></div>
<script>
(function () {{
  var box = document.getElementById('lab-search');
  var rows = Array.prototype.slice.call(document.querySelectorAll('tbody tr'));
  var cnt = document.getElementById('lab-count');
  function upd() {{
    var q = box.value.toLowerCase().trim(), n = 0;
    rows.forEach(function (r) {{ var ok = !q || r.dataset.n.indexOf(q) >= 0; r.style.display = ok ? '' : 'none'; if (ok) n++; }});
    cnt.textContent = 'Показано ' + n + ' из ' + rows.length;
  }}
  box.addEventListener('input', upd); upd();
}})();
</script>
<script src="{base}assets/app.js?v={ASSET_V}" defer></script>
</body></html>"""


def course_page(product, base, data=None):
    if data is None:
        data = load_json(os.path.join(DATA, "course", f"{product}.json"), None)
    if not data:
        return None
    steps = ""
    for st in data.get("steps", []):
        steps += (f'<div class="card" style="margin-bottom:10px">'
                  f'<div style="display:flex;gap:12px"><div class="num-circle">{esc(st.get("n", ""))}</div>'
                  f'<div><div class="card-title">{esc(st.get("t", ""))}</div>'
                  f'<p style="margin:6px 0 4px">{esc(st.get("do", "").replace("`", ""))}</p>'
                  f'<p class="small muted" style="margin:0 0 2px"><b>На экране:</b> {esc(st.get("see", "").replace("`", ""))}</p>'
                  f'<p class="small muted" style="margin:0"><b>Проверка:</b> {esc(st.get("tip", "").replace("`", ""))}</p>'
                  f'</div></div></div>')
    checks = "".join(f"<li>{esc(x)}</li>" for x in data.get("checks", []))
    adv = sorted(glob.glob(os.path.join(DATA, "course-adv", "*.json")))
    links = ""
    for path in adv:
        d = load_json(path, {})
        if d.get("product") != product or d.get("title") == data.get("title"):
            continue
        name = os.path.basename(path).replace(".json", "")
        links += (f'<a class="card pad-sm" href="{base}course/adv-{name}.html" style="display:block;margin-bottom:6px">'
                  f'<div class="card-title" style="font-size:14px">{esc(d.get("title", name))}</div>'
                  f'<div class="card-sub">{esc(d.get("time", ""))}</div></a>')
    extra_courses = (f'<h2>Другие курсы</h2>{links}') if links else ""
    return f"""{head(data["title"] + " — Атлас", base)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), (PRODUCT_NAMES[product], f"products/{product}.html"), ("Мини-курс", "")], base, product)}
<div class="layout" style="grid-template-columns:1fr"><main style="max-width:900px;margin:0 auto">
 <div class="eyebrow">Мини-курс · {esc(data.get("time", ""))}</div>
 <h1>{esc(data["title"])}</h1>
 <p class="lead">{esc(data.get("lead", "").replace("`", ""))}</p>
 <h2>Шаги</h2>
 {steps}
 <h2>Проверки в конце</h2>
 <div class="panel good"><ul class="clean ok">{checks}</ul></div>
 {extra_courses}
 <div class="pager"><a href="{base}products/{product}.html"><div class="p-dir">Назад</div><div class="p-name">Все модули {esc(PRODUCT_NAMES[product])}</div></a></div>
</main></div>
<script src="{base}assets/app.js?v={ASSET_V}" defer></script>
</body></html>"""




def path_page(base):
    data = load_json(os.path.join(DATA, "path.json"), None)
    if not data:
        return None
    meta = load_index_meta(base)
    weeks = ""
    for w in data.get("weeks", []):
        items = ""
        for it in w.get("items", []):
            link = ""
            if it.get("id") in meta:
                prod, m = meta[it["id"]]
                link = (f'<a href="{base}modules/{prod}/{it["id"]}.html" style="display:flex;gap:8px;align-items:center;margin-top:6px">'
                        f'{icon_img(m["icon"], 20, base)}<span>{esc(m["title"])}</span></a>')
            items += (f'<div style="padding:8px 0;border-bottom:1px dashed var(--line-soft)">'
                      f'<b>{esc(it.get("t", ""))}</b><div class="small muted">{esc(it.get("why", ""))}</div>{link}</div>')
        weeks += (f'<div class="card" style="margin-bottom:12px"><div class="eyebrow">Неделя {esc(w.get("n", ""))}</div>'
                  f'<div class="card-title" style="font-size:18px">{esc(w.get("title", ""))}</div>'
                  f'<p class="muted" style="margin:4px 0 8px">{esc(w.get("goal", ""))}</p>{items}'
                  f'<div class="result-line" style="margin-top:10px"><b>Признак готовности.</b> {esc(w.get("check", ""))}</div></div>')
    return f"""{head(data.get("title", "План") + " — Атлас", base)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), ("План", "")], base)}
<div class="layout" style="grid-template-columns:1fr"><main style="max-width:860px;margin:0 auto">
 <h1>{esc(data.get("title", ""))}</h1>
 <p class="lead">{esc(data.get("lead", ""))}</p>
 {weeks}
</main></div>
<script src="{base}assets/app.js?v={ASSET_V}" defer></script>
</body></html>"""




def units_page(base):
    data = load_json(os.path.join(DATA, "units.json"), None)
    if not data:
        return None
    blocks = ""
    for grp in data.get("groups", []):
        rows = "".join(
            f'<tr><td><b>{esc(r["q"])}</b></td><td class="mono">{esc(r.get("si", ""))}</td>'
            f'<td class="mono">{esc(r.get("mm", ""))}</td><td class="muted">{esc(r.get("note", ""))}</td></tr>'
            for r in grp.get("rows", [])
        )
        blocks += (f'<h2>{esc(grp["title"])}</h2><div class="table-wrap"><table style="min-width:680px">'
                   f'<thead><tr><th>Величина</th><th>СИ</th><th>Практическая</th><th>Где путаются</th></tr></thead>'
                   f'<tbody>{rows}</tbody></table></div>')
    return f"""{head("Единицы — Атлас", base)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), ("Единицы", "")], base)}
<div class="layout" style="grid-template-columns:1fr"><main style="max-width:960px;margin:0 auto">
 <h1>Единицы</h1>
 <p class="lead">СИ и практические системы, в которых реально считают: мм-Н-МПа для прочности, мм-мс-ГПа для удара, oz для меди.</p>
 {units_block()}
 {blocks}
</main></div>
<script src="{base}assets/app.js?v={ASSET_V}" defer></script>
</body></html>"""


def formulas_page(base):
    data = load_json(os.path.join(DATA, "formulas.json"), None)
    if not data:
        return None
    cards = "".join(
        f'<div class="card" style="margin-bottom:8px"><div class="card-title">{esc(it["t"])}</div>'
        f'<div class="formula">{esc(it["f"])}</div>'
        f'<div class="small muted">{esc(it.get("u", ""))}</div>'
        f'<div class="small" style="margin-top:6px">{esc(it.get("note", ""))}</div></div>'
        for it in data.get("items", [])
    )
    return f"""{head("Формулы — Атлас", base)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), ("Формулы", "")], base)}
<div class="layout" style="grid-template-columns:1fr"><main style="max-width:860px;margin:0 auto">
 <h1>Формулы</h1>
 <p class="lead">То, что стоит помнить до запуска расчёта: единицы, применимость, частая ошибка.</p>
 {cards}
 {calc_block()}
</main></div>
<script src="{base}assets/app.js?v={ASSET_V}" defer></script>
</body></html>"""


def diagrams_block(product, base):
    mapping = {"ansys": ["decision-static-dynamic", "mesh-convergence", "thermal-path"],
               "kicad": ["pcb-stackup"], "knime": ["knime-flow"]}
    names = mapping.get(product, [])
    figs = ""
    for i, n in enumerate(names):
        path = os.path.join(SITE, "assets", "diagrams", f"{n}.svg")
        if not os.path.exists(path):
            continue
        svg = open(path, encoding="utf-8").read()
        svg = svg.replace('<?xml version="1.0" encoding="UTF-8"?>', "")
        svg = svg.replace('id="ah"', f'id="ah{i}"').replace("url(#ah)", f"url(#ah{i})")
        # <title id="ttl"> повторяется на странице столько раз, сколько схем: id делаем уникальным
        svg = svg.replace('id="ttl"', f'id="ttl{i}"').replace('aria-labelledby="ttl"', f'aria-labelledby="ttl{i}"')
        svg = svg.replace("<svg ", '<svg class="diagram" style="width:100%;height:auto" ', 1)
        m = re.search(r"<title[^>]*>(.*?)</title>", svg, re.S)
        cap = (m.group(1).strip() if m else n).replace('"', "&quot;").replace("\n", " ").replace("  ", " ")
        figs += ('<figure class="diagram" data-kind="' + n + '" data-title="' + cap + '" '
                 'style="margin:0;background:var(--panel);border:1px solid var(--line);'
                 'border-radius:10px;padding:12px;cursor:zoom-in">' + svg +
                 '<figcaption class="small muted" style="margin-top:8px">' + cap +
                 ' · макет, не скриншот программы</figcaption></figure>')
    if not figs:
        return ""
    cols = "cols-2" if len(names) > 1 else ""
    return f'<h2>Схемы</h2><div class="grid {cols}">{figs}</div>'

def solvers_page(base):
    data = load_json(os.path.join(DATA, "solvers.json"), None)
    if not data:
        return None
    rows = "".join(
        f'<tr><td><b>{esc(x["name"])}</b></td><td>{esc(x.get("where", ""))}</td>'
        f'<td>{esc(x.get("when", ""))}</td><td class="muted">{esc(x.get("cost", ""))}</td>'
        f'<td class="muted">{esc(x.get("note", ""))}</td></tr>' for x in data.get("items", []))
    body = (f'<div class="table-wrap"><table style="min-width:820px"><thead><tr><th>Метод</th><th>Где</th>'
            f'<th>Когда</th><th>Чем платишь</th><th>Заметка</th></tr></thead><tbody>{rows}</tbody></table></div>')
    return ref_page("Решатели", "Какой метод считает, когда он уместен и чем расплачиваешься.", body, base, "Решатели")


def pcb_rules_page(base):
    data = load_json(os.path.join(DATA, "pcb-rules.json"), None)
    if not data:
        return None
    blocks = ""
    for g in data.get("groups", []):
        rows = "".join(
            f'<tr><td>{esc(r.get("a", ""))}</td><td class="mono">{esc(r.get("b", ""))}</td>'
            f'<td class="muted">{esc(r.get("c", ""))}</td></tr>' for r in g.get("rows", []))
        blocks += (f'<h2>{esc(g["title"])}</h2><div class="table-wrap"><table style="min-width:640px"><thead><tr>'
                   f'<th>Условие</th><th>Значение</th><th>Источник</th></tr></thead><tbody>{rows}</tbody></table></div>')
    return ref_page("Правила платы", "Ток, зазоры, отверстия, импеданс: значения, с которых начинают.", blocks, base, "Правила платы")


def heat_page(base):
    data = load_json(os.path.join(DATA, "heat.json"), None)
    if not data:
        return None
    rows = "".join(
        f'<tr><td><b>{esc(x["what"])}</b></td><td class="mono">{esc(x.get("h", ""))}</td>'
        f'<td>{esc(x.get("when", ""))}</td><td class="muted">{esc(x.get("note", ""))}</td></tr>'
        for x in data.get("items", []))
    body = (f'<div class="table-wrap"><table style="min-width:760px"><thead><tr><th>Что</th><th>Значение</th>'
            f'<th>Когда</th><th>Заметка</th></tr></thead><tbody>{rows}</tbody></table></div>')
    return ref_page("Тепло", "Коэффициенты теплоотдачи, излучение, теплопроводность: с чего начинать оценку.", body, base, "Тепло")


def changelog_page(base):
    data = load_json(os.path.join(DATA, "changelog.json"), None)
    if not data:
        return None
    blocks = ""
    for it in data.get("items", []):
        items = "".join(f"<li>{esc(x)}</li>" for x in it.get("what", []))
        blocks += (f'<div class="card" style="margin-bottom:8px"><div class="card-title">{esc(it.get("product", ""))} '
                   f'{esc(it.get("version", ""))}</div><ul class="clean">{items}</ul>'
                   f'<div class="small muted">{esc(it.get("note", ""))}</div></div>')
    return ref_page("Что меняется в версиях", "Что заявлено в новых версиях продуктов атласа.", blocks, base, "Версии")


def ref_page(title, lead, body, base, crumb="Справочник"):
    return f"""{head(title + " — Атлас", base)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), (crumb, "")], base)}
<div class="layout" style="grid-template-columns:1fr"><main style="max-width:960px;margin:0 auto">
 <h1>{esc(title)}</h1>
 <p class="lead">{esc(lead)}</p>
 {body}
</main></div>
<script src="{base}assets/app.js?v={ASSET_V}" defer></script>
</body></html>"""


def materials_page(base):
    data = load_json(os.path.join(DATA, "materials.json"), None)
    if not data:
        return None
    groups = {}
    for it in data.get("items", []):
        groups.setdefault(it.get("group", "прочее"), []).append(it)
    blocks = ""
    for g, items in groups.items():
        rows = "".join(
            f'<tr><td><b>{esc(x["name"])}</b></td><td class="mono">{esc(x.get("E", ""))}</td>'
            f'<td class="mono">{esc(x.get("nu", ""))}</td><td class="mono">{esc(x.get("rho", ""))}</td>'
            f'<td class="mono">{esc(x.get("yield", ""))}</td><td class="mono">{esc(x.get("ult", ""))}</td>'
            f'<td class="muted">{esc(x.get("note", ""))}</td></tr>' for x in items)
        blocks += (f'<h2>{esc(g)}</h2><div class="table-wrap"><table style="min-width:820px"><thead><tr>'
                   f'<th>Материал</th><th>E</th><th>ν</th><th>ρ</th><th>σт</th><th>σв</th><th>Оговорка</th>'
                   f'</tr></thead><tbody>{rows}</tbody></table></div>')
    return ref_page("Материалы", "Свойства, с которыми реально считают. Значения типичные; для ответственной детали брать сертификат партии.", blocks, base)


def mesh_page(base):
    data = load_json(os.path.join(DATA, "mesh.json"), None)
    if not data:
        return None
    types = "".join(
        f'<div class="card" style="margin-bottom:8px"><div class="card-title">{esc(t["name"])}</div>'
        f'<div class="small muted">{esc(t.get("use", ""))} · {esc(t.get("cost", ""))}</div>'
        f'<p class="small" style="margin:6px 0 0">{esc(t.get("note", ""))}</p></div>' for t in data.get("types", []))
    rules = "".join(f'<li><b>{esc(r["t"])}</b><br><span class="muted">{esc(r["d"])}</span></li>' for r in data.get("rules", []))
    quality = "".join(
        f'<div class="mk-kv"><span>{esc(q["m"])}</span><b>{esc(q.get("good", ""))}</b></div>'
        f'<p class="small muted" style="margin:0 0 8px">{esc(q.get("bad", ""))}</p>' for q in data.get("quality", []))
    body = (f'<h2>Типы элементов</h2>{types}<h2>Правила размеров</h2><ul class="clean">{rules}</ul>'
            f'<h2>Качество</h2><div class="panel">{quality}</div>')
    return ref_page("Сетки", "Тип элемента, размер и качество: три решения, от которых зависит ответ.", body, base)


def exercises_page(base):
    data = load_json(os.path.join(DATA, "exercises.json"), None)
    if not data:
        return None
    items = ""
    for i, it in enumerate(data.get("items", []), 1):
        items += (f'<details class="panel" style="margin-bottom:8px"><summary style="cursor:pointer">'
                  f'<b>{i}. {esc(it["t"])}</b></summary>'
                  f'<p style="margin:10px 0 6px">{esc(it["q"])}</p>'
                  f'<div class="result-line"><b>Решение.</b> {esc(it["a"])}</div></details>')
    return ref_page("Задачи для самопроверки", "Условие с числами, ответ с ходом. Открывайте решение только после своей попытки.", items, base, "Задачи")


def alternatives_page(base):
    data = load_json(os.path.join(DATA, "alternatives.json"), None)
    if not data:
        return None
    blocks = ""
    for g in data.get("groups", []):
        rows = "".join(
            f'<tr><td><b>{esc(r["task"])}</b></td><td>{esc(r.get("ours", ""))}</td>'
            f'<td class="muted">{esc(r.get("other", ""))}</td><td>{esc(r.get("when", ""))}</td>'
            f'<td class="muted">{esc(r.get("limit", ""))}</td></tr>' for r in g.get("rows", []))
        blocks += (f'<h2>{esc(g["title"])}</h2><div class="table-wrap"><table style="min-width:820px"><thead><tr>'
                   f'<th>Задача</th><th>В атласе</th><th>Альтернатива</th><th>Когда хватает</th><th>Где предел</th>'
                   f'</tr></thead><tbody>{rows}</tbody></table></div>')
    return ref_page("Когда хватает другого инструмента", "Сравнение с SolidWorks, FreeCAD, MATLAB, Excel: где встроенного модуля достаточно.", blocks, base, "Альтернативы")


def abbr_page(base):
    data = load_json(os.path.join(DATA, "abbr.json"), None)
    if not data:
        return None
    rows = "".join(
        f'<tr data-n="{esc((x["a"] + " " + x.get("en", "") + " " + x.get("ru", "")).lower())}">'
        f'<td class="mono"><b>{esc(x["a"])}</b></td><td>{esc(x.get("en", ""))}</td>'
        f'<td>{esc(x.get("ru", ""))}</td><td class="muted">{esc(x.get("note", ""))}</td></tr>'
        for x in data.get("items", []))
    body = ('<input id="abbr-search" placeholder="Фильтр: CFD, y+, DRC" style="width:100%;padding:10px 12px;'
            'border-radius:8px;border:1px solid var(--line);background:var(--panel);color:var(--text);font:inherit;margin:10px 0 4px">'
            '<div class="small muted" id="abbr-count"></div>'
            '<div class="table-wrap"><table style="min-width:720px"><thead><tr><th>Сокр.</th><th>Полное</th>'
            '<th>По-русски</th><th>Где</th></tr></thead><tbody>' + rows + '</tbody></table></div>'
            '<script>(function(){var b=document.getElementById("abbr-search");var rs=[].slice.call(document.querySelectorAll("tbody tr"));'
            'var c=document.getElementById("abbr-count");function u(){var q=b.value.toLowerCase().trim(),n=0;'
            'rs.forEach(function(r){var ok=!q||r.dataset.n.indexOf(q)>=0;r.style.display=ok?"":"none";if(ok)n++;});'
            'c.textContent="Показано "+n+" из "+rs.length;}b.addEventListener("input",u);u();})();</script>')
    return ref_page("Аббревиатуры", "Сокращения, которые встречаются в интерфейсе и документации.", body, base, "Аббревиатуры")


def mocks_missing(site):
    """Модули, у которых макет обязателен, но собранной страницы без макета нет."""
    must = ["ansys/workbench", "ansys/engineering-data", "ansys/spaceclaim",
            "ansys/designmodeler", "ansys/static-structural", "ansys/meshing",
            "ansys/optislang", "ansys/fluent", "kicad/eeschema", "kicad/pcbnew",
            "kicad/fpeditor", "kicad/symeditor", "knime/workbench"]
    missing = []
    for key in must:
        p = os.path.join(site, "modules", *key.split("/")) + ".html"
        if not os.path.exists(p):
            missing.append(key + " (нет страницы)")
            continue
        if "uw-win-" not in open(p, encoding="utf-8").read():
            missing.append(key)
    return missing


def main():
    global ASSET_V
    # Явная метка ревизии + хеш содержимого: у владельца не должно остаться
    # старого кэша ассетов от предыдущих сборок (v11 — пересборка крошек/звука).
    ASSET_V = "r11-" + asset_version()
    inventory, icons, groups = collect()
    os.makedirs(os.path.join(SITE, "products"), exist_ok=True)
    tasks = load_json(os.path.join(DATA, "tasks.json"), [])
    tasks += load_json(os.path.join(DATA, "tasks-extra.json"), [])
    tasks.sort(key=lambda t: t.get("title", ""))

    index_entries = []
    for p in PRODUCT_ORDER:
        for doc in groups[p]:
            for m in doc["modules"]:
                index_entries.append({
                    "y": "module",
                    "t": m["title"],
                    "g": f'{PRODUCT_NAMES[p]} · {doc["group_title"]}',
                    "p": PRODUCT_NAMES[p],
                    "d": m["id"],
                    "k": " ".join(m.get("tags", [])),
                    "s": m.get("subtitle", ""),
                    # Поиск должен находить по задаче, а не только по названию:
                    # в текст индекса идут «когда брать», входы/выходы и пример.
                    "x": " ".join([
                        m.get("purpose", ""),
                        " ".join(x for x in (m.get("use_when") or []) if isinstance(x, str)),
                        " ".join(x for x in (m.get("inputs") or []) if isinstance(x, str)),
                        " ".join(x for x in (m.get("outputs") or []) if isinstance(x, str)),
                        ((m.get("example") or {}).get("task") or ""),
                    ])[:900],
                    "i": f'assets/icons/{m["icon"]}',
                    "u": f'modules/{p}/{m["id"]}.html',
                })

    # Окно поиска ищет не только модули: пример практики, термин словаря, игру
    # и страницу программы. Поле «y» — тип результата, его окно и показывает.
    practice_doc = load_json(os.path.join(DATA, "practice", "cases.json"), {}) or {}
    for c in practice_doc.get("cases", []) or []:
        lvl = int(c.get("level", 1) or 1)
        prod = PRODUCT_NAMES.get(c.get("product", ""), "")
        nums = [f'{n.get("name", "")} {n.get("value", "")} {n.get("basis", "")}'
                for n in (c.get("numbers") or [])]
        index_entries.append({
            "y": "case",
            "t": c.get("title", ""),
            "g": f"Практика · уровень {lvl} · {prod}",
            "p": "Практика",
            "d": c.get("id", ""),
            "k": " ".join(c.get("modules", []) or []),
            "s": shorten(c.get("task", ""), 150),
            "x": " ".join([c.get("task", "")] + [str(s) for s in (c.get("steps") or [])]
                          + nums)[:900],
            "i": "",
            "u": f'practice.html#case-{c.get("id", "")}',
        })

    for i, grp, t in glossary_terms_with_ids():
        index_entries.append({
            "y": "term",
            "t": t.get("t", ""),
            "g": f"Словарь · {grp.get('title', '')}",
            "p": "Словарь",
            "d": f"term-{i}",
            "k": "",
            "s": shorten(t.get("d", ""), 150),
            "x": t.get("d", "")[:900],
            "i": "",
            "u": f"glossary.html#term-{i}",
        })

    # Игра — демонстрация поля потока на примере колец: в поиске она должна
    # находиться по слову «кольцо», которым игрок и описывает происходящее.
    play_entries = [
        ("ansys", "ANSYS Fluent · демо-пример: кольца и поток",
         "кольцо кольца аквариум игра поток демо fluent вода струя поле скорости",
         "Три кольца и струя: поток перестраивается, кольца садятся на стержни."),
        ("kicad", "KiCad · демо-пример: трассировщик платы",
         "игра змейка трассировка дорожка плата демо kicad зазор",
         "Ведите дорожку по плате, обходите чужие проводники и зазоры."),
        ("knime", "KNIME · демо-пример: 2048 узлов",
         "игра 2048 узлы плитки поток демо knime цепочка",
         "Сдвигайте плитки-узлы: отдельные узлы складываются в поток."),
    ]
    for prod, t, k, s in play_entries:
        index_entries.append({
            "y": "play", "t": t, "g": f"Игра · {PRODUCT_NAMES[prod]}",
            "p": "Игра", "d": prod, "k": k, "s": s, "x": s, "i": "",
            "u": f"play/{prod}.html",
        })

    for p in PRODUCT_ORDER:
        index_entries.append({
            "y": "product",
            "t": PRODUCT_TITLES[p],
            "g": f"Программа · {sum(len(d['modules']) for d in groups[p])} модулей",
            "p": PRODUCT_NAMES[p],
            "d": p,
            "k": "программа продукт обзор все модули",
            "s": shorten(PRODUCT_LEAD[p], 150),
            "x": PRODUCT_LEAD[p],
            "i": f"assets/logos/{p}.png",
            "u": f"products/{p}.html",
        })

    # Связки инструментов: перенос данных между программами (data/transfers.json).
    transfers_doc = load_json(os.path.join(DATA, "transfers.json"), {}) or {}
    for t in transfers_doc.get("transfers", []) or []:
        mod_ids = " ".join(x.get("id", "") for x in (t.get("modules") or []) if isinstance(x, dict))
        index_entries.append({
            "y": "tr",
            "t": t.get("title", ""),
            "g": f"Связка · {t.get('from', '')} → {t.get('to', '')}",
            "p": "Связка",
            "d": t.get("id", ""),
            "k": f"связка перенос экспорт импорт {t.get('format', '')} {mod_ids}",
            "s": shorten(t.get("task", ""), 150),
            "x": " ".join([t.get("task", "")] + [str(s) for s in (t.get("steps") or [])]
                          + [str(s) for s in (t.get("pitfalls") or [])])[:900],
            "i": "",
            "u": f"transfers.html#tr-{t.get('id', '')}",
        })

    full = {}
    for p in PRODUCT_ORDER:
        for doc in groups[p]:
            for m in doc["modules"]:
                full[m["id"]] = {
                    "t": m["title"], "p": PRODUCT_NAMES[p], "u": m.get("purpose", ""),
                    "w": [x for x in m.get("use_when", [])],
                    "n": [x["text"] for x in m.get("dont_use", [])],
                    "l": [x for x in m.get("limits", [])],
                    "e": m.get("example", {}).get("result", ""),
                    "i": f'assets/icons/{m["icon"]}',
                    "h": f'modules/{p}/{m["id"]}.html',
                    "c": [x["id"] for x in m.get("compare", [])],
                }
    with open(os.path.join(SITE, "assets", "modules-data.js"), "w", encoding="utf-8") as f:
        f.write("window.ATLAS_DATA = ")
        json.dump(full, f, ensure_ascii=False)
        f.write(";\n")

    with open(os.path.join(SITE, "assets", "search.js"), "w", encoding="utf-8") as f:
        f.write("window.ATLAS_INDEX = ")
        json.dump(index_entries, f, ensure_ascii=False, indent=0)
        f.write(";\n")
        try:
            with open(os.path.join(DATA, "search-synonyms.json"), encoding="utf-8") as sf:
                syn = json.load(sf)
        except (OSError, ValueError):
            syn = {}
        f.write("window.ATLAS_SYNONYMS = ")
        json.dump(syn, f, ensure_ascii=False)
        f.write(";\n")
        # Окно поиска (app.js) умеет только модули. Индекс теперь шире, поэтому
        # готовую разметку строк дорисовывает этот слой: тип результата, фрагмент
        # совпадения с <mark> и счётчик. app.js не правим — слушаем его вывод.
        f.write(SEARCH_ENHANCE)

    def icons_ok(ref):
        return os.path.exists(os.path.join(SITE, "assets", "icons", ref))

    with open(os.path.join(SITE, "index.html"), "w", encoding="utf-8") as f:
        f.write(finish(index_page(groups, icons, tasks)))

    os.makedirs(os.path.join(SITE, "icons"), exist_ok=True)
    os.makedirs(os.path.join(SITE, "start"), exist_ok=True)
    for p in PRODUCT_ORDER:
        with open(os.path.join(SITE, "start", f"{p}.html"), "w", encoding="utf-8") as f:
            f.write(finish(quickstart_page(p, "../")))
    with open(os.path.join(SITE, "glossary.html"), "w", encoding="utf-8") as f:
        f.write(finish(glossary_page("")))
    with open(os.path.join(SITE, "credits.html"), "w", encoding="utf-8") as f:
        f.write(finish(credits_page("")))
    tb = toolbox_page("", esc, icon_img, icons_ok, head, topbar, search_overlay, finish)
    if tb:
        with open(os.path.join(SITE, "toolbox.html"), "w", encoding="utf-8") as f:
            f.write(tb)
    pr = practice_page("", esc, head, topbar, search_overlay, finish)
    if pr:
        with open(os.path.join(SITE, "practice.html"), "w", encoding="utf-8") as f:
            f.write(pr)
    pt = protocols_page("", esc, head, topbar, search_overlay, finish)
    if pt:
        with open(os.path.join(SITE, "protocols.html"), "w", encoding="utf-8") as f:
            f.write(pt)
    with open(os.path.join(SITE, "compare.html"), "w", encoding="utf-8") as f:
        f.write(finish(compare_page("")))
    with open(os.path.join(SITE, "faq.html"), "w", encoding="utf-8") as f:
        f.write(finish(faq_page("")))
    for name, fn in (("units", units_page), ("formulas", formulas_page), ("materials", materials_page),
                     ("mesh", mesh_page), ("exercises", exercises_page), ("alternatives", alternatives_page),
                     ("abbr", abbr_page), ("solvers", solvers_page), ("pcb-rules", pcb_rules_page),
                     ("heat", heat_page), ("changelog", changelog_page)):
        html_text = fn("")
        if html_text:
            with open(os.path.join(SITE, f"{name}.html"), "w", encoding="utf-8") as f:
                f.write(finish(html_text))
    tb = transfers_body(esc)
    if tb:
        with open(os.path.join(SITE, "transfers.html"), "w", encoding="utf-8") as f:
            f.write(finish(ref_page(
                "Связки инструментов",
                "Как перенести данные между KiCad, ANSYS и KNIME: формат, порядок шагов и модули, "
                "через которые проходит перенос.",
                tb, "", crumb="Связки инструментов")))
    if conspect_page is not None:
        cp_html = conspect_page("", esc, head, topbar, search_overlay, finish)
        if cp_html:
            with open(os.path.join(SITE, "conspect.html"), "w", encoding="utf-8") as f:
                f.write(finish(cp_html))
    pp = path_page("")
    if pp:
        with open(os.path.join(SITE, "path.html"), "w", encoding="utf-8") as f:
            f.write(finish(pp))
    os.makedirs(os.path.join(SITE, "labels"), exist_ok=True)
    os.makedirs(os.path.join(SITE, "course"), exist_ok=True)
    for p in PRODUCT_ORDER:
        lp = labels_page(p, "../")
        if lp:
            with open(os.path.join(SITE, "labels", f"{p}.html"), "w", encoding="utf-8") as f:
                f.write(finish(lp))
        cp = course_page(p, "../")
        if cp:
            with open(os.path.join(SITE, "course", f"{p}.html"), "w", encoding="utf-8") as f:
                f.write(finish(cp))
    for path in sorted(glob.glob(os.path.join(DATA, "course-adv", "*.json"))):
        d = load_json(path, {})
        prod = d.get("product")
        if prod not in PRODUCT_ORDER:
            continue
        name = os.path.basename(path).replace(".json", "")
        html_text = course_page(prod, "../", data=d)
        if html_text:
            with open(os.path.join(SITE, "course", f"adv-{name}.html"), "w", encoding="utf-8") as f:
                f.write(finish(html_text))
    explain = load_explain()
    deep = (load_json(os.path.join(DATA, "explain-deep.json"), {}) or {}).get("blocks", {})
    meta = load_index_meta("../")
    cases = load_json(os.path.join(DATA, "use-cases.json"), {}).get("cases", [])
    os.makedirs(os.path.join(SITE, "cases"), exist_ok=True)
    for c in cases:
        with open(os.path.join(SITE, "cases", f'{c["id"]}.html'), "w", encoding="utf-8") as f:
            f.write(finish(case_page(c, "../", meta)))
    icon_counts = {}
    for p in PRODUCT_ORDER:
        files = icons_collect(p, os.path.join(SITE, "assets", "icons"))
        icon_counts[p] = len(files)
        labels_path = os.path.join(DATA, "icon-labels", f"{p}.json")
        labels = (load_json(labels_path, {}) or {}).get("labels", {})
        with open(os.path.join(SITE, "icons", f"{p}.html"), "w", encoding="utf-8") as f:
            f.write(finish(icons_page(p, PRODUCT_TITLES[p], files, "../", labels)))
        with open(os.path.join(SITE, "products", f"{p}.html"), "w", encoding="utf-8") as f:
            f.write(finish(product_page(p, groups, "../", icons_ok, icon_counts.get(p, 0))))
        flat = [m for d in groups[p] for m in d["modules"]]
        all_cases = load_json(os.path.join(DATA, "use-cases.json"), {}).get("cases", [])
        os.makedirs(os.path.join(SITE, "modules", p), exist_ok=True)
        for i, m in enumerate(flat):
            doc = next(d for d in groups[p] if m in d["modules"])
            page = module_page(p, doc, m, groups,
                               flat[i - 1] if i > 0 else None,
                               flat[i + 1] if i + 1 < len(flat) else None,
                               icons_ok,
                               [c for c in all_cases if any(x["id"] == m["id"] for x in c["steps"])],
                               explain, deep)
            with open(os.path.join(SITE, "modules", p, f'{m["id"]}.html'), "w", encoding="utf-8") as f:
                f.write(finish(page))

    play = play_pages(head, finish, SITE)
    if play:
        os.makedirs(os.path.join(SITE, "play"), exist_ok=True)
        for rel, body in play.items():
            with open(os.path.join(SITE, rel), "w", encoding="utf-8") as f:
                f.write(theme_prepaint(body))

    # Страница 404 и robots.txt: статический хостинг не умеет отдавать свою 404 без файла.
    p404 = head("Страница не найдена", "",
                desc="Запрошенной страницы нет в атласе. Ссылки на главную, три продукта и поиск "
                     "по 145 модулям.")
    body404 = (
        '<main class="wrap" style="max-width:760px;margin:120px auto;padding:0 20px">'
        '<h1>Страница не найдена</h1>'
        '<p class="lead">Адрес не совпал ни с одной из 194 страниц атласа. '
        'Проверьте ссылку или вернитесь к началу.</p>'
        '<p><a class="btn" href="index.html">На главную</a> '
        '<a class="btn" href="products/ansys.html">ANSYS</a> '
        '<a class="btn" href="products/kicad.html">KiCad</a> '
        '<a class="btn" href="products/knime.html">KNIME</a></p>'
        '<p class="muted">Поиск по атласу — <kbd>Ctrl</kbd>+<kbd>K</kbd> на любой странице.</p>'
        '</main>')
    with open(os.path.join(SITE, "404.html"), "w", encoding="utf-8") as f:
        f.write(finish(p404 + body404))
    with open(os.path.join(SITE, "robots.txt"), "w", encoding="utf-8") as f:
        f.write("User-agent: *\nAllow: /\n\n# Атлас инструментов: 194 страницы, "
                "145 модулей. Sitemap не публикуется: домен размещения не задан.\n")

    total = sum(len(v) for v in groups.values())
    # Смысловые якоря в разметке (span.fx.aw.grad-word) — после сборки всех страниц.
    try:
        import anchors_post
        anchors_post.main()
    except Exception as e:
        print("anchors_post:", e)

    # Макеты окон: если модуль, у которого макет обязателен, собрался без него —
    # это провал сборки, а не «нет данных». 10.12 сломанный синтаксис uimock.py
    # дал молчаливые страницы без макетов: ни одна проверка этого не заметила.
    missing = mocks_missing(SITE)
    if missing:
        print("СБОРКА: макетов нет на страницах:", ", ".join(missing))
        return 2

    print(json.dumps({"ok": True, "продуктов": len(PRODUCT_ORDER),
                      "групп": total,
                      "игр": len(play),
                      "страниц": sum(len(d["modules"]) for v in groups.values() for d in v)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
