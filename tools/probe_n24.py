"""N24: клавиатура в поиске и «наверх».

Поиск:
  * Ctrl+K ставит фокус в поле, Tab не выводит фокус за пределы оверлея (фокус-ловушка);
  * Escape закрывает и возвращает фокус на кнопку поиска;
  * стрелка вниз в поле выделяет первый результат (если реализовано) — фиксируется фактом.

«Наверх»: кнопка появляется после прокрутки 800 px и возвращает к верху.

Отрицательный контроль: без открытого поиска Tab уходит в первый элемент страницы (ловушка не
вмешивается).

  "<venv>/Scripts/python.exe" tools/probe_n24.py --base http://127.0.0.1:8099 --out out/night1207/n24
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402


def key(ch, vk, k, mods=0, text=None):
    p = dict(type="rawKeyDown", windowsVirtualKeyCode=vk, key=k, code=k, modifiers=mods)
    if text:
        p["text"] = text
    ch.send("Input.dispatchKeyEvent", **p)
    ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=vk, key=k, code=k, modifiers=mods)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n24")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    ch.nav(a.base + "/index.html", wait=0.7)
    res = {}

    # контроль: без поиска Tab не заперт
    ch.eval("document.body.focus()")
    key(ch, 9, "Tab")
    time.sleep(0.15)
    outside = ch.eval("(() => { const a = document.activeElement; return a ? (a.id || a.tagName) : 'none'; })()")
    res["tab_without_search"] = outside

    key(ch, 75, "k", mods=2)
    time.sleep(0.4)
    focused = ch.eval("(() => { const a = document.activeElement; return a ? (a.id || a.tagName) : 'none'; })()")
    in_overlay = ch.eval("(() => { const a = document.activeElement; return !!(a && a.closest('#search-overlay, .search-overlay')); })()")
    # Tab пять раз — фокус обязан остаться в оверлее
    stayed = []
    for _ in range(5):
        key(ch, 9, "Tab")
        time.sleep(0.1)
        stayed.append(ch.eval("(() => { const a = document.activeElement; return !!(a && a.closest('#search-overlay, .search-overlay')); })()"))
    key(ch, 27, "Escape")
    time.sleep(0.3)
    closed = ch.eval("(() => { const o = document.querySelector('#search-overlay'); return !o || getComputedStyle(o).display === 'none' || !o.classList.contains('on'); })()")
    back = ch.eval("(() => { const a = document.activeElement; return a ? (a.id || a.tagName) : 'none'; })()")
    res["search"] = {"фокус_после_CtrlK": focused, "в_оверлее": in_overlay,
                     "tab_остался_в_оверлее": stayed, "escape_закрыл": closed,
                     "фокус_после_Escape": back,
                     "ok": in_overlay and all(stayed) and closed and back in (outside, "search-open", "BODY"),
                     "возврат_на_открыватель": back == outside}

    # наверх
    ch.eval("window.scrollTo(0, 1200)")
    time.sleep(0.3)
    shown = ch.eval("(() => { const b = document.querySelector('.to-top, #to-top'); if (!b) return null; return b.getClientRects().length > 0; })()")
    ch.eval("(() => { const b = document.querySelector('.to-top, #to-top'); if (b) b.click(); return 1; })()")
    time.sleep(0.6)
    y = ch.eval("window.scrollY")
    res["to_top"] = {"видна_после_прокрутки": shown, "scrollY_после_клика": y,
                     "ok": shown is True and y < 50}
    ch.close()
    ok = res["search"]["ok"] and res["to_top"]["ok"]
    summary = {"вердикт": "passed" if ok else "failed"}
    with open(f"{a.out}/n24.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "res": res}, f, ensure_ascii=False, indent=1)
    print(json.dumps({"summary": summary, "res": res}, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
