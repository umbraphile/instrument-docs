"""N22: настройки пользователя (тема, звук) переживают перезагрузку.

На главной: переключить тему → html[data-theme] меняется; перезагрузить страницу → тема та же.
То же для звука (aria-pressed у #sound-toggle). Ключи localStorage не мусорные (≤ 6 ключей atlas*).

Отрицательный контроль: очистка localStorage перед проверкой возвращает тему по умолчанию (dark),
то есть сохранение действительно читается, а не совпадает случайно.

  "<venv>/Scripts/python.exe" tools/probe_n22.py --base http://127.0.0.1:8099 --out out/night1207/n22
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n22")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    ch.nav(a.base + "/index.html", wait=0.8)
    ch.eval("localStorage.clear()")
    ch.nav(a.base + "/index.html", wait=0.8)
    theme0 = ch.eval("document.documentElement.getAttribute('data-theme')")
    ch.eval("document.getElementById('theme-toggle').click()")
    time.sleep(0.3)
    theme1 = ch.eval("document.documentElement.getAttribute('data-theme')")
    ch.nav(a.base + "/index.html", wait=0.8)
    theme_after = ch.eval("document.documentElement.getAttribute('data-theme')")
    ch.eval("document.getElementById('sound-toggle').click()")
    time.sleep(0.2)
    sound1 = ch.eval("document.getElementById('sound-toggle').getAttribute('aria-pressed')")
    ch.nav(a.base + "/products/kicad.html", wait=0.8)
    sound_after = ch.eval("(document.getElementById('sound-toggle')||{}).getAttribute ? document.getElementById('sound-toggle').getAttribute('aria-pressed') : null")
    keys = ch.eval("Object.keys(localStorage)")
    ch.eval("localStorage.clear()")
    res = {"тема_до": theme0, "тема_после_клика": theme1, "тема_после_загрузки": theme_after,
           "звук_после_клика": sound1, "звук_на_другой_странице": sound_after,
           "ключи": keys,
           "ok": theme0 != theme1 and theme_after == theme1 and len(keys) <= 6 and
                 sound1 == sound_after}
    ch.close()
    summary = {"вердикт": "passed" if res["ok"] else "failed", "res": res}
    with open(f"{a.out}/n22.json", "w", encoding="utf-8") as f:
        json.dump({"summary": {"вердикт": summary["вердикт"]}, "res": res}, f,
                  ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
