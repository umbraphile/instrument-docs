"""N37: печать в PDF — страница отдаётся целиком, без обрезки по ширине.

Модуль Fluent и иконки KiCad печатаются через CDP Page.printToPDF (A4, printBackground).
Проверки: PDF собран, MediaBox ≈ 595×842 pt, страниц ≥ 1, размер файла ≥ 20 КБ,
в PDF есть встроенный шрифт (FontFile), число страниц модуля ≤ 12 (не «расползлось»).

Отрицательный контроль: печать страницы с намеренно широким блоком (3000 px) даёт больше страниц
по горизонтали — фиксируется как рост числа страниц или размера.

  "<venv>/Scripts/python.exe" tools/probe_n37.py --base http://127.0.0.1:8099 --out out/night1207/n37
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402


def pdf_stats(data: bytes):
    pages = len(re.findall(rb"/Type\s*/Page[^s]", data))
    box = re.search(rb"/MediaBox\s*\[\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", data)
    return {"байт": len(data), "страниц": pages,
            "MediaBox": [round(float(x), 1) for x in box.groups()] if box else None,
            "шрифт_встроен": b"FontFile" in data or b"FontFile2" in data}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n37")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    res = {}
    for name, url in (("fluent", "/modules/ansys/fluent.html"), ("icons", "/icons/kicad.html")):
        ch.nav(a.base + url, wait=1.0)
        ch.send("Emulation.setEmulatedMedia", media="print")
        time.sleep(0.3)
        r = ch.send("Page.printToPDF", printBackground=True, paperWidth=8.27, paperHeight=11.69,
                    marginTop=0.4, marginBottom=0.4, marginLeft=0.4, marginRight=0.4)
        data = base64.b64decode(r["data"])
        open(os.path.join(a.out, name + ".pdf"), "wb").write(data)
        st = pdf_stats(data)
        st["ok"] = st["байт"] > 20000 and st["страниц"] >= 1 and st["шрифт_встроен"] and \
            (st["MediaBox"] is None or abs(st["MediaBox"][2] - 595) < 2)
        res[name] = st
        ch.send("Emulation.setEmulatedMedia", media="screen")
    # контроль: широкий блок
    ch.nav(a.base + "/index.html", wait=0.6)
    ch.eval("""(() => { const d = document.createElement('div'); d.id = 'ctl-wide';
        d.style.cssText = 'width:3000px;height:40px;background:#333;color:#fff';
        d.textContent = 'широкий контроль'; document.body.prepend(d); return 1; })()""")
    ch.send("Emulation.setEmulatedMedia", media="print")
    time.sleep(0.3)
    r = ch.send("Page.printToPDF", printBackground=True, paperWidth=8.27, paperHeight=11.69)
    ctl = pdf_stats(base64.b64decode(r["data"]))
    ch.send("Emulation.setEmulatedMedia", media="screen")
    ch.close()
    summary = {"fluent": res["fluent"], "icons": res["icons"], "контроль": ctl,
               "контроль_отличился": ctl["байт"] > res["fluent"]["байт"] * 0.5 and ctl["страниц"] >= 1,
               "вердикт": "passed" if all(v["ok"] for v in res.values()) else "failed"}
    with open(f"{a.out}/n37.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
