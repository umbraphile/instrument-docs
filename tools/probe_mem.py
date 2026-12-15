"""Память игры: много выборок, линейный тренд и минимумы по третям.

Один критерий «сдвиг середины» шумит на пиле сборщика мусора: два прогона одной и той же
страницы дали 2.72 % и 20.0 %. Здесь:
  * 3 прогона по 12 выборок за 180 с;
  * тренд по методу наименьших квадратов (в % от среднего за 180 с);
  * минимумы по третям: рост минимума — признак утечки, пила между минимумами — шум.

Запуск:
  "<venv>/Scripts/python.exe" tools/probe_mem.py --page play/knime.html --out out/night1207/mem
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

HEAP = "(() => { const m = performance.memory; return m ? m.usedJSHeapSize : null; })()"


def run_once(ch, url, seconds=180, n=12):
    ch.nav(url, wait=0.8)
    time.sleep(2)
    vals = []
    step = seconds / n
    for _ in range(n):
        time.sleep(step)
        vals.append(ch.eval(HEAP))
    return [v for v in vals if v]


def slope_pct(vals):
    n = len(vals)
    mean_t = (n - 1) / 2
    mean_v = sum(vals) / n
    num = sum((i - mean_t) * (v - mean_v) for i, v in enumerate(vals))
    den = sum((i - mean_t) ** 2 for i in range(n))
    slope = num / den if den else 0
    total = slope * (n - 1)
    return round(total / mean_v * 100, 2) if mean_v else None


def thirds(vals):
    k = len(vals) // 3
    if k < 1:
        return None
    mins = [min(vals[i * k:(i + 1) * k]) for i in range(3)]
    return {"минимумы": mins, "рост_минимума_pct": round((mins[2] - mins[0]) / mins[0] * 100, 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", default="play/knime.html")
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/mem")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--seconds", type=int, default=180)
    ap.add_argument("--samples", type=int, default=12)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    runs = []
    for i in range(a.runs):
        vals = run_once(ch, f"{a.base}/{a.page}", a.seconds, a.samples)
        r = {"run": i + 1, "vals": vals, "trend_pct": slope_pct(vals), "thirds": thirds(vals)}
        runs.append(r)
        print(json.dumps(r, ensure_ascii=False))
    ch.close()
    trends = [r["trend_pct"] for r in runs if r["trend_pct"] is not None]
    growths = [r["thirds"]["рост_минимума_pct"] for r in runs if r["thirds"]]
    summary = {"page": a.page, "прогонов": len(runs), "тренды_pct": trends,
               "рост_минимумов_pct": growths,
               "худший_тренд": max(trends) if trends else None,
               "худший_рост_минимума": max(growths) if growths else None,
               "порог_pct": 15,
               "вердикт": "passed" if trends and max(trends) <= 15 and max(growths) <= 15 else "failed"}
    with open(f"{a.out}/mem_{os.path.basename(a.page).replace('.html','')}.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "runs": runs}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
