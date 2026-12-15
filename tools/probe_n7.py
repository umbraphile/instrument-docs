"""N7: вес страницы и число запросов (CDP Network).

Считает по каждому ресурсу encodedDataLength, сумму, число запросов, топ-5 тяжёлых.
Порог для атласа: ≤ 3 МБ и ≤ 80 запросов на страницу (статика без внешних CDN).

Отрицательный контроль: страница с подложенным файлом 4 МБ — проба обязана показать превышение.

  "<venv>/Scripts/python.exe" tools/probe_n7.py --base http://127.0.0.1:8099 --out out/night1207/n7
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402


def measure(ch, url):
    ch.send("Network.enable")
    ch.send("Network.clearBrowserCache")
    ch.send("Network.setCacheDisabled", cacheDisabled=True)
    stats = {"bytes": 0, "n": 0, "items": []}
    # собираем сетевые события через трассировку: Runtime не даёт, поэтому считаем по
    # Performance.getMetrics + размер файлов через XHR-список ресурсов страницы
    ch.nav(url, wait=1.2)
    res = ch.eval("""(() => {
        const list = performance.getEntriesByType('resource').map(e => ({
            name: e.name.split('/').slice(-2).join('/'), type: e.initiatorType,
            transfer: Math.round(e.transferSize || e.encodedBodySize || 0),
            decoded: Math.round(e.decodedBodySize || 0)}));
        const doc = performance.getEntriesByType('navigation')[0];
        const html = doc ? Math.round(doc.transferSize || doc.encodedBodySize || 0) : 0;
        return {resource: list, htmlBytes: html, count: list.length};
    })()""")
    total = res["htmlBytes"] + sum(i["transfer"] for i in res["resource"])
    items = sorted(res["resource"], key=lambda i: -i["transfer"])[:5]
    return {"bytes": total, "requests": res["count"] + 1, "top": items,
            "html": res["htmlBytes"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n7")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    pages = ["index.html", "products/ansys.html", "modules/ansys/fluent.html",
             "modules/kicad/eeschema.html", "modules/knime/csv-reader.html", "play/ansys.html"]
    res = {}
    for p in pages:
        m = measure(ch, f"{a.base}/{p}")
        res[p] = m
        print(f"{p:34s} {m['bytes'] / 1024:8.0f} КБ  запросов {m['requests']:3d}  "
              f"топ: {m['top'][0]['name'] if m['top'] else '-'} "
              f"{m['top'][0]['transfer'] // 1024 if m['top'] else 0} КБ")
    # отрицательный контроль: страница с 4 МБ вложенного текста
    big = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "_mut_big.html")
    big = os.path.abspath(big)
    with open(big, "w", encoding="utf-8") as f:
        f.write("<html><body><p>" + ("контроль " * 450000) + "</p></body></html>")
    ctl = measure(ch, a.base + "/_mut_big.html")
    os.remove(big)
    ch.close()
    control = ctl["bytes"] / 1024 > 3072
    res["_control"] = ctl
    worst_kb = max(v["bytes"] for k, v in res.items() if not k.startswith("_")) / 1024
    worst_req = max(v["requests"] for k, v in res.items() if not k.startswith("_"))
    summary = {"страниц": len(res), "худший_вес_кб": round(worst_kb),
               "худшее_число_запросов": worst_req, "порог_кб": 3072, "порог_запросов": 80,
               "контроль_кб": round(ctl["bytes"] / 1024), "контроль_поймал": control,
               "вердикт": "passed" if worst_kb <= 3072 and worst_req <= 80 and control else "failed"}
    with open(f"{a.out}/n7.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "pages": res}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
