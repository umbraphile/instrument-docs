"""Схема к модулю: одна иллюстрация, объясняющая суть.

Данные — data/diagrams.json: {"<product>/<module-id>": {"svg": "файл.svg",
"caption": "что показано", "kind": "field|flow|thermal|circuit|stackup|..."}}.
SVG лежат в site/assets/diagrams/. Клик открывает модальное окно.

Под схемой — аккордеон «Что на схеме» (все подписи <text> из этого же SVG,
как есть, в порядке появления) и «Как читать» (caption схемы + первые
предложения purpose модуля). Аккордеон стоит ВНЕ figure.diagram, поэтому
клик по нему не открывает модалку.
"""
import html as html_mod
import json
import glob
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.environ.get("ATLAS_SITE") or os.path.join(ROOT, "site")
DATA = os.path.join(ROOT, "data")

_CACHE = None
_MODS = None

_TEXT_RE = re.compile(r"<text\b[^>]*>(.*?)</text>", re.S | re.I)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def _map():
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    merged = {}
    single = os.path.join(DATA, "diagrams.json")
    folder = os.path.join(DATA, "diagrams")
    # Порядок важен: ручные схемы (diagrams.json, hand.json) перекрывают
    # сгенерированные (generated.json), иначе генератор подменяет ручную графику.
    sources = []
    if os.path.exists(single):
        sources.append(single)
    hand = os.path.join(folder, "hand.json")
    if os.path.exists(hand):
        sources.append(hand)
    if os.path.isdir(folder):
        sources += [p for p in sorted(glob.glob(os.path.join(folder, "*.json")))
                    if os.path.abspath(p) != os.path.abspath(hand)]
    for path in sources:
        try:
            with open(path, encoding="utf-8") as f:
                doc = json.load(f)
        except (OSError, ValueError):
            continue
        for k, v in (doc.get("diagrams") or {}).items():
            merged.setdefault(k, v)
    _CACHE = {"diagrams": merged}
    return _CACHE


def _modules():
    """Индекс модулей: (product, id) -> словарь модуля. Только чтение данных."""
    global _MODS
    if _MODS is not None:
        return _MODS
    idx = {}
    for path in sorted(glob.glob(os.path.join(DATA, "*", "*.json"))):
        try:
            with open(path, encoding="utf-8") as f:
                doc = json.load(f)
        except (OSError, ValueError):
            continue
        if not isinstance(doc, dict):
            continue
        product = doc.get("product") or os.path.basename(os.path.dirname(path))
        for m in doc.get("modules") or []:
            if isinstance(m, dict) and m.get("id"):
                idx.setdefault((product, m["id"]), m)
    _MODS = idx
    return idx


def _inline(svg_path):
    """Возвращает SVG без служебного заголовка XML и без внешних ссылок."""
    try:
        with open(svg_path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return ""
    text = re.sub(r"<\?xml[^>]*\?>", "", text)
    text = re.sub(r"<!DOCTYPE[^>]*>", "", text)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return text.strip()


def labels(svg):
    """Все текстовые подписи <text> в порядке появления, как есть."""
    out = []
    for m in _TEXT_RE.finditer(svg):
        raw = _TAG_RE.sub(" ", m.group(1))
        txt = _WS_RE.sub(" ", html_mod.unescape(raw)).strip()
        if txt:
            out.append(txt)
    return out


def _sentences(text, n=2):
    text = _WS_RE.sub(" ", text or "").strip()
    if not text:
        return ""
    parts = re.split(r"(?<=[.!?])\s+(?=[А-ЯЁA-Z0-9«(])", text)
    return " ".join(parts[:n]).strip()


def _ru_plural(n, forms):
    if n % 10 == 1 and n % 100 != 11:
        return forms[0]
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return forms[1]
    return forms[2]


def _item(uid, title, note, body_html, esc):
    """Один элемент аккордеона: кнопка + анимируемая панель."""
    note_html = f'<span class="dg-n">{esc(note)}</span>' if note else ""
    return (
        f'<div class="dg-item">'
        f'<button type="button" class="dg-head" id="dg-b-{uid}" aria-expanded="false"'
        f' aria-controls="dg-a-{uid}">'
        f'<span class="dg-chev" aria-hidden="true"></span>'
        f'<span class="dg-ht">{esc(title)}</span>'
        f'{note_html}'
        f'</button>'
        f'<div class="dg-panel" id="dg-a-{uid}" role="region" aria-labelledby="dg-b-{uid}">'
        f'<div class="dg-body">{body_html}</div>'
        f'</div></div>'
    )


def accordion_block(product, module_id, caption, label_list, esc):
    if not label_list and not caption:
        return ""
    uid = re.sub(r"[^a-zA-Z0-9_-]+", "-", f"{product}-{module_id}").strip("-") or "x"
    items = []

    if label_list:
        n = len(label_list)
        note = f'{n} {_ru_plural(n, ("подпись", "подписи", "подписей"))}'
        lis = "".join(f"<li>{esc(x)}</li>" for x in label_list)
        items.append(_item(uid, "Что на схеме", note,
                           f'<ol class="dg-list">{lis}</ol>', esc))

    if caption:
        mod = _modules().get((product, module_id)) or {}
        text = _sentences(mod.get("purpose") or mod.get("subtitle") or "", 2)
        body = f'<p class="dg-cap">{esc(caption)}</p>'
        if text:
            body += f'<p class="dg-note">{esc(text)}</p>'
        items.append(_item(uid + "-read", "Как читать", "", body, esc))

    if not items:
        return ""
    return ('<section class="dg-acc" aria-label="Пояснения к схеме">'
            + "".join(items) + "</section>")


def diagram_block(product, module_id, esc):
    entry = (_map().get("diagrams") or {}).get(f"{product}/{module_id}")
    if not entry:
        return ""
    svg_file = (entry.get("svg") or "").replace("\\", "/")
    if svg_file.endswith(".svg"):
        rel = svg_file
        if rel.startswith("assets/diagrams/"):
            rel = rel[len("assets/diagrams/"):]
        parts = [p for p in rel.split("/") if p not in ("", ".", "..")]
        svg = _inline(os.path.join(SITE, "assets", "diagrams", *parts))
    else:
        svg = ""
    if not svg:
        return ""
    caption = entry.get("caption", "")
    kind = entry.get("kind", "")
    acc = accordion_block(product, module_id, caption, labels(svg), esc)
    return (f'<figure class="diagram" data-kind="{esc(kind)}" data-title="{esc(caption)}">'
            f'<div class="diagram-box">{svg}</div>'
            f'<figcaption>{esc(caption)}</figcaption>'
            f'<div class="diagram-hint">Нажмите, чтобы открыть схему целиком</div></figure>'
            f'{acc}')
