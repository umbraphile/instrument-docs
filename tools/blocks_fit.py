"""Блок «Подходит ли мне» вверху страницы модуля.

Данные — data/fit/<product>/<id>.json:
  {"lines": [{"text": "нагрузка постоянна или квазистатична", "verdict": "fit"},
             {"text": "нужны инерционные эффекты и динамический отклик", "verdict": "no"},
             {"text": "большие деформации, контакт или пластичность", "verdict": "check"}],
   "note": "..."}

verdict: fit (подходит) | no (не подходит) | check (проверить).
Утверждения — сжатые цитаты из data/<product>/<id>.json (purpose, use_when,
dont_use, limits) и data/explain/*.json, без выдуманных фактов.

Публичная функция — fit_block(product, module_id) -> HTML <section class="fit">.
Нет файла, битый JSON или нет валидных строк — возвращается "" (страница
рендерится как раньше, без пустой рамки).

Стили встроены в блок один раз, чтобы не трогать assets/app.css. Цвета — на
существующих токенах темы: --ok (подходит), --bad (не подходит), --warn
(проверить); токена --fx-good в app.css нет.
"""
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "fit")

# verdict -> (класс строки, класс маркера, значок, подпись)
VERDICTS = {
    "fit": ("fit-fit", "fit-ico-fit",
            '<svg width="13" height="13" viewBox="0 0 24 24" aria-hidden="true">'
            '<path d="M4 12l5 5L20 6" fill="none" stroke="currentColor" stroke-width="3" '
            'stroke-linecap="round" stroke-linejoin="round"/></svg>', "подходит"),
    "no": ("fit-no", "fit-ico-no", "✗", "не подходит"),
    "check": ("fit-check", "fit-ico-check", "?", "проверить"),
}

STYLE = """<style>
.fit{margin:18px 0 4px;padding:16px 18px 14px;border:1px solid var(--line);
border-left:3px solid var(--accent);border-radius:var(--radius,10px);
background:var(--panel,#161c24)}
.fit-title{margin:0 0 10px;font-size:15px;font-weight:600;color:var(--text)}
.fit-list{margin:0;padding:0;list-style:none;display:grid;gap:7px}
.fit-line{display:flex;gap:9px;align-items:flex-start;font-size:14px;line-height:1.5;
color:var(--text)}
.fit-ico{flex:0 0 18px;width:18px;height:18px;margin-top:2px;border-radius:5px;
display:inline-flex;align-items:center;justify-content:center;font-size:11px;
font-weight:700;line-height:1;border:1px solid currentColor}
.fit-fit{color:var(--text)}
.fit-fit .fit-ico{color:var(--ok,#3fb950);background:color-mix(in srgb,var(--ok,#3fb950) 14%,transparent)}
.fit-no{color:var(--text)}
.fit-no .fit-ico{color:var(--bad,#f85149);background:color-mix(in srgb,var(--bad,#f85149) 14%,transparent)}
.fit-check{color:var(--text)}
.fit-check .fit-ico{color:var(--warn,#d29922);background:color-mix(in srgb,var(--warn,#d29922) 14%,transparent)}
.fit-body{display:grid;grid-template-columns:104px 1fr;gap:8px;align-items:baseline}
.fit-word{font-weight:600;white-space:nowrap}
.fit-text{min-width:0}
.fit-fit .fit-word{color:var(--ok,#3fb950)}
.fit-no .fit-word{color:var(--bad,#f85149)}
.fit-check .fit-word{color:var(--warn,#d29922)}
.fit-note{margin:11px 0 0;font-size:13px;line-height:1.5;color:var(--muted)}
@media (max-width:560px){.fit-line{font-size:13.5px}.fit-word{white-space:normal}.fit-body{grid-template-columns:1fr;gap:1px}}
</style>"""


def load(product, module_id, data_dir=None):
    """Читает data/fit/<product>/<id>.json; на любом сбое возвращает None."""
    if not product or not module_id:
        return None
    # id приходит из data/*.json, но имя файла собираем только из безопасных символов
    for part in (product, module_id):
        if not isinstance(part, str) or not part or "/" in part or "\\" in part or ".." in part:
            return None
    base = data_dir or DATA
    path = os.path.join(base, product, module_id + ".json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(doc, dict) or not isinstance(doc.get("lines"), list):
        return None
    return doc


def lines(product, module_id, data_dir=None):
    """Валидные строки [(verdict, text)]: только известные verdict и непустой текст."""
    doc = load(product, module_id, data_dir)
    if not doc:
        return []
    out = []
    for row in doc["lines"]:
        if not isinstance(row, dict):
            continue
        verdict = row.get("verdict")
        text = (row.get("text") or "").strip()
        if verdict in VERDICTS and text:
            out.append((verdict, text))
    return out


def fit_block(product, module_id, data_dir=None):
    """HTML секции «Подходит ли мне» или "" если данных нет.

    На экран выводятся все осмысленные строки файла, но не больше двух на вердикт:
    две «подходит», две «не подходит», две «проверить». Раньше показывалась одна
    строка «не подходит» и одна «проверить», и половина переписанных текстов
    не доходила до страницы (нашла волна F5, проверено 12.12).
    """
    rows = lines(product, module_id, data_dir)
    if not rows:
        return ""
    limit = {"fit": 2, "no": 2, "check": 2}
    kept, seen = [], {"fit": 0, "no": 0, "check": 0}
    for verdict, text in rows:
        if seen.get(verdict, 0) < limit.get(verdict, 1):
            kept.append((verdict, text))
            seen[verdict] = seen.get(verdict, 0) + 1
    rows = kept
    doc = load(product, module_id, data_dir) or {}
    note = (doc.get("note") or "").strip()

    items = []
    for verdict, text in rows:
        cls, icls, mark, word = VERDICTS[verdict]
        items.append(
            '<li class="fit-line {cls}"><span class="fit-ico {icls}" aria-hidden="true">{mark}</span>'
            '<span class="fit-body"><span class="fit-word">{word}</span>'
            '<span class="fit-text">{text}</span></span></li>'.format(
                cls=cls, icls=icls, mark=mark, word=word, text=html.escape(text)
            )
        )
    note_html = '<p class="fit-note">{}</p>'.format(html.escape(note)) if note else ""

    return (
        '<section class="fit" id="fit">'
        + STYLE
        + '<h2 class="fit-title">Подходит ли мне</h2>'
        + '<ul class="fit-list">' + "".join(items) + "</ul>"
        + note_html
        + "</section>"
    )


def audit(products=("ansys", "kicad", "knime")):
    """Счётчики по всем собранным файлам: страницы, строки, раскладка по verdict."""
    counts = {"fit": 0, "no": 0, "check": 0}
    pages = rows_total = 0
    for product in products:
        d = os.path.join(DATA, product)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            if not name.endswith(".json"):
                continue
            got = lines(product, name[:-5])
            if got:
                pages += 1
                rows_total += len(got)
                for verdict, _ in got:
                    counts[verdict] += 1
    return {"pages": pages, "rows": rows_total, **counts}


if __name__ == "__main__":
    import sys

    print(json.dumps(audit(), ensure_ascii=False))
    if len(sys.argv) > 2:
        print(len(fit_block(sys.argv[1], sys.argv[2])))
