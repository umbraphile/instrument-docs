"""N4: печатная версия — боковое меню скрыто, переполнения нет, заголовки видимы.

Emulation.setEmulatedMedia media=print на странице продукта и модуля:
  * число видимых ссылок бокового меню = 0;
  * переполнение документа по ширине = 0;
  * все h1/h2 (первые 12) видимы (offsetParent не null, нет display:none).

Отрицательный контроль: при media=screen боковое меню видно — если и там 0, проба слепая.

Запуск:
  "<venv>/Scripts/python.exe" tools/probe_n4.py --base http://127.0.0.1:8099 --out out/night1207/n4
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

JS = r"""
(() => {
  const side = document.querySelector('.sidebar, aside.side');
  const vis = (el) => !!el && el.offsetParent !== null && getComputedStyle(el).display !== 'none'
                      && getComputedStyle(el).visibility !== 'hidden';
  const heads = Array.from(document.querySelectorAll('h1, h2')).slice(0, 12)
    .map(h => ({t: h.textContent.trim().slice(0, 30), visible: vis(h),
                parentVisible: h.parentElement ? vis(h.parentElement) : true}));
  return {sidebar: side ? vis(side) : null,
          sidebarLinks: side ? side.querySelectorAll('a').length : 0,
          overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
          heads, hiddenHeads: heads.filter(h => !h.visible && h.parentVisible).map(h => h.t),
          hiddenWithBlock: heads.filter(h => !h.visible && !h.parentVisible).map(h => h.t)};
})()
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n4")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    res = {}
    for page in ("products/ansys.html", "products/kicad.html", "modules/ansys/fluent.html"):
        ch.nav(f"{a.base}/{page}")
        ch.send("Emulation.setEmulatedMedia", media="print")
        pr = ch.eval(JS)
        ch.send("Emulation.setEmulatedMedia", media="screen")
        sc = ch.eval(JS)
        res[page] = {"print": pr, "screen": sc}
        print(page, "print: sidebar", pr["sidebar"], "overflow", pr["overflow"],
              "hiddenHeads", len(pr["hiddenHeads"]), "| screen: sidebar", sc["sidebar"],
              "links", sc["sidebarLinks"])
    ch.close()
    ok = all(v["print"]["overflow"] == 0 and not v["print"]["hiddenHeads"] and
             v["print"]["sidebar"] is not True for v in res.values())
    control = all(v["screen"]["sidebar"] is True for v in res.values())
    summary = {"печать_без_меню": ok, "контроль_экран_с_меню": control,
               "вердикт": "passed" if ok and control else "failed"}
    with open(f"{a.out}/n4.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "pages": res}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
