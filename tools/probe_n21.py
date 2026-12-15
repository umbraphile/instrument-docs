"""N21: сравнение модулей и фильтр иконок работают.

compare.html: два выбранных модуля дают таблицу различий (#cmp-out), смена второго модуля
меняет текст, пустой третий селект не ломает вывод.
icons/*.html: поиск «bga» сокращает число плиток, очистка возвращает исходное.

Отрицательный контроль: запрос «zzqxjk» в фильтре иконок даёт 0 плиток (фильтр не пропускает всё).

  "<venv>/Scripts/python.exe" tools/probe_n21.py --base http://127.0.0.1:8099 --out out/night1207/n21
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402


def set_sel(ch, sel, value):
    ch.eval(f"""(() => {{ const s = document.querySelector('{sel}'); if (!s) return 0;
        s.value = {json.dumps(value)};
        s.dispatchEvent(new Event('change', {{bubbles: true}})); return 1; }})()""")
    time.sleep(0.25)


def type_into(ch, sel, text):
    ch.eval(f"""(() => {{ const i = document.querySelector('{sel}'); if (!i) return 0;
        i.focus(); i.value = ''; i.dispatchEvent(new Event('input', {{bubbles: true}})); return 1; }})()""")
    time.sleep(0.1)
    ch.send("Input.insertText", text=text)
    time.sleep(0.4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n21")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    res = {}

    ch.nav(a.base + "/compare.html", wait=1.0)
    opts = ch.eval("(() => Array.from(document.querySelectorAll('#cmp0 option')).map(o => o.value).filter(Boolean))()")
    if len(opts) >= 3:
        set_sel(ch, "#cmp0", opts[0])
        set_sel(ch, "#cmp1", opts[1])
        t1 = ch.eval("(document.getElementById('cmp-out')||{}).textContent || ''")
        set_sel(ch, "#cmp1", opts[2])
        t2 = ch.eval("(document.getElementById('cmp-out')||{}).textContent || ''")
        set_sel(ch, "#cmp2", "")
        t3 = ch.eval("(document.getElementById('cmp-out')||{}).textContent || ''")
        res["compare"] = {"опций": len(opts), "длина_1": len(t1), "длина_2": len(t2),
                          "длина_без_третьего": len(t3),
                          "различаются": t1 != t2,
                          "ok": len(t1) > 50 and t1 != t2 and len(t3) > 50}
    else:
        res["compare"] = {"опций": len(opts), "ok": False}

    ch.nav(a.base + "/icons/ansys.html", wait=1.0)
    VIS = "(() => Array.from(document.querySelectorAll('#icon-grid .ic')).filter(f => f.style.display !== 'none').length)()"
    tiles_all = ch.eval(VIS)
    type_into(ch, "#ic-search", "bga")
    tiles_bga = ch.eval(VIS)
    cnt_bga = ch.eval("(document.getElementById('ic-count')||{}).textContent||''")
    type_into(ch, "#ic-search", "zzqxjk")
    tiles_none = ch.eval(VIS)
    type_into(ch, "#ic-search", "")
    tiles_reset = ch.eval(VIS)
    res["icons"] = {"плиток_всего": tiles_all, "по_«bga»": tiles_bga, "подпись": cnt_bga[:40],
                    "мусор": tiles_none,
                    "после_сброса": tiles_reset,
                    "ok": tiles_all > 100 and 0 < tiles_bga < tiles_all and tiles_none == 0
                    and tiles_reset == tiles_all}
    ch.close()
    ok = all(v["ok"] for v in res.values())
    summary = {k: v["ok"] for k, v in res.items()}
    summary["вердикт"] = "passed" if ok else "failed"
    with open(f"{a.out}/n21.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "res": res}, f, ensure_ascii=False, indent=1)
    print(json.dumps({"summary": summary, "res": res}, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
