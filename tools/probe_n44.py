"""N44: внешние источники живы (119 уникальных URL из данных модулей).

Каждый URL проверяется HTTP-запросом с таймаутом 12 с и User-Agent браузера.
Классы: ok (200–399), blocked (401/403/429 — сайт закрыл бота, не значит мёртв),
fail (404/410/5xx), error (сеть/таймаут).

Порог приёмки: fail 0; blocked и error перечисляются отдельно, их доля ≤ 15 %.

Отчёт: out/night1207/n44/links.json — URL, код, класс, время.

  python tools/probe_n44.py --out out/night1207/n44
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")


def check(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            return r.status, round(time.time() - t0, 1)
    except urllib.error.HTTPError as e:
        return e.code, round(time.time() - t0, 1)
    except Exception as e:  # noqa: BLE001 — сеть, таймаут, SSL
        return f"{type(e).__name__}", round(time.time() - t0, 1)


def cls(code):
    if isinstance(code, int) and 200 <= code < 400:
        return "ok"
    if code in (401, 403, 429):
        return "blocked"
    if isinstance(code, int):
        return "fail"
    return "error"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n44")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    urls = set()
    for f in glob.glob(os.path.join(ROOT, "data", "*", "*.json")):
        d = json.load(open(f, encoding="utf-8"))
        for m in d.get("modules", []):
            for l in m.get("links", []) or []:
                if isinstance(l, dict) and l.get("url"):
                    urls.add(l["url"])
    rows = []
    for i, u in enumerate(sorted(urls), 1):
        code, sec = check(u)
        rows.append({"url": u, "код": code, "класс": cls(code), "секунд": sec})
        if i % 25 == 0:
            print(f"{i}/{len(urls)}", flush=True)
    by = {}
    for r in rows:
        by[r["класс"]] = by.get(r["класс"], 0) + 1
    fails = [r for r in rows if r["класс"] == "fail"]
    weak = [r for r in rows if r["класс"] in ("blocked", "error")]
    summary = {"url": len(rows), "по_классам": by, "мёртвых": len(fails),
               "слабых_доля": round(len(weak) * 100.0 / max(1, len(rows)), 1),
               "вердикт": "passed" if not fails and len(weak) * 100.0 / max(1, len(rows)) <= 15
               else "failed"}
    with open(f"{a.out}/links.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "rows": rows}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for r in fails[:10]:
        print("  мёртв:", r["код"], r["url"][:90])
    for r in weak[:6]:
        print("  слабый:", r["код"], r["url"][:90])
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
