"""Блок «Конвертер единиц» на странице units.html.

Данные — data/units-conv.json: величины, базовые единицы и переводы.
Поведение пересчёта — site/assets/units.js.
Публичная функция units_block(data_dir=None) -> str; без файла данных возвращает "".
"""
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

STYLE = """<style>
#conv{margin:22px 0 8px;padding:16px 18px 14px;border:1px solid var(--line);
border-radius:var(--radius,10px);background:var(--panel,#161c24)}
#conv h2{margin:0 0 8px;font-size:20px;font-weight:600;color:var(--text)}
#conv .conv-lead{margin:0 0 12px;font-size:14px;line-height:1.5;color:var(--muted)}
#conv .conv-row{display:flex;flex-wrap:wrap;gap:10px;align-items:end;margin:0 0 12px}
#conv .conv-field{display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--muted)}
#conv select,#conv input{font:inherit;font-size:14px;color:var(--text);
background:var(--panel-2,#1b222c);border:1px solid var(--line);border-radius:8px;padding:7px 10px;min-height:36px}
#conv input{width:150px}
#conv select:focus,#conv input:focus{outline:var(--focus-w,2px) solid var(--accent);outline-offset:1px}
#conv table{width:100%;border-collapse:collapse;font-size:14px}
#conv th,#conv td{padding:7px 8px;border-bottom:1px solid var(--line-soft,#1e2630);text-align:left}
#conv th{color:var(--muted);font-weight:600;font-size:12px}
#conv td.conv-val{font-family:var(--mono,monospace);color:var(--text)}
#conv td.conv-sym{font-family:var(--mono,monospace);color:var(--muted)}
#conv .conv-note{margin:10px 0 0;font-size:13px;line-height:1.5;color:var(--muted)}
@media (max-width:560px){#conv input{width:110px}#conv select{max-width:100%}}
</style>"""


def _load(data_dir=None):
    path = os.path.join(data_dir or DATA, "units-conv.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        return None
    quantities = doc.get("quantities") if isinstance(doc, dict) else None
    if not isinstance(quantities, list) or not quantities:
        return None
    return doc


def _initial_value(qty, unit):
    """Значение 1 в первой единице, переведённое в каждую единицу (для серверного рендера)."""
    first = qty["units"][0]
    try:
        if qty.get("kind") == "temp":
            x = 1.0
            base = eval(first["to_base"], {"__builtins__": {}}, {"x": x})
            return eval(unit["from_base"], {"__builtins__": {}}, {"x": base})
        factor = first["factor"]
        base = 1.0 * factor
        return base / unit["factor"]
    except Exception:
        return None


def _fmt(v):
    if v is None:
        return "—"
    if v == 0:
        return "0"
    a = abs(v)
    if 1e-4 <= a < 1e6:
        return ("%.6g" % v)
    return ("%.2e" % v)


def units_block(data_dir=None) -> str:
    doc = _load(data_dir)
    if not doc:
        return ""
    quantities = doc["quantities"]
    first = quantities[0]

    qty_opts = "".join(
        '<option value="{id}">{title}</option>'.format(
            id=html.escape(q["id"]), title=html.escape(q.get("title", q["id"])))
        for q in quantities
    )
    unit_opts = "".join(
        '<option value="{id}">{sym} — {name}</option>'.format(
            id=html.escape(u["id"]), sym=html.escape(u.get("sym", u["id"])),
            name=html.escape(u.get("name", "")))
        for u in first["units"]
    )
    rows = []
    for u in first["units"]:
        val = _fmt(_initial_value(first, u))
        rows.append(
            '<tr data-conv-row="{id}"><td>{name}</td><td class="conv-val">{val}</td>'
            '<td class="conv-sym">{sym}</td></tr>'.format(
                id=html.escape(u["id"]), name=html.escape(u.get("name", u["id"])),
                val=html.escape(val), sym=html.escape(u.get("sym", "")))
        )

    payload = json.dumps(doc, ensure_ascii=False).replace("</", "<\\/")

    return (
        '<section id="conv">'
        + STYLE
        + '<h2>Конвертер единиц</h2>'
        + '<p class="conv-lead">Введите значение, выберите единицу — покажем то же в остальных</p>'
        + '<script type="application/json" id="units-conv-data">' + payload + '</script>'
        + '<div class="conv-row">'
        + '<label class="conv-field">Величина<select data-conv-qty>' + qty_opts + '</select></label>'
        + '<label class="conv-field">Значение<input type="number" step="any" data-conv-val value="1"></label>'
        + '<label class="conv-field">Единица<select data-conv-unit>' + unit_opts + '</select></label>'
        + '</div>'
        + '<table><thead><tr><th>Единица</th><th>Значение</th><th>Обозначение</th></tr></thead>'
        + '<tbody data-conv-out aria-live="polite">' + "".join(rows) + '</tbody></table>'
        + '<p class="conv-note" data-conv-note>' + html.escape(first.get("note", "")) + '</p>'
        + '</section>'
    )
