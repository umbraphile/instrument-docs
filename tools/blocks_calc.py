"""Блок «Калькуляторы» для страницы formulas.html (волна C1).

Данные: data/calc.json, схема {"items": [...]}. Каждая запись:
  id, title, formula, result, unit, decimals,
  inputs [{k, label, unit, def, min}], expr, note, error,
  tests [{in: {k: число}, expect: число}].
expr: арифметика (+ - * /), Math.pow, Math.sqrt, Math.PI и имена из inputs[].k.

Публичная функция calc_block(data_dir=None) -> str: секция <section id="calc"> со стилями,
заголовком, вводным абзацем, JSON для браузера (без тестовых полей) и 12 карточками.
Путь к данным считается от ROOT (родитель tools/); data_dir по умолчанию data.
Пересчёт в браузере делает site/assets/calc.js. Стили на токенах темы: --text, --muted,
--panel, --line, --accent, --ok, --bad, --warn, --radius.
"""
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
TEST_KEYS = ("tests",)

STYLE = """<style>
#calc{margin:26px 0 8px}
#calc h2{margin:0 0 6px;font-size:20px;font-weight:600;color:var(--text)}
.calc-lead{margin:0 0 14px;color:var(--muted);font-size:14px;line-height:1.55;max-width:760px}
.calc-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:12px}
.calc-card{display:flex;flex-direction:column;gap:8px;margin:0;padding:14px 16px;
 border:1px solid var(--line);border-radius:var(--radius,10px);background:var(--panel,#161c24);color:var(--text)}
.calc-title{margin:0;font-size:15px;font-weight:600;color:var(--text)}
.calc-formula{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:14px;color:var(--accent)}
.calc-field{display:grid;grid-template-columns:1fr 112px auto;gap:8px;align-items:center}
.calc-field label{font-size:13px;line-height:1.35;color:var(--text)}
.calc-field input{width:100%;box-sizing:border-box;padding:6px 8px;font:inherit;font-size:13px;
 color:var(--text);background:var(--panel-2,#1b222c);border:1px solid var(--line);border-radius:6px}
.calc-field input:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.calc-unit{font-size:12px;color:var(--muted);white-space:nowrap}
.calc-actions{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:2px}
.calc-actions button{padding:6px 12px;font:inherit;font-size:13px;color:var(--text);
 background:var(--panel-2,#1b222c);border:1px solid var(--line);border-radius:6px;cursor:pointer}
.calc-actions button[type="submit"]{border-color:var(--accent);color:var(--accent)}
.calc-actions button:hover{border-color:var(--accent)}
.calc-actions button:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.calc-out{display:block;min-height:1.4em;font-size:14px;font-weight:600;color:var(--ok);
 font-variant-numeric:tabular-nums;white-space:pre-wrap}
.calc-out[data-state="err"]{color:var(--bad);font-weight:500}
.calc-note,.calc-error{margin:0;font-size:12.5px;line-height:1.5}
.calc-note{color:var(--muted)}
.calc-error{color:var(--warn)}
.calc-note b,.calc-error b{font-weight:600;color:var(--text)}
@media (max-width:560px){.calc-grid{grid-template-columns:1fr}
 .calc-field{grid-template-columns:1fr 92px auto}}
</style>"""

LEAD = ("Введите свои числа по формуле: результат пересчитывается сразу при вводе и по кнопке "
        "«Посчитать». Под каждой карточкой указано, когда формула применима и какая ошибка встречается чаще всего.")


def load(data_dir=None):
    """Читает data/calc.json; на сбое возвращает []."""
    path = os.path.join(data_dir or DATA, "calc.json")
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        return []
    if not isinstance(doc, dict) or not isinstance(doc.get("items"), list):
        return []
    out = []
    for it in doc["items"]:
        if not isinstance(it, dict) or not it.get("id"):
            continue
        if not isinstance(it.get("inputs"), list) or not it["inputs"]:
            continue
        out.append(it)
    return out


def _num(value):
    """Число для атрибута value/min: без лишних нулей, корректная запись для input[type=number]."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "0"
    return json.dumps(value)


def _field(cid, inp):
    k = str(inp.get("k", ""))
    fid = "calc-%s-%s" % (cid, k)
    return (
        '<div class="calc-field">'
        '<label for="{fid}">{label}</label>'
        '<input type="number" step="any" inputmode="decimal" data-k="{k}" id="{fid}" '
        'value="{val}" min="{minv}">'
        '<span class="calc-unit">{unit}</span>'
        '</div>'
    ).format(
        fid=html.escape(fid, quote=True),
        label=html.escape(str(inp.get("label", ""))),
        k=html.escape(k, quote=True),
        val=html.escape(_num(inp.get("def")), quote=True),
        minv=html.escape(_num(inp.get("min", 0)), quote=True),
        unit=html.escape(str(inp.get("unit", ""))),
    )


def _card(it):
    cid = str(it["id"])
    fields = "".join(_field(cid, inp) for inp in it["inputs"])
    note = str(it.get("note", "")).strip()
    error = str(it.get("error", "")).strip()
    return (
        '<form class="calc-card" data-calc="{cid}">'
        '<h3 class="calc-title">{title}</h3>'
        '<div class="calc-formula">{formula}</div>'
        '{fields}'
        '<div class="calc-actions">'
        '<button type="submit">Посчитать</button>'
        '<button type="button" data-reset>Сбросить</button>'
        '</div>'
        '<output class="calc-out" data-out aria-live="polite"></output>'
        '<p class="calc-note"><b>Применимость.</b> {note}</p>'
        '<p class="calc-error"><b>Частая ошибка.</b> {error}</p>'
        '</form>'
    ).format(
        cid=html.escape(cid, quote=True),
        title=html.escape(str(it.get("title", ""))),
        formula=html.escape(str(it.get("formula", ""))),
        fields=fields,
        note=html.escape(note),
        error=html.escape(error),
    )


def payload(items):
    """JSON для <script id="calc-data">: тестовые поля не отдаются в браузер."""
    clean = [{k: v for k, v in it.items() if k not in TEST_KEYS} for it in items]
    text = json.dumps({"items": clean}, ensure_ascii=False, separators=(",", ":"))
    return text.replace("</", "<\\/")


def calc_block(data_dir=None) -> str:
    """Секция <section id="calc"> для formulas_page; при отсутствии данных пустая строка."""
    items = load(data_dir)
    if not items:
        return ""
    return (
        '<section id="calc">'
        + STYLE
        + '<h2>Калькуляторы</h2>'
        + '<p class="calc-lead">' + html.escape(LEAD) + '</p>'
        + '<script type="application/json" id="calc-data">' + payload(items) + '</script>'
        + '<div class="calc-grid">' + "".join(_card(it) for it in items) + '</div>'
        + '</section>'
    )


if __name__ == "__main__":
    import sys

    block = calc_block()
    print(json.dumps({"карточек": block.count('class="calc-card"'), "знаков": len(block)},
                     ensure_ascii=False))
    sys.exit(0 if block else 1)
