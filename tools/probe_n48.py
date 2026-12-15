"""N48: ссылка «Перейти к содержанию» работает.

На модуле, главной и странице иконок:
  * первый Tab ставит фокус на ссылку `.skip` (она видима при фокусе);
  * Enter переводит адрес на `#main` и фокус/скролл оказываются в основном содержимом;
  * до основного содержимого без ссылки пришлось бы нажимать Tab десятки раз (измеряется число
    ссылок перед `<main>`).

Отрицательный контроль: на странице без ссылки (игра) первый Tab попадает не в `.skip`.

  "<venv>/Scripts/python.exe" tools/probe_n48.py --base http://127.0.0.1:8099 --out out/night1207/n48
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

PAGES = [("module", "/modules/ansys/fluent.html"), ("index", "/index.html"),
         ("icons", "/icons/kicad.html")]


def tab(ch, n=1):
    for _ in range(n):
        ch.send("Input.dispatchKeyEvent", type="rawKeyDown", windowsVirtualKeyCode=9, key="Tab", code="Tab")
        ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=9, key="Tab", code="Tab")
        time.sleep(0.08)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n48")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    res = {}
    for name, url in PAGES:
        ch.nav(a.base + url, wait=0.8)
        before = ch.eval("document.querySelectorAll('a[href]').length")
        tab(ch)
        first = ch.eval("(() => { const a = document.activeElement; return {tag: a.tagName, cls: a.className, text: (a.textContent||'').trim().slice(0,40)}; })()")
        visible = ch.eval("(() => { const s = document.querySelector('.skip'); if (!s) return null; const r = s.getBoundingClientRect(); return r.left >= 0 && r.width > 0; })()")
        ch.send("Input.dispatchKeyEvent", type="rawKeyDown", windowsVirtualKeyCode=13, key="Enter", code="Enter", text="\r")
        ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=13, key="Enter", code="Enter")
        time.sleep(0.5)
        hash_ok = ch.eval("location.hash") == "#main"
        in_main = ch.eval("(() => { const a = document.activeElement; const m = document.getElementById('main'); return !!(m && (a === m || m.contains(a))); })()")
        res[name] = {"ссылок_на_странице": before, "первый_Tab": first, "ссылка_видима": visible,
                     "hash": ch.eval("location.hash"), "фокус_в_main": in_main,
                     "ok": first["cls"] == "skip" and visible and hash_ok and in_main}
    # контроль: игра без ссылки
    ch.nav(a.base + "/play/kicad.html", wait=0.8)
    tab(ch)
    ctl = ch.eval("document.activeElement.className || document.activeElement.tagName")
    ch.close()
    ctl_ok = ctl != "skip"
    ok = all(v["ok"] for v in res.values()) and ctl_ok
    summary = {"страницы": res, "контроль_первый_фокус": ctl, "контроль_поймал": ctl_ok,
               "вердикт": "passed" if ok else "failed"}
    with open(f"{a.out}/n48.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
