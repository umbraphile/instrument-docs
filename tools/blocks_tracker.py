"""Блоки трекера изучения и закладок (localStorage).

Три публичные функции, каждая возвращает готовый HTML со своим <style>,
без импорта build_site:

  tracker_bar(product, module_id, title) — панель на странице модуля:
    две кнопки с data-tk-done и data-tk-mark, атрибут data-tk-module,
    подпись о хранении отметок в браузере.
  tracker_progress(product=None, totals=None) — сводка для главной
    (все три продукта и итог) или для страницы продукта (одна строка),
    блок закладок data-tk-marks и управление данными data-tk-io.
  STYLE — общий <style> на токенах темы (--panel, --line, --accent и др.).

Разметку хранит localStorage под ключом "atlas-tracker-v1", её читает
site/assets/tracker.js. Логика состояния в этом модуле не дублируется.
"""
import html

TOTALS = {"ansys": 80, "kicad": 15, "knime": 50}
PRODUCT_ORDER = ("ansys", "kicad", "knime")
PRODUCT_LABELS = {"ansys": "ANSYS", "kicad": "KiCad", "knime": "KNIME", "all": "Всего"}
EMPTY_MARKS = "Пока пусто: отметьте модуль кнопкой на его странице"

STYLE = """<style>
.tk-bar{margin:14px 0 6px;padding:12px 14px;border:1px solid var(--line);
border-radius:var(--radius,10px);background:var(--panel,#161c24);
display:flex;flex-wrap:wrap;gap:10px 14px;align-items:center}
.tk-actions{display:flex;gap:8px;flex-wrap:wrap}
.tk-btn{font:inherit;font-size:13px;line-height:1.2;padding:7px 12px;
border:1px solid var(--line);border-radius:8px;background:var(--panel-2,#1b222c);
color:var(--text);cursor:pointer}
.tk-btn:hover{border-color:var(--accent)}
.tk-btn:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.tk-btn[aria-pressed="true"]{border-color:var(--accent);
background:var(--accent-soft,rgba(255,165,61,.13));color:var(--text);font-weight:600}
.tk-hint{margin:0;font-size:12px;color:var(--muted)}
.tk-panel{margin:18px 0 4px;padding:16px 18px 14px;border:1px solid var(--line);
border-left:3px solid var(--accent);border-radius:var(--radius,10px);
background:var(--panel,#161c24)}
.tk-h{margin:0 0 10px;font-size:15px;font-weight:600;color:var(--text)}
.tk-h-gap{margin-top:16px}
.tk-prog{margin:0 0 10px}
.tk-prog-head{display:flex;justify-content:space-between;gap:12px;font-size:13px;
color:var(--text);margin-bottom:5px}
.tk-prog-name{color:var(--muted)}
.tk-count{font-variant-numeric:tabular-nums}
.tk-bar-track{height:7px;border-radius:999px;background:var(--panel-2,#1b222c);overflow:hidden}
.tk-fill{display:block;height:100%;width:0;background:var(--accent);transition:width .2s ease}
.tk-marks{font-size:14px;line-height:1.5;color:var(--text)}
.tk-marks ul{margin:0;padding-left:18px}
.tk-marks li{margin:3px 0}
.tk-marks a{color:var(--accent)}
.tk-io{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:12px}
.tk-msg{margin:8px 0 0;font-size:13px;color:var(--muted);min-height:1.2em}
.tk-link{color:var(--accent);font-size:13px;text-decoration:none}
.tk-link:hover{text-decoration:underline}
@media (max-width:560px){.tk-bar{padding:10px 12px}.tk-panel{padding:14px 12px 12px}}
</style>"""


def _esc(value):
    return html.escape("" if value is None else str(value), quote=True)


def _norm_totals(totals):
    """Словарь итогов: только известные продукты и положительные целые."""
    if not isinstance(totals, dict):
        return dict(TOTALS)
    out = {}
    for product in PRODUCT_ORDER:
        raw = totals.get(product, TOTALS[product])
        try:
            value = int(raw)
        except (TypeError, ValueError):
            value = TOTALS[product]
        out[product] = value if value > 0 else TOTALS[product]
    return out


def tracker_bar(product, module_id, title, base=""):
    """Панель «Изучено» и «В закладки» для страницы модуля."""
    key = "%s/%s" % (_esc(product), _esc(module_id))
    return (
        '<section class="tk-bar" data-tk-module="{key}" data-tk-title="{title}">'.format(
            key=key, title=_esc(title))
        + STYLE
        + '<div class="tk-actions">'
        + '<button type="button" class="tk-btn" data-tk-done aria-pressed="false">Изучено</button>'
        + '<button type="button" class="tk-btn" data-tk-mark aria-pressed="false">В закладки</button>'
        + '</div>'
        + '<p class="tk-hint">Отметка живёт в этом браузере</p>'
        + '<a class="tk-link" data-tk-conspect href="{base}conspect.html">Конспект по закладкам</a>'.format(base=_esc(base))
        + '</section>'
    )


def _prog_row(scope, total):
    label = PRODUCT_LABELS.get(scope, scope)
    return (
        '<div class="tk-prog" data-tk-progress="{scope}" data-tk-total="{total}">'.format(
            scope=_esc(scope), total=int(total))
        + '<div class="tk-prog-head">'
        + '<span class="tk-prog-name">{label}</span>'.format(label=_esc(label))
        + '<span class="tk-count" data-tk-count>Изучено 0 из {total}</span>'.format(total=int(total))
        + '</div>'
        + '<div class="tk-bar-track" role="progressbar" aria-valuemin="0" aria-valuemax="{total}" aria-valuenow="0" aria-label="Прогресс изучения: {label}"><span class="tk-fill"></span></div>'.format(
            total=int(total), label=_esc(label))
        + '</div>'
    )


def tracker_progress(product=None, totals=None, base=""):
    """Сводка прогресса, закладки и управление данными.

    product=None — главная: строки трёх продуктов и общий итог 145.
    product='ansys' и т.п. — одна строка прогресса этого продукта.
    base — префикс пути к корню сайта ('' на главной, '../' на продуктах).
    """
    tmap = _norm_totals(totals)
    total_all = sum(tmap[p] for p in PRODUCT_ORDER)

    rows = []
    if product is None:
        for name in PRODUCT_ORDER:
            rows.append(_prog_row(name, tmap[name]))
        rows.append(_prog_row("all", total_all))
        title = "Прогресс изучения"
    else:
        rows.append(_prog_row(product, tmap.get(product, 0)))
        title = "Прогресс изучения: %s" % PRODUCT_LABELS.get(product, product)

    return (
        '<section class="tk-panel" id="tracker">'
        + STYLE
        + '<h2 class="tk-h">{title}</h2>'.format(title=_esc(title))
        + "".join(rows)
        + '<h2 class="tk-h tk-h-gap">Мои закладки</h2>'
        + '<div class="tk-marks" data-tk-marks>{empty}</div>'.format(empty=_esc(EMPTY_MARKS))
        + '<div class="tk-io" data-tk-io>'
        + '<a class="tk-link" data-tk-conspect href="{base}conspect.html">Конспект по закладкам</a>'.format(base=_esc(base))
        + '<button type="button" class="tk-btn" data-tk-export>Экспорт прогресса</button>'
        + '<button type="button" class="tk-btn" data-tk-import>Импорт</button>'
        + '<input type="file" class="tk-file" accept=".json" data-tk-file hidden>'
        + '<button type="button" class="tk-btn" data-tk-reset>Сбросить</button>'
        + '<p class="tk-msg" data-tk-msg aria-live="polite"></p>'
        + '</div>'
        + '</section>'
    )


if __name__ == "__main__":
    print(tracker_bar("ansys", "static-structural", "Static Structural"))
    print(tracker_progress())
    print(tracker_progress("ansys"))
