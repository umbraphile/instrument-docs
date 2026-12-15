"""Блок «Что обычно идёт не так»: разбор типичных ошибок задачи модуля.

Источник данных — авторский сценарий `data/scenarios/<product>/<module>.json`:
поля `errors` (симптом → причина → правка) и `result` (признак закрытой задачи).

Зачем отдельный блок: на страницах с окном-макетом общая сцена
«Решение задачи в окне программы» подавлена (один макет на страницу), и разбор
ошибок вместе с ней исчезал с 13 ключевых модулей. Блок возвращает текст без
второго макета: раскрывающиеся строки, CSS отдельно в site/assets/errors.css.

HTML собирается здесь, оформление — только классами. Никакого JS.
"""
from __future__ import annotations

import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

_cache: dict = {}
_mod_errors_cache = None


def _module_errors() -> dict:
    """Дополнительный источник разборов: data/module-errors.json (волна C8).
    Нужен для модулей без авторского сценария: поля errors и result."""
    global _mod_errors_cache
    if _mod_errors_cache is None:
        try:
            with open(os.path.join(DATA, "module-errors.json"), encoding="utf-8") as f:
                _mod_errors_cache = json.load(f)
        except (OSError, ValueError):
            _mod_errors_cache = {}
    return _mod_errors_cache


def _esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _scenario(product: str, module_id: str) -> dict:
    key = f"{product}/{module_id}"
    if key not in _cache:
        path = os.path.join(DATA, "scenarios", product, f"{module_id}.json")
        try:
            with open(path, encoding="utf-8") as f:
                _cache[key] = json.load(f)
        except (OSError, ValueError):
            _cache[key] = {}
        if not (_cache[key].get("errors") or []):
            extra = (_module_errors().get(product) or {}).get(module_id)
            if isinstance(extra, dict) and extra.get("errors"):
                merged = dict(_cache[key])
                merged["errors"] = extra.get("errors") or []
                if extra.get("result"):
                    merged["result"] = extra["result"]
                _cache[key] = merged
    return _cache[key]


def count(product: str, module_id: str) -> int:
    return len(_scenario(product, module_id).get("errors") or [])


def block(product: str, module_id: str) -> str:
    """Секция с ошибками или пустая строка, если данных нет."""
    sc = _scenario(product, module_id)
    errors = [e for e in (sc.get("errors") or []) if e.get("symptom")]
    if not errors:
        return ""
    rows = []
    for i, e in enumerate(errors, 1):
        cause = e.get("cause") or ""
        fix = e.get("fix") or ""
        body = []
        if cause:
            body.append(f'<p><b>Причина.</b> {_esc(cause)}</p>')
        if fix:
            body.append(f'<p><b>Что сделать.</b> {_esc(fix)}</p>')
        rows.append(
            f'<details class="err"><summary><span class="err-n">{i}</span>'
            f'<span class="err-s">{_esc(e["symptom"])}</span></summary>'
            f'<div class="err-b">{"".join(body)}</div></details>'
        )
    result = (sc.get("result") or "").strip()
    tail = (f'<div class="err-result"><b>Задача закрыта, когда.</b> {_esc(result)}</div>'
            if result else "")
    return (
        '<section class="errbox">'
        '<h2 id="errors">Что обычно идёт не так</h2>'
        f'<p class="muted">Признаки в окне, причина и правка — {len(errors)} разборов '
        'по шагам этой задачи.</p>'
        + "".join(rows) + tail +
        '</section>'
    )
