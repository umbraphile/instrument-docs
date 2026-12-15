"""Серверная разметка смысловых якорей: span.fx.aw.grad-word вокруг терминов.

Зачем: разметка в разметке (а не только в JS) нужна для печати, поиска и
проверки без браузера. Список слов тот же, что в site/assets/app.js.
Запускается после build_site.py и идемпотентен: повторный прогон не плодит вложенные спаны.
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")

WORDS = [
    ("напряжени", "stress"), ("деформаци", "stress"), ("прочност", "stress"),
    ("усталост", "stress"), ("жёсткост", "stress"), ("перемещени", "stress"),
    ("трещин", "stress"), ("податливост", "stress"), ("концентрац", "stress"),
    ("температур", "temp"), ("нагрев", "temp"), ("теплот", "temp"),
    ("перегрев", "temp"), ("охлаждени", "temp"), ("теплопередач", "temp"),
    ("изотерм", "temp"), ("тепловыделен", "temp"),
    ("ток", "current"), ("напряжённост", "current"), ("индукци", "current"),
    ("импеданс", "current"), ("сопротивлени", "current"), ("ёмкост", "current"),
    ("проводимост", "current"),
    ("сетк", "mesh"), ("ячейк", "mesh"), ("элемент", "mesh"), ("узел", "mesh"),
    ("сгущени", "mesh"), ("адаптаци", "mesh"), ("топологи", "mesh"),
    ("расход", "flow"), ("скорост", "flow"), ("давлени", "flow"),
    ("турбулентн", "flow"), ("вязкост", "flow"), ("течени", "flow"),
    ("ламинарн", "flow"), ("гидродинамик", "flow"),
    ("данн", "data"), ("таблиц", "data"), ("модел", "data"), ("выборк", "data"),
    ("признак", "data"), ("кластеризаци", "data"), ("визуализаци", "data"),
    ("датасет", "data"),
    ("расчёт", "data"), ("решател", "data"), ("результат", "data"), ("параметр", "data"),
    ("свойств", "data"), ("материал", "data"), ("критери", "data"), ("ошибк", "data"),
    ("предел", "stress"), ("нагрузк", "stress"), ("опор", "stress"), ("креплени", "stress"),
    ("контакт", "stress"), ("шов", "stress"), ("лист", "stress"), ("толщин", "mesh"),
    ("шаг", "mesh"), ("геометри", "mesh"), ("сборк", "mesh"), ("детал", "mesh"),
    ("инструмент", "data"), ("модул", "data"), ("страниц", "data"),
]

# собираем регулярку: префикс + до 3 букв окончания
_alt = "|".join(f"{w}[а-яё]{{0,3}}" for w, _ in sorted(WORDS, key=lambda x: -len(x[0])))
RE_WORD = re.compile(rf"(?<![а-яёa-z0-9])({_alt})(?![а-яёa-z0-9])", re.I)
CAT = {w: c for w, c in WORDS}

# Подписи категорий — те же, что ANCHOR_LABELS в site/assets/app.js.
# Карта уже есть в JS; здесь она нужна, чтобы title/aria-label стояли в серверной разметке.
CAT_LABELS = {
    "stress": "напряжения и деформации",
    "temp": "температура",
    "current": "ток и поле",
    "mesh": "сетка",
    "flow": "поток",
    "data": "данные",
}

# текст размечаем только внутри этих тегов и только когда не внутри ссылки/кнопки
TEXT_HOSTS = {"p", "li", "td", "dd", "figcaption", "blockquote"}
HOST_CLASSES = ("card", "panel", "lead", "subtitle", "muted", "small", "case-",
                "hero", "chip", "badge", "step", "note", "answer", "why")
SKIP_TAGS = {"a", "button", "h1", "h2", "h3", "code", "pre", "summary",
             "script", "style", "svg", "title", "textarea", "span"}

TAG_RE = re.compile(r"<[^>]+>")
NAME_RE = re.compile(r"</?([a-zA-Z0-9]+)")


UNITS = [
    ("МПа", "stress"), ("ГПа", "stress"), ("кПа", "stress"), ("Па", "stress"),
    ("°C", "temp"), ("°С", "temp"), ("К", "temp"), ("Гц", "temp"), ("кГц", "temp"),
    ("А/м", "current"), ("Тл", "current"), ("Ом", "current"), ("мОм", "current"),
    ("мм", "mesh"), ("мкм", "mesh"),
    ("кг/с", "flow"), ("м/с", "flow"), ("м³/ч", "flow"), ("л/мин", "flow"),
    ("кВт", "data"), ("Вт", "data"), ("кН", "data"), ("Н·м", "data"),
]
_re_units = "|".join(re.escape(u) for u, _ in sorted(UNITS, key=lambda x: -len(x[0])))
RE_UNIT = re.compile(rf"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*({_re_units})(?![а-яёa-z])", re.I)
UNIT_CAT = dict(UNITS)


def category(word):
    low = word.lower()
    for prefix, cat in sorted(WORDS, key=lambda x: -len(x[0])):
        if low.startswith(prefix):
            return cat
    return None


def mark_text(text):
    """Размечает термины в одном текстовом узле."""
    def repl(m):
        w = m.group(1)
        cat = category(w)
        if not cat:
            return w
        label = CAT_LABELS.get(cat, "")
        return (f'<span class="fx aw grad-word fx-{cat}" data-fx="{cat}" '
                f'title="{label}" aria-label="{label}">{w}</span>')
    text = RE_WORD.sub(repl, text)

    def repl_unit(m):
        num, unit = m.group(1), m.group(2)
        cat = UNIT_CAT.get(unit)
        if not cat:
            return m.group(0)
        label = CAT_LABELS.get(cat, "")
        return (f'<span class="fx aw grad-word fx-{cat} fx-num" data-fx="{cat}" '
                f'title="{label}" aria-label="{label}">{num} {unit}</span>')
    return RE_UNIT.sub(repl_unit, text)


def process(html):
    """Разметка с учётом вложенности тегов: только в текстовых узлах p/li/td/dd."""
    out = []
    stack = []          # [(tag, is_host)]
    pos = 0
    added = 0
    for m in TAG_RE.finditer(html):
        chunk = html[pos:m.start()]
        # chunk — текстовый узел между тегами
        skip_inside = any((n in SKIP_TAGS and not host) for n, host in stack)
        is_host = bool(stack) and (stack[-1][1] or stack[-1][0] in TEXT_HOSTS)
        if chunk.strip() and is_host and not skip_inside:
            new = mark_text(chunk)
            added += new.count('class="fx aw')
            out.append(new)
        else:
            out.append(chunk)
        tag = m.group(0)
        out.append(tag)
        nm = NAME_RE.match(tag)
        if nm:
            name = nm.group(1).lower()
            if tag.startswith("</"):
                if any(s[0] == name for s in stack):
                    while stack and stack.pop()[0] != name:
                        pass
            elif not tag.endswith("/>"):
                cls = ""
                mc = re.search(r'class="([^"]*)"', tag)
                if mc:
                    cls = mc.group(1)
                is_host = any(k in cls for k in HOST_CLASSES)
                stack.append((name, is_host))
        pos = m.end()
    out.append(html[pos:])
    return "".join(out), added


SPAN_RE = re.compile(r'<span class="fx aw([^"]*)"([^>]*)>')


def ensure_titles(html):
    """Идемпотентно дописывает title/aria-label уже размеченным спанам без подсказки."""
    count = 0

    def repl(m):
        nonlocal count
        classes, attrs = m.group(1), m.group(2)
        if "title=" in attrs:
            return m.group(0)
        mc = re.search(r'data-fx="([^"]+)"', attrs)
        cat = mc.group(1) if mc else None
        if not cat:
            mc2 = re.search(r"fx-(stress|temp|current|mesh|flow|data)", classes)
            cat = mc2.group(1) if mc2 else None
        label = CAT_LABELS.get(cat or "", "")
        if not label:
            return m.group(0)
        count += 1
        return (f'<span class="fx aw{classes}"{attrs} '
                f'title="{label}" aria-label="{label}">')

    return SPAN_RE.sub(repl, html), count


def main():
    total_files = 0
    total_marks = 0
    total_retitled = 0
    per_file = {}
    for dirpath, _dirs, files in os.walk(SITE):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            path = os.path.join(dirpath, fn)
            with open(path, encoding="utf-8") as f:
                html = f.read()
            added = 0
            if 'class="fx aw' in html:
                new_html = html  # уже размечено, только доставляем подсказки
            else:
                new_html, added = process(html)
            new_html, retitled = ensure_titles(new_html)
            if new_html != html:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(new_html)
                total_files += 1
            total_marks += added
            total_retitled += retitled
            if added or retitled:
                per_file[os.path.relpath(path, SITE)] = added + retitled
    print({"файлов": total_files, "якорей": total_marks, "с_title": total_retitled,
           "минимум_на_страницу": min(per_file.values()) if per_file else 0,
           "максимум": max(per_file.values()) if per_file else 0})


if __name__ == "__main__":
    main()
