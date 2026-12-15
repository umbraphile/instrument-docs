"""N5: страница без JavaScript — текст и ссылки на месте.

Emulation.setScriptExecutionDisabled(true), затем:
  * длина видимого текста body ≥ 2000 знаков на главной и ≥ 1500 на странице модуля;
  * число ссылок ≥ 20;
  * на месте h1 и заголовок продукта/модуля.

Отрицательный контроль: с включённым JS блок «Недавно смотрели» (#recent) заполняется из
localStorage — без JS его содержимое пустое. Если и с JS пусто, проба слепая.

Запуск:
  "<venv>/Scripts/python.exe" tools/probe_n5.py --base http://127.0.0.1:8099 --out out/night1207/n5
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

JS = r"""
(() => ({
  textLen: (document.body.innerText || '').length,
  links: document.querySelectorAll('a[href]').length,
  h1: (document.querySelector('h1') || {}).textContent?.trim().slice(0, 40) || '',
  recent: (document.getElementById('recent') || {}).innerHTML?.length || 0
}))()
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n5")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    res = {}
    # сначала с JS: подготовить localStorage, чтобы #recent заполнился
    ch.nav(a.base + "/modules/ansys/fluent.html")
    ch.nav(a.base + "/index.html")
    res["with_js"] = ch.eval(JS)
    ch.send("Emulation.setScriptExecutionDisabled", value=True)
    for page, minlen in (("index.html", 2000), ("modules/ansys/fluent.html", 1500),
                         ("products/kicad.html", 1500)):
        ch.nav(f"{a.base}/{page}")
        v = ch.eval(JS)
        v["minlen"] = minlen
        v["ok"] = v["textLen"] >= minlen and v["links"] >= 20 and bool(v["h1"])
        res[page] = v
        print(page, v)
    ch.send("Emulation.setScriptExecutionDisabled", value=False)
    ch.close()
    ok = all(v["ok"] for k, v in res.items() if k != "with_js")
    control = res["with_js"].get("recent", 0) > 0
    summary = {"без_js_ок": ok, "контроль_недавние": control,
               "вердикт": "passed" if ok and control else "failed"}
    with open(f"{a.out}/n5.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "pages": res}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
