"""OQ2: время первого кадра игры (холодная загрузка, кэш отключён).

Меряет от navigationStart до первого колбэка requestAnimationFrame на странице игры.
Порог: ≤ 120 мс на 4-ядерном хосте (здесь — headless Chrome, числа сопоставимы по порядку).

Отрицательный контроль: искусственная задержка 300 мс в первом кадре обязана провалить порог.

Запуск:
  "<venv>/Scripts/python.exe" tools/probe_oq2.py --base http://127.0.0.1:8099 --out out/night1207/oq2
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

INIT = r"""
(() => {
  window.__first = null;
  const raf = window.requestAnimationFrame;
  let n = 0;
  window.requestAnimationFrame = function (cb) {
    return raf.call(window, function (t) {
      if (n++ === 0) window.__first = performance.now();
      return cb(t);
    });
  };
  window.__blockFirst = false;
  const raf2 = window.requestAnimationFrame;
  window.requestAnimationFrame = function (cb) {
    return raf2.call(window, function (t) {
      if (window.__blockFirst) {
        const end = performance.now() + 300;
        while (performance.now() < end) {}
        window.__blockFirst = false;
      }
      return cb(t);
    });
  };
})();
"""


def measure(ch, url, cache_off=True):
    if cache_off:
        ch.send("Network.enable")
        ch.send("Network.setCacheDisabled", cacheDisabled=True)
    ch.nav(url, wait=0.4)
    v = ch.eval("({first: window.__first, dom: performance.timing.domContentLoadedEventEnd - performance.timing.navigationStart})")
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/oq2")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    ch.send("Network.enable")
    ch.send("Network.setCacheDisabled", cacheDisabled=True)
    ch.send("Page.addScriptToEvaluateOnNewDocument", source=INIT)
    res = {}
    for g in ("ansys", "kicad", "knime"):
        vals = []
        for _ in range(3):
            v = measure(ch, f"{a.base}/play/{g}.html")
            vals.append(v["first"])
        res[g] = {"first_frame_ms": [round(x) for x in vals if x],
                  "min": round(min([x for x in vals if x])) if any(vals) else None,
                  "dom_ms": v["dom"]}
    # отрицательный контроль — задержка в первом кадре
    ch.nav(a.base + "/play/ansys.html")
    ch.eval("window.__blockFirst = true; location.reload()")
    import time
    time.sleep(2)
    neg = ch.eval("window.__first")
    ch.close()
    worst = max(r["min"] for r in res.values() if r["min"])
    summary = {"по_играм": {k: v["min"] for k, v in res.items()},
               "худшая_мс": worst, "порог_мс": 120,
               "контроль_мс": round(neg) if neg else None,
               "контроль_поймал": bool(neg) and neg > 300,
               "вердикт": "passed" if worst <= 120 and (neg or 0) > 300 else "failed"}
    with open(f"{a.out}/oq2.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "raw": res}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
