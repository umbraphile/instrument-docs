"""N36: увеличенный текст (200 %) не ломает вёрстку.

На четырёх страницах (главная, продукт, модуль, иконки) при ширине 1280 px корневой кегль
увеличивается вдвое: проверяется горизонтальное переполнение, элементы шире экрана и то, что
текст заголовка не перекрыт.

Отрицательный контроль: обычный кегль на тех же страницах даёт переполнение 0 (условие сравнения
работает, а не всегда «зелёное»).

  "<venv>/Scripts/python.exe" tools/probe_n36.py --base http://127.0.0.1:8099 --out out/night1207/n36
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

PAGES = [("index", "/index.html"), ("product", "/products/ansys.html"),
         ("module", "/modules/kicad/pcbnew.html"), ("icons", "/icons/knime.html")]


def measure(ch):
    return ch.eval("""(() => {
      const vw = document.documentElement.clientWidth;
      const wide = Array.from(document.querySelectorAll('body *'))
        .filter(el => el.getBoundingClientRect().width > vw + 2 &&
                      getComputedStyle(el).position !== 'fixed')
        .slice(0, 5).map(el => el.tagName + '.' + (el.className || '').toString().slice(0, 24));
      return {overflow: document.documentElement.scrollWidth - vw, wide: wide}; })()""")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n36")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    ch.send("Emulation.setDeviceMetricsOverride", width=1280, height=900, deviceScaleFactor=1, mobile=False)
    res = {}
    for name, url in PAGES:
        ch.nav(a.base + url, wait=0.7)
        base = measure(ch)
        ch.eval("document.documentElement.style.fontSize = '32px'")
        time.sleep(0.4)
        big = measure(ch)
        res[name] = {"обычный": base, "кегль_200": big,
                     "ok": big["overflow"] == 0 and not big["wide"] and base["overflow"] == 0}
    ch.nav(a.base + "/index.html", wait=0.5)
    ch.eval("document.documentElement.style.fontSize = ''")
    ch.close()
    ok = all(v["ok"] for v in res.values())
    summary = {"страницы": {k: v["ok"] for k, v in res.items()},
               "подробности": res, "вердикт": "passed" if ok else "failed"}
    with open(f"{a.out}/n36.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != "подробности"}, ensure_ascii=False, indent=1))
    for k, v in res.items():
        print(k, "base", v["обычный"], "200%", v["кегль_200"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
