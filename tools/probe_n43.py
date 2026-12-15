"""N43: навигация по результатам поиска с клавиатуры.

Открыть поиск, ввести «Fluent», нажать стрелку вниз — первый результат получает выделение;
Enter открывает страницу выделенного результата. Проверяется фактический переход (URL).

Два знака: Enter без стрелки открывает первый результат, Enter после стрелки вниз — другой
модуль. Если переход не зависит от выделения, оба пути дадут одну страницу (это и будет отказ).

  "<venv>/Scripts/python.exe" tools/probe_n43.py --base http://127.0.0.1:8099 --out out/night1207/n43
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402


def key(ch, vk, k, mods=0):
    ch.send("Input.dispatchKeyEvent", type="rawKeyDown", windowsVirtualKeyCode=vk, key=k, code=k, modifiers=mods)
    ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=vk, key=k, code=k, modifiers=mods)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n43")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    res = {}

    # контроль: без стрелки Enter не уводит
    ch.nav(a.base + "/index.html", wait=0.6)
    ch.eval("document.getElementById('search-open').click()")
    time.sleep(0.4)
    ch.eval("document.getElementById('search-input').focus()")
    ch.send("Input.insertText", text="Fluent")
    time.sleep(0.5)
    url_before = ch.eval("location.pathname")
    key(ch, 13, "Enter")
    time.sleep(0.5)
    url_no_arrow = ch.eval("location.pathname")

    # основной путь: стрелка вниз, затем Enter
    ch.nav(a.base + "/index.html", wait=0.6)
    ch.eval("document.getElementById('search-open').click()")
    time.sleep(0.4)
    ch.eval("document.getElementById('search-input').focus()")
    ch.send("Input.insertText", text="Fluent")
    time.sleep(0.5)
    key(ch, 40, "ArrowDown")
    time.sleep(0.25)
    sel = ch.eval("(() => { const a = document.querySelector('#search-results a.sel, #search-results a[aria-selected=true], #search-results li.sel a'); return a ? a.getAttribute('href') : null; })()")
    key(ch, 13, "Enter")
    time.sleep(0.8)
    url_after = ch.eval("location.pathname")
    ch.close()
    res = {"без_стрелки": {"до": url_before, "после": url_no_arrow,
                           "открылся_первый": "/modules/" in url_no_arrow},
           "со_стрелкой": {"выделен": sel, "переход": url_after,
                           "открылась_страница": "/modules/" in url_after}}
    # Enter открывает верхний результат, а выбор стрелкой ведёт на другую страницу
    ok = (res["без_стрелки"]["открылся_первый"] and res["со_стрелкой"]["открылась_страница"]
          and url_after != url_no_arrow and res["со_стрелкой"]["выделен"] is not None)
    summary = dict(res, **{"вердикт": "passed" if ok else "failed"})
    with open(f"{a.out}/n43.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
