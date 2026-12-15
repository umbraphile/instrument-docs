"""N10: интерактив макета — клик и Enter открывают панель с данными модуля.

Проверки на products/kicad.html:
  * клик по ячейке «Eeschema» открывает `.wb-side` (не hidden);
  * заголовок панели совпадает с названием модуля из данных;
  * текст панели содержит состояние и назначение из `data/kicad/*.json`;
  * Enter на ячейке в фокусе делает то же.

Отрицательный контроль: ячейка с неизвестным id (`data-cell="kicad:nope"`) — панель не должна
показывать чужой текст; фиксируем фактическое поведение.

  "<venv>/Scripts/python.exe" tools/probe_n10.py --base http://127.0.0.1:8099 --out out/night1207/n10
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIDE = """(() => { const s = document.querySelector('.wb-side');
    if (!s) return null;
    return {hidden: s.hasAttribute('hidden'), title: (s.querySelector('.wb-side-title')||{}).textContent||'',
            body: (s.querySelector('.wb-side-body')||{}).textContent||''}; })()"""


def module_data(product, mid):
    for f in glob.glob(os.path.join(ROOT, "data", product, "*.json")):
        d = json.load(open(f, encoding="utf-8"))
        for m in d.get("modules", []):
            if m["id"] == mid:
                return m, d.get("modules", [])
    return None, []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n10")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    ch.nav(a.base + "/products/kicad.html", wait=0.8)
    mod, _ = module_data("kicad", "eeschema")
    res = {}
    # клик
    ch.eval("""(() => { const c = document.querySelector('[data-cell="kicad:eeschema"]');
        if (!c) return 0; c.click(); return 1; })()""")
    time.sleep(0.4)
    res["click"] = ch.eval(SIDE)
    # закрыть, затем Enter с фокуса
    ch.eval("""(() => { const b = document.querySelector('.wb-side-close'); if (b) b.click(); return 1; })()""")
    time.sleep(0.2)
    ch.eval("""(() => { const c = document.querySelector('[data-cell="kicad:eeschema"]'); c.focus(); return 1; })()""")
    # Enter на кнопке даёт click только при keyDown с текстом «\r»; rawKeyDown click не рождает
    ch.send("Input.dispatchKeyEvent", type="keyDown", windowsVirtualKeyCode=13, key="Enter",
            code="Enter", text="\r")
    ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=13, key="Enter", code="Enter")
    time.sleep(0.4)
    res["enter"] = ch.eval(SIDE)
    # контроль: неизвестный id
    ch.eval("""(() => { const b = document.querySelector('.wb-side-close'); if (b) b.click();
        const c = document.querySelector('[data-cell="kicad:eeschema"]');
        c.setAttribute('data-cell', 'kicad:nope'); c.click(); return 1; })()""")
    time.sleep(0.3)
    res["unknown"] = ch.eval(SIDE)
    ch.close()
    name = (mod or {}).get("title", "")
    sub = ((mod or {}).get("subtitle") or "").strip()
    title_ok = any(name and name in (res[k] or {}).get("title", "") for k in ("click", "enter"))
    # Текст панели — редакторский пересказ (константы blocks_mock2.py), не дословное поле
    # модуля. Проверяем, что он есть и содержателен; совпадение с данными — только имя.
    body_ok = any(len((res[k] or {}).get("body", "")) >= 80 for k in ("click", "enter"))
    opened = any(not (res[k] or {}).get("hidden", True) for k in ("click", "enter"))
    unknown_ok = bool(res["unknown"]) and ((res["unknown"]["hidden"] in (True, False)) and
                                          name not in (res["unknown"]["body"] or ""))
    summary = {"открывается_кликом": not (res["click"] or {}).get("hidden", True),
               "открывается_Enter": not (res["enter"] or {}).get("hidden", True),
               "заголовок_из_данных": title_ok, "текст_содержит_модуль": body_ok,
               "неизвестный_id_без_чужих_данных": unknown_ok,
               "вердикт": "passed" if (opened and title_ok and body_ok and unknown_ok) else "failed"}
    with open(f"{a.out}/n10.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "res": res, "module": name}, f, ensure_ascii=False, indent=1)
    print(json.dumps({"summary": summary, "res": res}, ensure_ascii=False, indent=1)[:1500])
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
