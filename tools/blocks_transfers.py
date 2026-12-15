"""Блок «Связки инструментов» на странице transfers.html.

Данные — data/transfers.json:
  {"transfers": [{"id", "title", "from", "to", "task", "steps": [...],
                  "modules": [{"id", "product", "why"}], "pitfalls": [...], "format"}],
   "note": "..."}

Публичная функция transfers_body(esc=None, data_dir=None) -> str возвращает HTML
тела страницы без head и topbar: вводный абзац, по секции на цепочку и общий note.
Нет файла, битый JSON или нет списка transfers — возвращается "".

Поведение: стили встроены в блок один раз, цвета только на токенах темы
(--text, --muted, --panel, --line, --accent, --radius).
Ссылки на модули строятся от корня сайта: modules/<product>/<id>.html.
"""
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

PRODUCT_LABELS = {"kicad": "KiCad", "ansys": "ANSYS", "knime": "KNIME"}

STYLE = """<style>
.tr-intro{margin:0 0 18px;font-size:15px;line-height:1.55;color:var(--muted)}
.tr-chain{margin:0 0 22px;padding:16px 18px 14px;border:1px solid var(--line);
border-radius:var(--radius);background:var(--panel)}
.tr-chain h2{margin:0 0 8px;font-size:20px;font-weight:600;line-height:1.3;color:var(--text)}
.tr-chain h3{margin:14px 0 6px;font-size:14px;font-weight:600;color:var(--text)}
.tr-task{margin:0 0 10px;font-size:14px;line-height:1.55;color:var(--text)}
.tr-steps{margin:0 0 12px;padding-left:22px;font-size:14px;line-height:1.55;color:var(--text)}
.tr-steps li{margin:0 0 4px}
.tr-mods{display:flex;flex-wrap:wrap;gap:10px}
.tr-mod{flex:1 1 240px;min-width:0;display:flex;flex-direction:column;gap:4px;
padding:10px 12px;border:1px solid var(--line);border-radius:var(--radius);
background:var(--panel);color:var(--text);text-decoration:none}
.tr-mod:hover,.tr-mod:focus{border-color:var(--accent);outline:none}
.tr-mod-prod{font-size:11px;letter-spacing:.04em;text-transform:uppercase;color:var(--accent)}
.tr-mod-name{font-size:14px;font-weight:600;color:var(--text)}
.tr-mod-why{font-size:13px;line-height:1.5;color:var(--muted)}
.tr-pitfalls{margin:0;padding-left:22px;font-size:14px;line-height:1.55;color:var(--text)}
.tr-pitfalls li{margin:0 0 4px}
.tr-format{margin:10px 0 0;font-size:12px;letter-spacing:.02em;text-transform:uppercase;
color:var(--muted)}
.tr-note{margin:18px 0 0;font-size:13px;line-height:1.55;color:var(--muted)}
@media (max-width:600px){.tr-chain{padding:12px 12px 10px}
.tr-chain h2{font-size:18px}.tr-mod{flex:1 1 100%}}
</style>"""

INTRO = ("Цепочки переноса данных между KiCad, ANSYS и KNIME: что передают, "
         "через какие модули и где обычно ломается.")

_TITLE_CACHE = {}


def _load(data_dir=None):
    path = os.path.join(data_dir or DATA, "transfers.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(doc, dict):
        return None
    transfers = doc.get("transfers")
    if not isinstance(transfers, list) or not transfers:
        return None
    return doc


def _as_text(value) -> str:
    if value is None:
        return ""
    return value if isinstance(value, str) else str(value)


def _titles(base=None):
    """product/id -> title из data/<product>/*.json; отсутствие файлов не ошибка."""
    base = base or DATA
    if base in _TITLE_CACHE:
        return _TITLE_CACHE[base]
    found = {}
    for product in ("kicad", "ansys", "knime"):
        folder = os.path.join(base, product)
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            if not name.endswith(".json"):
                continue
            try:
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    doc = json.load(f)
            except (OSError, ValueError):
                continue
            if not isinstance(doc, dict):
                continue
            items = doc.get("modules")
            if not isinstance(items, list):
                items = doc.get("systems")
            if not isinstance(items, list):
                continue
            prod_keys = {product}
            declared = _as_text(doc.get("product")).strip().lower()
            if declared:
                prod_keys.add(declared)
            for item in items:
                if not isinstance(item, dict):
                    continue
                mid = _as_text(item.get("id") or item.get("module")).strip()
                title = _as_text(item.get("title")).strip()
                if not mid or not title:
                    continue
                for key in prod_keys:
                    found.setdefault((key, mid), title)
    _TITLE_CACHE[base] = found
    return found


def transfers_body(esc=None, data_dir=None) -> str:
    doc = _load(data_dir)
    if not doc:
        return ""
    e = esc or html.escape

    def x(value):
        return e(_as_text(value))

    titles = _titles(DATA)
    if data_dir:
        extra = _titles(data_dir)
        for key, val in extra.items():
            titles.setdefault(key, val)

    parts = [STYLE, '<p class="tr-intro">' + html.escape(INTRO) + "</p>"]
    chain_count = 0

    for chain in doc["transfers"]:
        if not isinstance(chain, dict):
            continue
        chain_count += 1
        cid = _as_text(chain.get("id")).strip() or ("chain-%d" % chain_count)
        src = _as_text(chain.get("from")).strip()
        dst = _as_text(chain.get("to")).strip()
        title = _as_text(chain.get("title")).strip()

        head = x(src) + " \u2192 " + x(dst)
        if title:
            head += ": " + x(title)

        buf = ['<section class="tr-chain" id="tr-' + x(cid) + '">',
               "<h2>" + head + "</h2>"]

        task = _as_text(chain.get("task")).strip()
        if task:
            buf.append('<p class="tr-task">' + x(task) + "</p>")

        steps = [s for s in (chain.get("steps") or []) if _as_text(s).strip()]
        if steps:
            buf.append('<ol class="tr-steps">'
                       + "".join("<li>" + x(s) + "</li>" for s in steps)
                       + "</ol>")

        cards = []
        for mod in (chain.get("modules") or []):
            if not isinstance(mod, dict):
                continue
            product = _as_text(mod.get("product")).strip()
            mid = _as_text(mod.get("id")).strip()
            if not product or not mid:
                continue
            why = _as_text(mod.get("why")).strip()
            label = PRODUCT_LABELS.get(product.lower(), product)
            name = titles.get((product.lower(), mid)) or mid
            cards.append(
                '<a class="tr-mod" href="modules/' + x(product) + "/" + x(mid) + '.html"'
                ' data-product="' + x(product) + '" data-module="' + x(mid) + '">'
                '<span class="tr-mod-prod">' + x(label) + "</span>"
                '<span class="tr-mod-name">' + x(name) + "</span>"
                + ('<span class="tr-mod-why">' + x(why) + "</span>" if why else "")
                + "</a>"
            )
        if cards:
            buf.append('<div class="tr-mods">' + "".join(cards) + "</div>")

        pitfalls = [p for p in (chain.get("pitfalls") or []) if _as_text(p).strip()]
        if pitfalls:
            buf.append("<h3>Где обычно ломается</h3>"
                       '<ul class="tr-pitfalls">'
                       + "".join("<li>" + x(p) + "</li>" for p in pitfalls)
                       + "</ul>")

        fmt = _as_text(chain.get("format")).strip()
        if fmt:
            buf.append('<p class="tr-format">Формат: ' + x(fmt) + "</p>")

        buf.append("</section>")
        parts.append("".join(buf))

    note = _as_text(doc.get("note")).strip()
    if note:
        parts.append('<p class="tr-note">' + x(note) + "</p>")

    return "".join(parts)
