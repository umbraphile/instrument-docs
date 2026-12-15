# -*- coding: utf-8 -*-
"""Раздел «Практика: от простого к сложному».

Данные: data/practice/cases.json (24 производственных примера, уровни 1–5).
practice_page(...) собирает отдельную страницу, practice_block(case, base) —
блок одного примера для страницы модуля, practice_for_module(id, base) — подборка
примеров, где этот модуль участвует.

Все числа в cases.json получены формулами и проверены отдельным скриптом;
здесь ничего не пересчитывается, только рендер.
"""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
CASES = os.path.join(DATA, "practice", "cases.json")

PRODUCT_TITLES = {"ansys": "Ansys", "kicad": "KiCad", "knime": "KNIME"}
PRODUCT_COLORS = {"ansys": "#ffb300", "kicad": "#0f9d58", "knime": "#f5c400"}
LEVEL_NAMES = {
    1: "одна операция",
    2: "две операции",
    3: "три операции",
    4: "четыре операции",
    5: "пять операций",
}

_MODULES = None


def load_cases():
    if not os.path.exists(CASES):
        return []
    try:
        with open(CASES, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        return []
    return doc.get("cases", []) or []


def module_index():
    """id модуля -> (продукт, заголовок). Собирается по data/<product>/*.json."""
    global _MODULES
    if _MODULES is not None:
        return _MODULES
    _MODULES = {}
    for path in glob.glob(os.path.join(DATA, "*", "*.json")):
        product = os.path.basename(os.path.dirname(path))
        if product not in PRODUCT_TITLES or os.path.basename(path) == "systems.json":
            continue
        try:
            with open(path, encoding="utf-8") as f:
                doc = json.load(f)
        except (OSError, ValueError):
            continue
        for m in doc.get("modules") or []:
            mid = m.get("id")
            if mid and mid not in _MODULES:
                _MODULES[mid] = (product, m.get("title", mid))
    return _MODULES


def _plural(n, one, few, many):
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def _ops(n):
    return f"{n} {_plural(n, 'операция', 'операции', 'операций')}"


def _nums(n):
    return f"{n} {_plural(n, 'число', 'числа', 'чисел')}"


def _dots(level, esc):
    level = max(1, min(5, int(level or 1)))
    out = []
    for i in range(1, 6):
        on = i <= level
        out.append(
            f'<span style="display:inline-block;width:9px;height:9px;border-radius:50%;'
            f'margin-right:3px;background:{"var(--accent)" if on else "transparent"};'
            f'border:1px solid {"var(--accent)" if on else "var(--dim)"}"></span>'
        )
    return (f'<span class="lvl" title="уровень {level} из 5 — {esc(LEVEL_NAMES[level])}" '
            f'style="display:inline-flex;align-items:center;vertical-align:middle">'
            f'{"".join(out)}</span>')


def _badge(product, esc):
    color = PRODUCT_COLORS.get(product, "var(--dim)")
    return (f'<span class="badge" style="border-color:{color};color:{color};'
            f'font-size:11px">{esc(PRODUCT_TITLES.get(product, product))}</span>')


# --- самопроверка ---------------------------------------------------------
# Для этих примеров одно число в таблице «Числа» прячется за «?», и его
# предлагается восстановить. Ключ — id примера, значение — имя числа.
# Число со значением вида «40 / 120» (несколько чисел) не выбирается.
CHECK_TARGETS = {
    "bend-bracket-08kp": "Длина дуги гиба BA",
    "fit-bearing-hub": "Натяг",
    "cyl-16mpa-plunger": "Усилие",
    "board-thermal-path": "Полное тепловое сопротивление",
    "bolt-m10-preload-fatigue": "Преднатяг из момента",
    "pcb-thermal-shock-sac305": "Перепад температуры ΔT",
}
CHECK_TOL = 0.02  # допуск 2 %

_NUM_ONLY = re.compile(r"^[+-]?\d+(?:[.,]\d+)?$")


def _num_value(raw):
    """'3,19' -> 3.19. '40 / 120', '12·10⁻⁶', '' -> None: такое число не спрашиваем."""
    if raw is None:
        return None
    s = str(raw)
    for ch in ("\u00a0", "\u202f", "\u2009", " "):
        s = s.replace(ch, "")
    s = s.replace("\u2212", "-").strip()
    if not s or "/" in s or not _NUM_ONLY.match(s):
        return None
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


def check_target(case):
    """(имя, строка значения, единица, basis, float) для самопроверки или None."""
    name = CHECK_TARGETS.get(case.get("id", ""))
    if not name:
        return None
    for n in case.get("numbers") or []:
        if n.get("name") != name:
            continue
        v = _num_value(n.get("value"))
        if v is None:
            return None
        return (name, str(n.get("value", "")).strip(), n.get("unit", "") or "",
                n.get("basis", "") or "", v)
    return None


def _module_chips(case, base, esc):
    """Ссылки на страницы модулей: класс chip-link, не пилюля фильтра."""
    idx = module_index()
    chips = []
    for mid in case.get("modules", []):
        product, title = idx.get(mid, (case.get("product", ""), mid))
        chips.append(
            f'<a class="chip-link" href="{base}modules/{esc(product)}/{esc(mid)}.html" '
            f'title="открыть страницу модуля">{esc(title)}'
            f'<span class="chip-link-ar" aria-hidden="true">→</span></a>'
        )
    if not chips:
        return ""
    return '<div class="p-chips">' + "".join(chips) + "</div>"


def _numbers(case, esc):
    """Таблица чисел. Число самопроверки идёт как «?» и раскрывается после проверки."""
    target = check_target(case)
    hide = target[0] if target else None
    rows = []
    for n in case.get("numbers", []):
        unit = n.get("unit", "")
        name = n.get("name", "")
        unit_html = ("" if unit in ("", "—") else
                     f' <span class="small muted">{esc(unit)}</span>')
        if hide and name == hide:
            val_html = (f'<b class="mono p-num-hidden" data-num-hidden="{esc(case.get("id", ""))}" '
                        f'data-hidden-value="{esc(n.get("value", ""))}" '
                        f'aria-label="{esc(name)}">?</b>')
        else:
            val_html = f'<b class="mono">{esc(n.get("value", ""))}</b>'
        rows.append(
            f'<tr><td>{esc(name)}</td>'
            f'<td style="white-space:nowrap">{val_html}{unit_html}</td>'
            f'<td class="small muted">{esc(n.get("basis", ""))}</td></tr>'
        )
    if not rows:
        return ""
    return ('<h3 style="margin:22px 0 6px">Числа</h3>'
            '<div class="table-wrap"><table><thead><tr><th>Параметр</th>'
            '<th>Значение</th><th>Откуда</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table></div>")


def _self_check(case, esc):
    """Блок «Проверь себя»: одно число примера, ответ сверяется с допуском 2 %."""
    t = check_target(case)
    if not t:
        return ""
    name, disp, unit, basis, val = t
    cid = case.get("id", "")
    unit_txt = "" if unit in ("", "—") else f", {esc(unit)}"
    return (
        f'<div class="p-check" data-case="{esc(cid)}" data-answer="{val:g}" '
        f'data-disp="{esc(disp)}" data-unit="{esc(unit)}" '
        f'data-tol="{CHECK_TOL * 100:g}">'
        f'<div class="p-check-q"><b>Проверь себя.</b> Чему равно: '
        f'{esc(name)}{unit_txt}?</div>'
        f'<div class="p-check-basis small muted">Подсказка: {esc(basis)}. '
        f'Ответ можно писать с запятой или точкой, допуск {CHECK_TOL * 100:g} %.</div>'
        '<div class="p-check-row">'
        f'<label class="small muted" for="check-{esc(cid)}">Ответ</label>'
        f'<input class="check-input" id="check-{esc(cid)}" type="text" '
        f'inputmode="decimal" autocomplete="off" spellcheck="false" '
        f'data-check="{esc(cid)}" aria-label="Ответ: {esc(name)}">'
        f'<button type="button" class="p-check-btn" data-check="{esc(cid)}">Проверить</button>'
        f'<span class="p-check-res" id="check-res-{esc(cid)}" role="status" '
        'aria-live="polite"></span>'
        '</div></div>'
    )


def _steps(case, esc):
    steps = case.get("steps", [])
    if not steps:
        return ""
    items = []
    for i, s in enumerate(steps, 1):
        items.append(
            f'<div style="display:flex;gap:12px;margin:12px 0">'
            f'<div class="num-circle">{i}</div>'
            f'<div style="flex:1">{esc(s)}</div></div>'
        )
    return ('<h3 style="margin:22px 0 6px">Операции</h3>' + "".join(items))


def _inputs(case, esc):
    items = case.get("inputs", [])
    if not items:
        return ""
    lis = "".join(f'<li class="mono small">{esc(x)}</li>' for x in items)
    return (f'<details style="margin:8px 0 2px"><summary class="small muted" '
            f'style="cursor:pointer">Исходные данные ({len(items)})</summary>'
            f'<ul class="clean small" style="margin:8px 0 0">{lis}</ul></details>')


def _optimize(case, esc):
    o = case.get("optimize") or {}
    if not o:
        return ""
    cell = ('<div class="card pad-sm" style="border-color:var(--line-soft)">'
            '<div class="small muted" style="margin-bottom:4px">{label}</div>'
            '<div>{text}</div></div>')
    cells = "".join([
        cell.format(label="Было", text=esc(o.get("baseline", ""))),
        cell.format(label="Стало", text=esc(o.get("result", ""))),
        cell.format(label="Выигрыш", text=f'<b>{esc(o.get("gain", ""))}</b>'),
    ])
    method = (f'<p class="small muted" style="margin:10px 0 0">Как: {esc(o.get("method", ""))}</p>'
              if o.get("method") else "")
    return (f'<div class="panel" style="margin:18px 0 0">'
            f'<h3 style="margin:0 0 4px">Оптимизация: {esc(o.get("what", ""))}</h3>'
            f'<div class="grid cols-3" style="margin-top:10px">{cells}</div>'
            f'{method}</div>')


def _checks(case, esc):
    items = case.get("checks", [])
    if not items:
        return ""
    lis = "".join(f"<li>{esc(x)}</li>" for x in items)
    return ('<h3 style="margin:22px 0 6px">Что проверяют</h3>'
            f'<ul class="clean small">{lis}</ul>')


def _pitfall(case, esc):
    p = case.get("pitfall")
    if not p:
        return ""
    return (f'<div class="panel bad" style="margin:16px 0 0">'
            f'<b>Типичная ошибка.</b> {esc(p)}</div>')


def params_payload(case):
    """Рецепт кейса для буфера обмена.

    Только поля, которые уже есть в cases.json: id -> case, title, inputs,
    numbers (как есть), modules -> tools (это и есть инструменты цепочки).
    Ничего не досочиняется: отсутствующих полей просто не будет.
    """
    payload = {
        "case": case.get("id", ""),
        "title": case.get("title", ""),
        "inputs": list(case.get("inputs") or []),
        "numbers": [dict(n) for n in (case.get("numbers") or [])],
        "tools": list(case.get("modules") or []),
    }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def _copy_params(case, esc):
    """Кнопка «Копировать параметры» + живой регион для сообщения.

    Стили (.copy-params) ставит отдельный слой; здесь только разметка.
    """
    cid = case.get("id", "")
    data = esc(params_payload(case))
    return (f'<div class="copy-params-bar">'
            f'<button type="button" class="copy-params" data-case="{esc(cid)}" '
            f'data-payload="{data}">Копировать параметры</button>'
            f'<span class="copy-params-live" role="status" aria-live="polite"></span>'
            f'</div>')


def _sources(case, esc):
    src = case.get("sources", [])
    if not src:
        return ""
    links = " · ".join(
        f'<a href="{esc(u)}" rel="noopener" target="_blank">{esc(u.split("//")[-1].rstrip("/"))}</a>'
        for u in src
    )
    return f'<p class="small muted" style="margin:12px 0 0">Источники: {links}</p>'


def practice_block(case, base, esc=None, compact=False, extra_attrs="", with_id=True):
    """HTML одного примера. esc можно передать из build_site, иначе html.escape."""
    if esc is None:
        import html
        esc = lambda s: html.escape(str(s), quote=True)
    cid = case.get("id", "")
    level = int(case.get("level", 1))
    head_row = (
        f'<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:6px">'
        f'{_dots(level, esc)}'
        f'<span class="small muted">уровень {level} из 5 · {esc(LEVEL_NAMES.get(level, ""))}</span>'
        f'{_badge(case.get("product", ""), esc)}</div>'
    )
    title = (f'<h2 id="case-{esc(cid)}" style="margin:0 0 6px;scroll-margin-top:70px">'
             f'{esc(case.get("title", cid))}</h2>')
    task = f'<p class="lead" style="margin:6px 0 8px">{esc(case.get("task", ""))}</p>'
    body = "".join([
        head_row, title, _copy_params(case, esc), task,
        _module_chips(case, base, esc),
        _inputs(case, esc),
        _steps(case, esc),
        _numbers(case, esc),
        _self_check(case, esc),
        _optimize(case, esc),
        _pitfall(case, esc),
        _checks(case, esc),
        _sources(case, esc),
    ])
    if compact:
        return body
    attrs = f' {extra_attrs}' if extra_attrs else ""
    id_attr = f' id="case-{esc(cid)}-wrap"' if with_id else ""
    return (f'<article class="card p-case"{id_attr}{attrs} '
            f'style="margin:22px 0;scroll-margin-top:70px">{body}</article>')


def practice_for_module(module_id, base, esc=None):
    """Блок для страницы модуля: примеры, в которых модуль участвует."""
    if esc is None:
        import html
        esc = lambda s: html.escape(str(s), quote=True)
    hits = [c for c in load_cases() if module_id in (c.get("modules") or [])]
    if not hits:
        return ""
    rows = []
    for c in hits:
        level = int(c.get("level", 1))
        rows.append(
            f'<li style="margin:8px 0">{_dots(level, esc)} '
            f'<a href="{base}practice.html#case-{esc(c.get("id", ""))}">'
            f'<b>{esc(c.get("title", ""))}</b></a>'
            f'<div class="small muted">{esc(c.get("task", ""))}</div>'
            f'{_copy_params(c, esc)}</li>'
        )
    return ('<h2 id="practice">Практика</h2>'
            '<p class="small muted">Производственные примеры, где участвует этот модуль; '
            'числа и порядок операций — на странице практики.</p>'
            f'<ul class="clean" style="list-style:none;padding:0">{"".join(rows)}</ul>'
            + _COPY_JS)


_COPY_JS = """<script>
(function () {
  if (window.__copyParamsReady) return;
  window.__copyParamsReady = true;
  var RESET_MS = 1500;

  /* Скрытая textarea: и как буфер для execCommand на file://, и как место,
     куда можно перевести пользователя, если браузер не дал скопировать. */
  function buffer() {
    var ta = document.getElementById('copy-params-buffer');
    if (!ta) {
      ta = document.createElement('textarea');
      ta.id = 'copy-params-buffer';
      ta.className = 'copy-params-buffer';
      ta.setAttribute('aria-hidden', 'true');
      ta.setAttribute('tabindex', '-1');
      ta.setAttribute('readonly', 'readonly');
      ta.style.position = 'fixed';
      ta.style.left = '-9999px';
      ta.style.top = '0';
      ta.style.width = '1px';
      ta.style.height = '1px';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
    }
    return ta;
  }

  function hideBuffer(ta) {
    ta.style.position = 'fixed';
    ta.style.left = '-9999px';
    ta.style.bottom = 'auto';
    ta.style.top = '0';
    ta.style.width = '1px';
    ta.style.height = '1px';
    ta.style.opacity = '0';
    ta.style.zIndex = '';
    ta.style.background = '';
    ta.style.border = '0';
    ta.style.padding = '0';
    ta.style.font = '';
  }

  function showManual(ta) {
    ta.style.left = '12px';
    ta.style.bottom = '12px';
    ta.style.top = 'auto';
    ta.style.width = 'min(560px, 90vw)';
    ta.style.height = '96px';
    ta.style.opacity = '1';
    ta.style.zIndex = '9999';
    ta.style.background = 'var(--panel, #111)';
    ta.style.color = 'inherit';
    ta.style.border = '1px solid var(--line, #555)';
    ta.style.borderRadius = '8px';
    ta.style.padding = '8px';
    ta.style.font = '12px monospace';
  }

  /* file:// и старые браузеры: navigator.clipboard недоступен или отклоняет
     запись — копируем через выделение textarea и execCommand('copy'). */
  function legacyCopy(text) {
    var ta = buffer();
    hideBuffer(ta);
    ta.value = text;
    ta.removeAttribute('readonly');
    var ok = false;
    try {
      ta.focus();
      ta.select();
      ta.setSelectionRange(0, text.length);
      ok = document.execCommand('copy');
    } catch (e) {
      ok = false;
    }
    ta.setAttribute('readonly', 'readonly');
    if (ok) {
      ta.blur();
      hideBuffer(ta);
    } else {
      showManual(ta);
    }
    return ok;
  }

  function say(btn, msg) {
    var bar = btn.parentNode;
    var live = bar ? bar.querySelector('.copy-params-live') : null;
    if (live) live.textContent = msg;
  }

  function flash(btn) {
    if (btn.__copyTimer) clearTimeout(btn.__copyTimer);
    if (!btn.__copyLabel) btn.__copyLabel = btn.textContent;
    btn.textContent = 'Скопировано';
    btn.setAttribute('data-copied', 'true');
    btn.__copyTimer = setTimeout(function () {
      btn.textContent = btn.__copyLabel;
      btn.removeAttribute('data-copied');
      btn.__copyTimer = null;
    }, RESET_MS);
  }

  function done(btn, ok) {
    if (ok) {
      flash(btn);
      say(btn, 'Параметры кейса скопированы в буфер обмена');
    } else {
      say(btn, 'Скопировать не удалось — текст выделен ниже, нажмите Ctrl+C');
    }
  }

  document.addEventListener('click', function (e) {
    var t = e.target;
    var btn = (t && t.closest) ? t.closest('.copy-params') : null;
    if (!btn) return;
    e.preventDefault();
    var raw = btn.getAttribute('data-payload') || '';
    var text = raw;
    try { text = JSON.stringify(JSON.parse(raw)); } catch (err) { text = raw; }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        done(btn, true);
      }, function () {
        done(btn, legacyCopy(text));
      });
    } else {
      done(btn, legacyCopy(text));
    }
  });
})();
</script>"""


_PAGE_CSS = """<style>
.pf { border: 1px solid var(--line); border-radius: 12px; background: var(--panel);
      padding: 12px 14px; margin: 18px 0; display: flex; flex-direction: column; gap: 8px; }
.pf-row { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.pf-lbl { font-size: 12px; color: var(--muted); min-width: 62px; }
.pf-count { margin-left: auto; font-size: 13px; color: var(--muted); }
.pf .chip { font: inherit; font-size: 12px; }
.pf .chip .n { color: var(--dim); margin-left: 6px; }
.pf .chip .sw { display: inline-block; width: 7px; height: 7px; border-radius: 2px;
              margin-right: 5px; vertical-align: middle; }
#pf-empty { margin: 12px 0; color: var(--muted); font-size: 14px; }
#pf-empty[hidden] { display: none; }
.p-card[hidden], .p-case[hidden], .p-case-wrap[hidden], .p-row[hidden] { display: none !important; }
.psum-wrap table { width: 100%; }
.psum-wrap th, .psum-wrap td { padding: 6px 8px; vertical-align: middle; }
.psum-wrap th { white-space: nowrap; }
.psum-wrap td:nth-child(1), .psum-wrap td:nth-child(2) { white-space: nowrap; }
.psum-wrap tbody tr:hover { background: var(--panel-2); }
.psum-sort { background: none; border: 0; color: inherit; font: inherit; font-weight: 600;
             cursor: pointer; padding: 0; white-space: nowrap; }
.psum-sort .ar { color: var(--accent); margin-left: 6px; }
/* --- оглавление примеров --- */
.p-toc { border: 1px solid var(--line, #888); border-radius: 12px; background: var(--panel, #fff);
         padding: 12px 14px; margin: 14px 0 18px; }
.p-toc-title { font-size: 12px; letter-spacing: .04em; text-transform: uppercase;
               color: var(--muted); font-weight: 600; margin: 0 0 8px; }
.p-toc ol { list-style: none; margin: 0; padding: 0; display: grid;
            grid-auto-flow: column; grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 2px 20px; font-size: 12.5px; line-height: 1.35; }
.p-toc li { min-width: 0; }
.p-toc a { display: block; padding: 1px 0; color: inherit; text-decoration: none;
           border-bottom: 1px solid transparent; }
.p-toc a:hover, .p-toc a:focus { color: var(--accent); border-bottom-color: var(--line-soft); }
.p-toc-n { color: var(--muted); font-variant-numeric: tabular-nums; }
.p-toc-meta { color: var(--dim); font-size: 11.5px; white-space: nowrap; }
@media (max-width: 820px) {
  .p-toc ol { display: block; }
  .p-toc li { margin: 0 0 3px; }
}

/* --- раскрывающиеся примеры --- */
.p-case-wrap { border: 1px solid var(--line, #888); border-radius: 12px; background: var(--panel, #fff);
               margin: 14px 0; scroll-margin-top: 70px; }
.p-case-wrap[hidden] { display: none !important; }
.p-case-wrap > summary { list-style: none; cursor: pointer; padding: 11px 14px;
    display: flex; flex-wrap: wrap; align-items: center; gap: 6px 12px; border-radius: 12px; }
.p-case-wrap > summary::-webkit-details-marker { display: none; }
.p-case-wrap > summary::before { content: "▸"; color: var(--accent); font-size: 12px;
    line-height: 1; }
.p-case-wrap[open] > summary::before { content: "▾"; }
.p-case-wrap > summary:hover { background: var(--panel-2, #f2f2f2); }
.p-case-sum-title { font-weight: 600; }
.p-case-sum-meta { font-size: 12px; color: var(--muted); }
.p-case-wrap .p-case-body { padding: 0 14px 14px; }
.p-case-wrap .p-case { margin: 0 !important; padding: 0 !important; border: 0 !important;
                       background: none !important; }

/* --- чипы-ссылки на модули: не пилюля фильтра --- */
.p-chips { display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 10px 0 4px; }
.chip-link { display: inline-flex; align-items: center; gap: 4px; font-size: 12px;
    color: inherit; text-decoration: none; background: none; border: 0; border-radius: 0;
    border-bottom: 1px dashed var(--line, #888); padding: 1px 0; }
.chip-link:hover { color: var(--accent); border-bottom-color: var(--accent); }
.chip-link-ar { color: var(--accent); }

/* --- самопроверка --- */
.p-num-hidden { color: var(--accent, #0a7); letter-spacing: .08em; }
.p-check { margin: 14px 0 0; padding: 10px 12px; border: 1px solid var(--line, #888);
           border-radius: 10px; background: var(--panel-2, #f7f7f7); }
.p-check-q { font-size: 14px; }
.p-check-basis { margin: 3px 0 8px; }
.p-check-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.check-input { width: 7.5em; padding: 4px 8px; font: inherit; font-size: 14px;
               color: inherit; background: var(--panel, #fff);
               border: 1px solid var(--line, #888);
               border-radius: 7px; }
.check-input:focus { outline: 2px solid var(--accent); outline-offset: 1px; }
.p-check-btn { padding: 4px 12px; font: inherit; font-size: 13px; cursor: pointer;
               color: var(--accent, #0a7); background: none;
               border: 1px solid var(--accent, #0a7);
               border-radius: 7px; }
.p-check-btn:hover { background: var(--accent); color: var(--panel, #000); }
.p-check-res { font-size: 13px; }
.p-check-res.idle { color: var(--muted); }
.p-check-res.ok { color: #3ddc84; }
.p-check-res.bad { color: #ff6b6b; }

@media print {
  @page { size: A4; margin: 8mm; }
  .pf, .p-grid, .pager, .to-top, .p-toc { display: none !important; }
  /* раскрытые примеры печатаются целиком, сводка и кнопки проверки — нет */
  details.p-case-wrap { border: 0 !important; background: none !important;
      margin: 0 !important; padding: 0 !important;
      page-break-after: always; break-after: page; }
  details.p-case-wrap:last-of-type { page-break-after: auto; break-after: auto; }
  details.p-case-wrap > summary { display: none !important; }
  details.p-case-wrap > .p-case-body { padding: 0 !important; }
  .p-check { border: 0 !important; background: none !important; padding: 0 !important;
             break-inside: avoid; }
  .p-check-btn, .p-check-res { display: none !important; }
  .chip-link { border-bottom: 0 !important; }
  .psum-wrap { page-break-after: always; break-after: page; }
  main .p-case, main .p-case[hidden] { display: block !important; margin: 0 !important;
      border: 0 !important; padding: 0 0 6mm !important;
      page-break-inside: avoid; break-inside: avoid;
      page-break-after: always; break-after: page; }
  main .p-case:last-of-type { page-break-after: auto; break-after: auto; }
  main .p-case .chip { border: 0 !important; padding-left: 0; }
  /* компактный набор: пример целиком на одной странице A4 */
  main .p-case { font-size: 8.9px; line-height: 1.26; }
  main .p-case h2 { font-size: 12pt; margin: 0 0 2px !important; }
  main .p-case h3 { font-size: 9.6px; margin: 6px 0 2px !important; }
  main .p-case p { margin: 3px 0; }
  main .p-case .lead { font-size: 9.4px; margin: 2px 0 4px !important; }
  main .p-case .small, main .p-case .muted { font-size: 8.2px; }
  main .p-case table { font-size: 8.2px; }
  main .p-case td, main .p-case th { padding: 1.5px 3px; }
  main .p-case .panel, main .p-case .card { padding: 6px 8px !important; }
  main .p-case .grid { gap: 6px; }
  main .p-case .num-circle { width: 15px; height: 15px; font-size: 9px; }
  main .p-case div[style*="margin:12px 0"] { margin: 5px 0 !important; }
  main .p-case > div[style*="margin:22px 0"] { margin: 0 !important; }
  main .p-case a { text-decoration: none; }
}
</style>"""

_PAGE_JS = """<script>
(function () {
  var bar = document.getElementById('pf');
  if (!bar) return;
  var cards = [].slice.call(document.querySelectorAll('.p-card'));
  var rows = [].slice.call(document.querySelectorAll('.p-row'));
  var blocks = [].slice.call(document.querySelectorAll('.p-case-wrap'));
  var count = document.getElementById('pf-count');
  var empty = document.getElementById('pf-empty');
  var state = { level: null, product: null };
  var first = true;

  function ok(el) {
    return (!state.level || el.getAttribute('data-level') === state.level) &&
           (!state.product || el.getAttribute('data-product') === state.product);
  }
  function hash() {
    var parts = [];
    if (state.level) parts.push('level-' + state.level);
    if (state.product) parts.push('product-' + state.product);
    return parts.length ? '#' + parts.join('+') : '';
  }
  function apply() {
    var n = 0;
    cards.forEach(function (el) { var on = ok(el); el.hidden = !on; if (on) n++; });
    blocks.forEach(function (el) { el.hidden = !ok(el); });
    rows.forEach(function (el) { el.hidden = !ok(el); });
    if (count) count.textContent = 'Показано ' + n + ' из ' + cards.length;
    var c2 = document.getElementById('pf-count2');
    if (c2) c2.textContent = n;
    if (empty) empty.hidden = n > 0;
    [].forEach.call(bar.querySelectorAll('.pf-chip'), function (b) {
      var k = b.getAttribute('data-kind'), v = b.getAttribute('data-val');
      var on = (k === 'all' && !state.level && !state.product) ||
               (k === 'level' && state.level === v) ||
               (k === 'product' && state.product === v);
      b.classList.toggle('on', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    if (!first && history.replaceState) {
      history.replaceState(null, '', hash() || location.pathname + location.search);
    }
    first = false;
  }
  function parse() {
    var h = (location.hash || '').replace(/^#/, '');
    var m = h.match(/level-([1-5])/);
    state.level = m ? m[1] : null;
    m = h.match(/product-(ansys|kicad|knime)/) || h.match(/(?:^|\\+)(ansys|kicad|knime)/);
    state.product = m ? m[1] : null;
  }
  bar.addEventListener('click', function (e) {
    var b = e.target.closest ? e.target.closest('.pf-chip') : null;
    if (!b) return;
    var k = b.getAttribute('data-kind'), v = b.getAttribute('data-val');
    if (k === 'all') { state.level = null; state.product = null; }
    else if (k === 'level') { state.level = (state.level === v) ? null : v; }
    else { state.product = (state.product === v) ? null : v; }
    apply();
  });
  window.addEventListener('hashchange', function () {
    if (/level-[1-5]|product-(ansys|kicad|knime)/.test(location.hash)) { parse(); apply(); }
  });
  var tbody = document.querySelector('#psum tbody');
  var btn = document.getElementById('psum-gain');
  var dir = -1;  /* первый клик — по убыванию |выигрыша| */
  if (btn && tbody) {
    btn.addEventListener('click', function () {
      dir = -dir;
      rows.slice().sort(function (a, b) {
        var d = (Math.abs(+b.getAttribute('data-gain')) - Math.abs(+a.getAttribute('data-gain'))) * dir;
        return d || (+a.getAttribute('data-level') - +b.getAttribute('data-level'));
      }).forEach(function (r) { tbody.appendChild(r); });
      var ar = btn.querySelector('.ar');
      if (ar) ar.textContent = dir > 0 ? '↓' : '↑';
      btn.setAttribute('aria-sort', dir > 0 ? 'descending' : 'ascending');
      var th = btn.closest ? btn.closest('th') : null;
      if (th) {
        var old = document.querySelector('th[aria-sort]:not([aria-sort="none"])');
        if (old && old !== th) old.setAttribute('aria-sort', 'none');
      }
      btn.removeAttribute('aria-sort');
      if (th) th.setAttribute('aria-sort', dir > 0 ? 'descending' : 'ascending');
    });
  }
  /* --- самопроверка: разбор ответа, сверка с допуском 2 % --- */
  function parseAnswer(raw) {
    if (!raw) return null;
    var s = String(raw).replace(/[\\u00a0\\u202f\\u2009]/g, '').replace(/\\s+/g, '');
    s = s.replace(/\\u2212/g, '-').replace(/,/g, '.');
    s = s.replace(/[^0-9.+\\-]/g, '');   /* единицы в ответе игнорируем */
    if (!s || !isFinite(Number(s))) return null;
    return Number(s);
  }
  function fmtNum(v) {
    if (Math.abs(v - Math.round(v)) < 1e-9) return String(Math.round(v));
    return String(parseFloat(v.toFixed(4))).replace('.', ',');
  }
  function fmtPct(p) {
    if (p >= 10) return String(Math.round(p));
    var s = p.toFixed(1).replace(/0+$/, '').replace(/\\.$/, '');
    return (s || '0').replace('.', ',');
  }
  function revealNumber(box) {
    /* число лежит в таблице выше по документу: ищем в том же примере */
    var scope = (box.closest ? box.closest('details') : null) || document;
    var cell = scope.querySelector('[data-num-hidden]');
    if (!cell) return;
    cell.textContent = cell.getAttribute('data-hidden-value') || '';
    cell.removeAttribute('data-num-hidden');
    cell.classList.remove('p-num-hidden');
  }
  function checkOne(box) {
    var input = box.querySelector('.check-input');
    var res = box.querySelector('.p-check-res');
    if (!input || !res) return;
    var target = parseFloat(box.getAttribute('data-answer'));
    var disp = box.getAttribute('data-disp') || '';
    var unit = box.getAttribute('data-unit') || '';
    var tail = (unit && unit !== '—') ? (' ' + unit) : '';
    var tol = parseFloat(box.getAttribute('data-tol'));
    if (!isFinite(tol)) tol = 2;
    var val = parseAnswer(input.value);
    if (val === null) {
      res.className = 'p-check-res idle';
      res.textContent = 'Введите число';
      return;
    }
    if (!isFinite(target)) return;
    var diff = target === 0 ? Math.abs(val)
      : Math.abs(val - target) / Math.abs(target) * 100;
    revealNumber(box);
    if (diff <= tol + 1e-9) {
      res.className = 'p-check-res ok';
      res.textContent = 'Верно: ' + disp + tail + ', расхождение ' + fmtPct(diff) + ' %';
    } else {
      res.className = 'p-check-res bad';
      res.textContent = 'Неверно: в таблице ' + disp + tail + ', у вас ' + fmtNum(val)
        + ' — расхождение ' + fmtPct(diff) + ' %';
    }
  }
  document.addEventListener('click', function (e) {
    var t = e.target;
    var btn = (t && t.closest) ? t.closest('.p-check-btn') : null;
    if (!btn) return;
    var box = btn.closest('.p-check');
    if (box) checkOne(box);
  });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter' && e.keyCode !== 13) return;
    var t = e.target;
    if (!t || !t.classList || !t.classList.contains('check-input')) return;
    var box = t.closest ? t.closest('.p-check') : null;
    if (box) { e.preventDefault(); checkOne(box); }
  });

  /* --- оглавление и карточки: открыть нужный пример --- */
  function openById(id) {
    var el = id ? document.getElementById(id) : null;
    if (!el || !el.closest) return;
    var det = el.closest('details');
    if (det) det.open = true;
  }
  document.addEventListener('click', function (e) {
    var t = e.target;
    var a = (t && t.closest) ? t.closest('.p-toc a, .p-card') : null;
    if (!a) return;
    var href = a.getAttribute('href') || '';
    if (href.charAt(0) === '#') openById(href.slice(1));
  });
  window.addEventListener('hashchange', function () {
    openById((location.hash || '').replace(/^#/, ''));
  });
  if (location.hash && location.hash.indexOf('case-') === 1) {
    openById(location.hash.slice(1));
  }

  /* --- печать: перед печатью раскрыть все примеры, после — восстановить --- */
  var wraps = [].slice.call(document.querySelectorAll('.p-case-wrap'));
  var closedForPrint = [];
  function openAllForPrint() {
    closedForPrint = [];
    wraps.forEach(function (d) {
      if (!d.open) { closedForPrint.push(d); d.open = true; }
    });
  }
  function restoreAfterPrint() {
    closedForPrint.forEach(function (d) { d.open = false; });
    closedForPrint = [];
  }
  window.addEventListener('beforeprint', openAllForPrint);
  window.addEventListener('afterprint', restoreAfterPrint);
  if (window.matchMedia) {
    var mq = window.matchMedia('print');
    var onMq = function (m) { if (m.matches) openAllForPrint(); else restoreAfterPrint(); };
    if (mq.addEventListener) mq.addEventListener('change', onMq);
    else if (mq.addListener) mq.addListener(onMq);
  }

  parse();
  apply();
})();
</script>"""


def _gain_text(pct):
    """−50 % / +18,5 % — знак и запятая, как в тексте примеров."""
    v = float(pct)
    t = f"{abs(v):.1f}".rstrip("0").rstrip(".")
    return ("−" if v < 0 else "+") + t.replace(".", ",") + " %"


def _filter_bar(cases, esc):
    levels = {}
    products = {}
    for c in cases:
        lv = int(c.get("level", 1))
        levels[lv] = levels.get(lv, 0) + 1
        pr = c.get("product", "")
        products[pr] = products.get(pr, 0) + 1
    rows = []
    rows.append('<div class="pf-row"><span class="pf-lbl">Уровень</span>'
                f'<button type="button" class="chip pf-chip" data-kind="all" data-val="" '
                f'aria-pressed="true">все<span class="n">{len(cases)}</span></button>')
    for lv in range(1, 6):
        n = levels.get(lv, 0)
        rows.append(f'<button type="button" class="chip pf-chip" data-kind="level" data-val="{lv}" '
                    f'aria-pressed="false" title="уровень {lv} — {esc(LEVEL_NAMES[lv])}: '
                    f'{n} примеров">уровень {lv}<span class="n">{n}</span></button>')
    rows.append("</div>")
    rows.append('<div class="pf-row"><span class="pf-lbl">Продукт</span>')
    for pr in ("ansys", "kicad", "knime"):
        n = products.get(pr, 0)
        rows.append(f'<button type="button" class="chip pf-chip" data-kind="product" data-val="{pr}" '
                    f'aria-pressed="false" title="{esc(PRODUCT_TITLES[pr])}: {n} примеров">'
                    f'<span class="sw" style="background:{PRODUCT_COLORS[pr]}"></span>'
                    f'{esc(PRODUCT_TITLES[pr])}<span class="n">{n}</span></button>')
    rows.append(f'<span class="pf-count" id="pf-count">Показано {len(cases)} из {len(cases)}</span>')
    rows.append("</div>")
    return ('<div class="pf" id="pf" role="group" aria-label="Фильтр примеров">'
            + "".join(rows) + "</div>")


def _summary_table(cases, esc):
    rows = []
    for i, c in enumerate(cases, 1):
        lv = int(c.get("level", 1))
        pr = c.get("product", "")
        o = c.get("optimize") or {}
        rows.append(
            f'<tr class="p-row" data-level="{lv}" data-product="{esc(pr)}" '
            f'data-gain="{float(c.get("gain_pct", 0)):.4f}">'
            f'<td class="small muted">{i}</td>'
            f'<td><b class="mono">{lv}</b> <span class="small muted">'
            f'{esc(LEVEL_NAMES.get(lv, ""))}</span></td>'
            f'<td style="white-space:nowrap;color:{PRODUCT_COLORS.get(pr, "var(--muted)")}">'
            f'{esc(PRODUCT_TITLES.get(pr, pr))}</td>'
            f'<td>{esc(o.get("what", ""))}</td>'
            f'<td class="mono" style="text-align:right;white-space:nowrap">'
            f'{_gain_text(c.get("gain_pct", 0))}</td></tr>'
        )
    return ('<h2 id="summary" style="margin:26px 0 8px">Сводная таблица</h2>'
            f'<p class="small muted" style="margin:0 0 8px">{len(cases)} строки: уровень, продукт, что '
            'оптимизировали и выигрыш в процентах к исходной метрике (масса, время, деформация, '
            'мощность — знак показывает направление). Нажмите «Выигрыш, %», чтобы отсортировать '
            'по модулю выигрыша.</p>'
            '<div class="table-wrap psum-wrap"><table id="psum">'
            '<thead><tr><th>#</th><th>Уровень</th><th>Продукт</th>'
            '<th>Что оптимизировали</th>'
            '<th style="text-align:right" aria-sort="none"><button type="button" class="psum-sort" '
            'id="psum-gain">Выигрыш, %<span class="ar" aria-hidden="true">↓</span></button></th>'
            '</tr></thead><tbody>' + "".join(rows) + '</tbody></table></div>'
            f'<p class="small muted" style="margin:6px 0 0">Показано <span id="pf-count2">'
            f'{len(cases)}</span> из {len(cases)} строк — таблица фильтруется теми же '
            'чипами.</p>')


def _toc(cases, esc):
    """Оглавление: 24 ссылки плотной сеткой в 3 колонки (по 8 строк)."""
    n = len(cases)
    rows = max(1, -(-n // 3))
    items = []
    for i, c in enumerate(cases, 1):
        lv = int(c.get("level", 1))
        pr = c.get("product", "")
        items.append(
            f'<li><a href="#case-{esc(c.get("id", ""))}">'
            f'<span class="p-toc-n">{i}.</span> {esc(c.get("title", ""))} '
            f'<span class="p-toc-meta">(уровень {lv}, '
            f'{esc(PRODUCT_TITLES.get(pr, pr))})</span></a></li>'
        )
    return ('<nav class="p-toc" aria-label="Оглавление примеров">'
            f'<div class="p-toc-title">Оглавление: {n} '
            f'{_plural(n, "пример", "примера", "примеров")}</div>'
            f'<ol style="grid-template-rows:repeat({rows},auto)">'
            + "".join(items) + "</ol></nav>")


def _case_wrap(case, base, esc, first=False):
    """Один раскрывающийся пример: <details> со сводкой и телом."""
    cid = case.get("id", "")
    level = int(case.get("level", 1))
    product = case.get("product", "")
    steps = len(case.get("steps", []))
    nums = len(case.get("numbers", []))
    body = practice_block(
        case, base, esc, with_id=False,
        extra_attrs=f'data-level="{level}" data-product="{esc(product)}"')
    return (
        f'<details class="p-case-wrap" data-level="{level}" '
        f'data-product="{esc(product)}" id="case-{esc(cid)}-wrap"'
        + (" open" if first else "") + ">"
        '<summary class="p-case-sum">'
        f'<span class="p-case-sum-lvl">{_dots(level, esc)}</span>'
        f'<span class="p-case-sum-title">{esc(case.get("title", cid))}</span>'
        f'<span class="p-case-sum-meta">{esc(PRODUCT_TITLES.get(product, product))}</span>'
        f'<span class="p-case-sum-meta">уровень {level}</span>'
        f'<span class="p-case-sum-meta">{_ops(steps)} · {_nums(nums)}</span>'
        '</summary>'
        f'<div class="p-case-body">{body}</div></details>'
    )


def practice_page(base, esc, head, topbar, search_overlay, finish):
    """Страница site/practice.html: фильтр по уровню и продукту, сводная таблица, печать."""
    cases = load_cases()
    if not cases:
        return ""
    cards = []
    for c in cases:
        level = int(c.get("level", 1))
        product = c.get("product", "")
        cards.append(
            f'<a class="card p-card" href="#case-{esc(c.get("id", ""))}" '
            f'data-level="{level}" data-product="{esc(product)}" '
            'style="text-decoration:none;display:flex;flex-direction:column">'
            f'<div style="display:flex;align-items:center;gap:8px;margin-bottom:6px">'
            f'{_dots(level, esc)}<span class="small muted">уровень {level}</span>'
            f'{_badge(product, esc)}</div>'
            f'<div class="card-title">{esc(c.get("title", ""))}</div>'
            f'<div class="card-sub" style="margin-top:auto">'
            f'{esc(_ops(len(c.get("steps", []))))} · {_nums(len(c.get("numbers", [])))}</div></a>'
        )
    blocks = [_case_wrap(c, base, esc, first=(i == 0)) for i, c in enumerate(cases)]
    total_numbers = sum(len(c.get("numbers", [])) for c in cases)
    total_levels = {}
    for c in cases:
        lv = int(c.get("level", 1))
        total_levels[lv] = total_levels.get(lv, 0) + 1
    levels_note = " · ".join(f"{lv} — {total_levels[lv]}" for lv in sorted(total_levels))
    page = "".join([
        head("Практика: от простого к сложному — Атлас", base),
        _PAGE_CSS,
        search_overlay(base),
        topbar([("Атлас", "index.html"), ("Практика", "")], base),
        '<div class="layout" style="grid-template-columns:1fr">',
        '<main style="max-width:1100px;margin:0 auto">',
        " <h1>Практика: от простого к сложному</h1>",
        f' <p class="lead">{len(cases)} производственных задач — от гибки листа до рамы стенда '
        'из 40 деталей. Уровень — число технологических операций в цепочке: одна у гибки, '
        'пять у сборки. У каждого примера есть исходные данные, порядок операций, таблица '
        'чисел с формулой или замером в основе, проверки, выигрыш от оптимизации и одна '
        'типичная ошибка с числом.</p>',
        f' <p class="small muted">Уровни: {levels_note}. Чипы ниже фильтруют карточки, '
        'примеры и строки сводной таблицы; состояние остаётся в адресе — '
        '<code>#level-3</code>, <code>#product-kicad</code>, '
        '<code>#level-3+product-knime</code>. При печати каждый пример идёт на своей '
        'странице.</p>',
        f' <p class="small muted">Числа считаны формулами (BA, δ = FL³/3EI, ISO 6336, '
        'F = T/(K·d), Coffin–Manson, L10 = (C/P)³·10⁶/(60n)) и сверены скриптом проверки; '
        'расхождений с пересчётом нет. Ссылки ведут только на документацию производителей '
        'и ISO.</p>',
        " " + _toc(cases, esc),
        " " + _filter_bar(cases, esc),
        ' <div id="pf-empty" hidden>Нет примеров с такой комбинацией уровня и продукта — '
        'снимите один из чипов.</div>',
        _summary_table(cases, esc),
        ' <h2 id="examples" style="margin:30px 0 10px">Примеры</h2>',
        f' <div class="grid cols-3 p-grid" style="margin:0 0 8px;align-items:stretch">'
        f'{"".join(cards)}</div>',
        "".join(blocks),
        " <h2>Как читать уровни</h2>",
        ' <div class="table-wrap"><table><thead><tr><th>Уровень</th><th>Операций</th>'
        '<th>Пример</th><th>Что добавляется</th></tr></thead><tbody>',
        ' <tr><td>1</td><td>1</td><td>Гибка кронштейна</td>'
        '<td>развёртка, пружинение, одна статическая проверка</td></tr>',
        ' <tr><td>2</td><td>2</td><td>Сварка + отжиг, контроль КИМ</td>'
        '<td>тепловой цикл или статистика замеров, тренд станка</td></tr>',
        ' <tr><td>3</td><td>3</td><td>Зубчатая передача, болт М10</td>'
        '<td>нормативный расчёт ISO 6336 / преднатяг и усталость резьбы</td></tr>',
        ' <tr><td>4</td><td>4</td><td>Турбодетандер, плата, подшипник</td>'
        '<td>термодинамика, термоудар пайки или динамика ротора плюс 3D-модель</td></tr>',
        ' <tr><td>5</td><td>5</td><td>Рама стенда</td>'
        '<td>контакты, submodeling, RSM и оптимизация по массе</td></tr>',
        ' </tbody></table></div>',
        f' <p class="small muted">Всего {len(cases)} примеров, {total_numbers} числовых строк. '
        'Числа — расчётные; для приёмки их заменяют заводскими замерами, порядок операций '
        'при этом не меняется.</p>',
        "</main>",
        "</div>",
        _COPY_JS,
        _PAGE_JS,
        # Поиск грузит индекс сам при первом открытии окна (app.js, ensureIndex):
        # отдельный <script src="search.js"> вешал 366 КБ на первую отрисовку.
        f'<script src="{base}assets/app.js"></script>',
        "</body></html>",
    ])
    return finish(page)
