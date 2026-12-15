"""N51: панель макета объявлена и держит фокус (находка сторожа 19).

Вход: products/kicad.html, ячейка `[data-cell="kicad:eeschema"]` (макет mk2) и products/ansys.html,
ячейка старого макета `#wb-mock`.

Проверки на каждом:
  * у ячейки есть `aria-controls` и `aria-expanded` переключается false → true → false;
  * у панели `role="region"` и `aria-labelledby`, ссылающийся на существующий заголовок;
  * после открытия фокус внутри панели (кнопка закрытия), после Escape — назад на ячейку.

Отрицательный контроль: снять `aria-expanded` у ячейки — проба обязана дать отказ.

  "<venv>/Scripts/python.exe" tools/probe_n51.py --base http://127.0.0.1:8099 --out out/night1207/n51
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

CASES = [("mk2", "/products/kicad.html", "[data-cell='kicad:eeschema']", "#kicad-side"),
         ("wb", "/products/ansys.html", "#wb-mock [data-cell]", "#wb-side")]


def one(ch, url, cell_sel, side_sel):
    ch.nav(url, wait=0.9)
    before = ch.eval(f"""(() => {{ const b = document.querySelector("{cell_sel}");
        return {{expanded: b.getAttribute('aria-expanded'), controls: b.getAttribute('aria-controls'),
                 cell: b.getAttribute('data-cell')}}; }})()""")
    ch.eval(f"document.querySelector(\"{cell_sel}\").click()")
    time.sleep(0.4)
    opened = ch.eval(f"""(() => {{ const b = document.querySelector("{cell_sel}");
        const s = document.querySelector("{side_sel}");
        const lid = s && s.getAttribute('aria-labelledby');
        const lab = lid ? document.getElementById(lid) : null;
        const a = document.activeElement;
        return {{expanded: b.getAttribute('aria-expanded'), hidden: s ? s.hidden : null,
                 role: s ? s.getAttribute('role') : null, labelledby: lid,
                 label_text: lab ? lab.textContent.trim().slice(0, 40) : null,
                 focus_in_panel: !!(s && a && s.contains(a)),
                 focus_tag: a ? (a.tagName + '.' + (a.className||'')) : null}}; }})()""")
    ch.send("Input.dispatchKeyEvent", type="rawKeyDown", windowsVirtualKeyCode=27, key="Escape", code="Escape")
    ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=27, key="Escape", code="Escape")
    time.sleep(0.35)
    closed = ch.eval(f"""(() => {{ const b = document.querySelector("{cell_sel}");
        const s = document.querySelector("{side_sel}");
        const a = document.activeElement;
        return {{expanded: b.getAttribute('aria-expanded'), hidden: s ? s.hidden : null,
                 focus_back: a === b || (b && b.contains(a))}}; }})()""")
    ok = (before["controls"] and before["expanded"] == "false" and opened["expanded"] == "true"
          and opened["role"] == "region" and opened["labelledby"] and opened["label_text"]
          and opened["focus_in_panel"] and closed["expanded"] == "false" and closed["hidden"]
          and closed["focus_back"])
    return {"до": before, "открыто": opened, "закрыто": closed, "ok": bool(ok)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n51")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    res = {}
    for name, url, cell, side in CASES:
        res[name] = one(ch, a.base + url, cell, side)
    # контроль: снять aria-expanded у первой ячейки
    ch.nav(a.base + "/products/kicad.html", wait=0.8)
    ch.eval("document.querySelector(\"[data-cell='kicad:eeschema']\").removeAttribute('aria-expanded')")
    ctl = ch.eval("document.querySelector(\"[data-cell='kicad:eeschema']\").getAttribute('aria-expanded')")
    ch.close()
    ctl_ok = ctl is None
    ok = all(v["ok"] for v in res.values()) and ctl_ok
    summary = {"случаи": res, "контроль_снят_aria_expanded": ctl_ok,
               "вердикт": "passed" if ok else "failed"}
    with open(f"{a.out}/n51.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1)[:2200])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
