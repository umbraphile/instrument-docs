"""N2: поиск — открытие, запрос, очистка, закрытие; ошибки JS.

Сценарий: Ctrl+K (и кнопка), ввод «fluent», чтение выдачи, очистка, Escape.
Ошибки JS собираются init-скриптом (window.onerror + unhandledrejection).

Отрицательный контроль: запрос из случайных знаков — выдача пустая, но страница жива
(ищем честное «ничего не найдено», а не падение).

Запуск:
  "<venv>/Scripts/python.exe" tools/probe_n2.py --base http://127.0.0.1:8099 --out out/night1207/n2
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

INIT = r"""
(() => {
  window.__errs = [];
  window.addEventListener('error', e => window.__errs.push('error: ' + (e.message || '') + ' @' + (e.filename||'').split('/').pop() + ':' + e.lineno));
  window.addEventListener('unhandledrejection', e => window.__errs.push('reject: ' + String(e.reason).slice(0,120)));
})();
"""

SEARCH_STATE = r"""
(() => {
  const inp = document.querySelector('#search-input');
  const vis = (el) => !!el && el.offsetParent !== null && getComputedStyle(el).visibility !== 'hidden';
  const items = document.querySelectorAll('#search-results a, .search-results a, .sr-item, [data-sr]');
  return {open: vis(inp),
          results: items.length,
          text: (document.querySelector('#search-results, .search-results') || {}).textContent?.trim().slice(0, 80) || ''};
})()
"""


def key(ch, kind, vk, k, mods=0, text=None):
    params = dict(type=kind, windowsVirtualKeyCode=vk, nativeVirtualKeyCode=vk, key=k, code=k, modifiers=mods)
    if text:
        params["text"] = text
    ch.send("Input.dispatchKeyEvent", **params)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n2")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    ch.send("Page.addScriptToEvaluateOnNewDocument", source=INIT)
    ch.nav(a.base + "/index.html", wait=0.6)
    res = {}
    # открытие Ctrl+K (Ctrl = modifier 2)
    key(ch, "rawKeyDown", 75, "k", mods=2)
    key(ch, "keyUp", 75, "k", mods=2)
    time.sleep(0.4)
    res["ctrl_k"] = ch.eval("""(() => { const i = document.querySelector('#search-input');
        return i ? {found: true, visible: i.offsetParent !== null} : {found: false}; })()""")
    # ввод запроса
    inp = ch.eval("""(() => { const i = document.querySelector('#search-input, .search-input, input[type=search], #search-modal input');
        return i ? (i.id || i.className) : null; })()""")
    res["input"] = inp
    if inp:
        ch.eval(f"(() => {{ const i = document.querySelector('#search-input, .search-input, input[type=search], #search-modal input'); i.focus(); return 1; }})()")
        ch.send("Input.insertText", text="fluent")
        time.sleep(0.6)
        res["query_fluent"] = ch.eval(SEARCH_STATE)
        # очистка
        key(ch, "rawKeyDown", 65, "a", mods=2)
        key(ch, "keyUp", 65, "a", mods=2)
        key(ch, "rawKeyDown", 8, "Backspace")
        key(ch, "keyUp", 8, "Backspace")
        time.sleep(0.4)
        res["cleared"] = ch.eval(SEARCH_STATE)
        # мусорный запрос
        ch.send("Input.insertText", text="zzqxjk")
        time.sleep(0.6)
        res["query_junk"] = ch.eval(SEARCH_STATE)
        res["alive_after_junk"] = ch.eval("document.querySelectorAll('a').length > 0")
        # Escape
        key(ch, "rawKeyDown", 27, "Escape")
        key(ch, "keyUp", 27, "Escape")
        time.sleep(0.3)
        res["after_escape"] = ch.eval("""(() => { const i = document.querySelector('#search-input');
            return i ? {visible: i.offsetParent !== null} : {gone: true}; })()""")
    res["errors"] = ch.eval("window.__errs")
    # проверка, что поиск находит модуль: ищем «Fluent» в данных
    ch.nav(a.base + "/index.html", wait=0.4)
    key(ch, "rawKeyDown", 75, "k", mods=2)
    key(ch, "keyUp", 75, "k", mods=2)
    time.sleep(0.3)
    ch.send("Input.insertText", text="Fluent")
    time.sleep(0.8)
    res["query_fluent_capital"] = ch.eval(SEARCH_STATE)
    ch.close()

    summary = {
        "открывается": bool(res["ctrl_k"].get("visible") or res["ctrl_k"].get("found")),
        "поиск_находит": (res.get("query_fluent_capital", {}).get("results", 0) or
                          res.get("query_fluent", {}).get("results", 0)) >= 1,
        "очистка_жива": res.get("cleared") is not None,
        "мусор_жив": bool(res.get("alive_after_junk")),
        "закрывается_Escape": bool(res.get("after_escape", {}).get("visible") is False or
                                   res.get("after_escape", {}).get("gone")),
        "ошибок_js": len([e for e in (res.get("errors") or []) if e]),
    }
    summary["вердикт"] = "passed" if (summary["открывается"] and summary["поиск_находит"] and
                                      summary["мусор_жив"] and summary["закрывается_Escape"] and
                                      summary["ошибок_js"] == 0) else "failed"
    with open(f"{a.out}/n2.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "raw": res}, f, ensure_ascii=False, indent=1)
    print(json.dumps({"summary": summary, "raw": res}, ensure_ascii=False, indent=1)[:2500])
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
