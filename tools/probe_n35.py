"""N35: интерактив на узком экране 320 px.

Главная: пикер — выбор вариантов и «Подобрать» дают карточки без горизонтального переполнения;
кнопки вариантов не меньше 28 px по высоте и 24 px по ширине.
Поиск: Ctrl+K на 320 px, ввод «Fluent» — результаты видны, оверлей не шире экрана.
Сравнение: два селекта выбираются, таблица не вылезает за экран (переполнение 0).

Отрицательный контроль: div шириной 2000 px на той же странице даёт переполнение 1800 px.

  "<venv>/Scripts/python.exe" tools/probe_n35.py --base http://127.0.0.1:8099 --out out/night1207/n35
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402


def over(ch):
    return ch.eval("document.documentElement.scrollWidth - document.documentElement.clientWidth")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n35")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    ch.send("Emulation.setDeviceMetricsOverride", width=320, height=800, deviceScaleFactor=2, mobile=True)
    res = {}

    ch.nav(a.base + "/index.html", wait=0.8)
    sizes = ch.eval("""(() => Array.from(document.querySelectorAll('.pk-opt')).slice(0, 12)
        .map(b => { const r = b.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; }))()""")
    small = [s for s in sizes if s[0] < 24 or s[1] < 28]
    ch.eval("""(() => { document.querySelectorAll('.pk-opt').forEach(b => b.click());
        const go = document.querySelector('.pk-btn.pk-go'); if (go) go.click(); return 1; })()""")
    time.sleep(0.4)
    cards = ch.eval("document.querySelectorAll('.pk-card').length")
    res["picker"] = {"кнопок": len(sizes), "мелких": small, "карточек": cards, "переполнение": over(ch),
                     "ok": cards > 0 and not small and over(ch) == 0}

    # поиск на 320
    ch.nav(a.base + "/index.html", wait=0.6)
    ch.eval("document.getElementById('search-open').click()")
    time.sleep(0.4)
    ch.eval("document.getElementById('search-input').focus()")
    ch.send("Input.insertText", text="Fluent")
    time.sleep(0.5)
    results = ch.eval("document.querySelectorAll('#search-results a').length")
    res["search"] = {"результатов": results, "переполнение": over(ch), "ok": results > 0 and over(ch) == 0}

    # сравнение на 320
    ch.nav(a.base + "/compare.html", wait=0.9)
    opts = ch.eval("(() => Array.from(document.querySelectorAll('#cmp0 option')).map(o => o.value).filter(Boolean))()")
    if len(opts) >= 2:
        for sel, val in (("#cmp0", opts[0]), ("#cmp1", opts[1])):
            ch.eval(f"""(() => {{ const s = document.querySelector('{sel}'); s.value = {json.dumps(val)};
                s.dispatchEvent(new Event('change', {{bubbles: true}})); return 1; }})()""")
            time.sleep(0.25)
    txt = ch.eval("(document.getElementById('cmp-out')||{}).textContent||''")
    res["compare"] = {"длина": len(txt), "переполнение": over(ch), "ok": len(txt) > 50 and over(ch) == 0}

    # контроль
    ch.nav(a.base + "/index.html", wait=0.6)
    ch.eval("""(() => { const d = document.createElement('div'); d.style.width = '2000px';
        d.style.height = '8px'; d.textContent = 'контроль'; document.body.appendChild(d); return 1; })()""")
    time.sleep(0.2)
    res["контроль_переполнение"] = over(ch)
    ch.eval("(() => { const d = document.body.lastElementChild; if (d) d.remove(); return 1; })()")
    caught = res["контроль_переполнение"] > 500
    ch.close()
    ok = all(res[k]["ok"] for k in ("picker", "search", "compare")) and caught
    summary = {k: res[k] for k in ("picker", "search", "compare", "контроль_переполнение")}
    summary.update({"контроль_поймал": caught, "вердикт": "passed" if ok else "failed"})
    with open(f"{a.out}/n35.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
