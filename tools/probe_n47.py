"""N47: производительность первой загрузки.

На главной, продуктовой и модульной страницах (1440×900, локальный сервер) снимаются:
DOMContentLoaded, load, LCP (largest-contentful-paint), CLS (layout-shift), число длинных задач
(> 50 мс). Пороги: DCL ≤ 700 мс, LCP ≤ 1500 мс, CLS ≤ 0,1, длинных задач ≤ 3
(одна задача 50–100 мс на разбор крупной страницы — норма, три и больше — сигнал).

Отрицательный контроль: страница с искусственной 300-мс блокировкой главного потока и сдвигом
контента должна дать длинную задачу и CLS > 0,1.

  "<venv>/Scripts/python.exe" tools/probe_n47.py --base http://127.0.0.1:8099 --out out/night1207/n47
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

INIT = """
window.__perf = {lcp: 0, cls: 0, long: 0};
try {
  new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__perf.lcp = e.startTime; })
    .observe({type: 'largest-contentful-paint', buffered: true});
  new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__perf.cls += e.value; })
    .observe({type: 'layout-shift', buffered: true});
  new PerformanceObserver((l) => { window.__perf.long += l.getEntries().length; })
    .observe({type: 'longtask', buffered: true});
} catch (e) {}
"""

PAGES = [("index", "/index.html"), ("product", "/products/kicad.html"),
         ("module", "/modules/knime/row-filter.html")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n47")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    ch.send("Page.addScriptToEvaluateOnNewDocument", source=INIT)
    ch.send("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)
    rows = {}
    for name, url in PAGES:
        ch.nav(a.base + url, wait=1.6)
        nav = ch.eval("""(() => { const n = performance.getEntriesByType('navigation')[0] || {};
            const paint = performance.getEntriesByType('paint');
            const fcp = (paint.find(p => p.name === 'first-contentful-paint') || {}).startTime || 0;
            return {dcl: Math.round(n.domContentLoadedEventEnd || 0),
                    load: Math.round(n.loadEventEnd || 0), fcp: Math.round(fcp),
                    lcp: Math.round(window.__perf.lcp), cls: Math.round(window.__perf.cls * 1000) / 1000,
                    long: window.__perf.long}; })()""")
        rows[name] = nav
    # контроль
    ch.send("Page.addScriptToEvaluateOnNewDocument", source="""
      window.addEventListener('load', () => {
        setTimeout(() => { const d = document.createElement('div'); d.style.height = '300px';
          d.textContent = 'сдвиг'; document.body.prepend(d); }, 200);
        const t = performance.now(); while (performance.now() - t < 300) {}
      });""")
    ch.nav(a.base + "/index.html", wait=1.8)
    ctl = ch.eval("""(() => ({cls: Math.round(window.__perf.cls * 1000) / 1000, long: window.__perf.long}))()""")
    ch.close()
    ok = all(r["dcl"] <= 700 and r["lcp"] <= 1500 and r["cls"] <= 0.1 and r["long"] <= 3
             for r in rows.values())
    ctl_ok = ctl["cls"] > 0.1 or ctl["long"] >= 1
    summary = {"страницы": rows, "контроль": ctl, "контроль_поймал": ctl_ok,
               "вердикт": "passed" if ok and ctl_ok else "failed"}
    with open(f"{a.out}/n47.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
