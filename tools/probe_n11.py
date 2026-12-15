"""N11: релевантность поиска — каждый модуль находится по своему названию.

Для всех 145 модулей: ввести название в поиск (Ctrl+K), проверить, что страница этого модуля
входит в первые 5 результатов. Порог: ≥ 95 % модулей (допускаем совпадения имён-омонимов).

Отрицательный контроль: запрос «zzqxjk» — 0 результатов и текст «Ничего не найдено».

  "<venv>/Scripts/python.exe" tools/probe_n11.py --base http://127.0.0.1:8099 --out out/night1207/n11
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


def all_modules():
    out = []
    for p in ("ansys", "kicad", "knime"):
        for f in glob.glob(os.path.join(ROOT, "data", p, "*.json")):
            d = json.load(open(f, encoding="utf-8"))
            for m in d.get("modules", []):
                out.append((p, m["id"], m["title"]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n11")
    ap.add_argument("--limit", type=int, default=0, help="0 — все модули")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    mods = all_modules()
    if a.limit:
        mods = mods[:a.limit]
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    rows = []
    for product, mid, title in mods:
        ch.nav(a.base + "/index.html", wait=0.25)
        ch.send("Input.dispatchKeyEvent", type="rawKeyDown", windowsVirtualKeyCode=75, key="k", code="k", modifiers=2)
        ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=75, key="k", code="k", modifiers=2)
        time.sleep(0.15)
        ch.eval("(() => { const i = document.querySelector('#search-input'); if (i) { i.focus(); i.value=''; } return 1; })()")
        ch.send("Input.insertText", text=title)
        time.sleep(0.35)
        links = ch.eval("""(() => Array.from(document.querySelectorAll('#search-results a, .search-results a'))
            .slice(0, 5).map(x => x.getAttribute('href') || ''))()""")
        want = f"{product}/{mid}"
        hit = any(want in (h or "") for h in links)
        rows.append({"module": want, "title": title, "hit_top5": hit, "links": links[:5]})
    # контроль
    ch.nav(a.base + "/index.html", wait=0.3)
    ch.send("Input.dispatchKeyEvent", type="rawKeyDown", windowsVirtualKeyCode=75, key="k", code="k", modifiers=2)
    ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=75, key="k", code="k", modifiers=2)
    time.sleep(0.2)
    ch.eval("document.querySelector('#search-input').focus()")
    ch.send("Input.insertText", text="zzqxjk")
    time.sleep(0.4)
    neg = ch.eval("(() => ({n: document.querySelectorAll('#search-results a').length, t: (document.querySelector('#search-results')||{}).textContent||''}))()")
    ch.close()
    ok_n = sum(1 for r in rows if r["hit_top5"])
    pct = round(ok_n * 100.0 / len(rows), 1) if rows else 0
    summary = {"модулей": len(rows), "найдено_в_топ5": ok_n, "процент": pct, "порог": 95,
               "контроль": {"результатов": neg["n"], "текст": neg["t"].strip()[:40]},
               "контроль_поймал": neg["n"] == 0,
               "вердикт": "passed" if pct >= 95 and neg["n"] == 0 else "failed"}
    with open(f"{a.out}/n11.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "misses": [r for r in rows if not r["hit_top5"]][:20],
                   "rows": rows}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("промахи:", [r["module"] for r in rows if not r["hit_top5"]][:10])
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
