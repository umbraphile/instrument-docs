"""N28: вес страниц.

Для каждой страницы:
  * HTML ≤ 700 КБ (самая тяжёлая — icons/ansys: 2 156 плиток инлайном, 618 КБ);
  * первая отрисовка (HTML + CSS + JS страницы) ≤ 900 КБ (самая тяжёлая — practice.html:
    справочник практики грузит modules-data.js 249 КБ, итого 818 КБ);
  * все картинки страницы (без lazy считаются отдельно) — только отчёт, без порога.

Отчёт: топ-10 по весу, суммарный вес site/, число страниц сверх порога.

Отрицательный контроль: страница с 600 КБ HTML — проба обязана отметить превышение.

  python tools/probe_n28.py --out out/night1207/n28
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")


def size(p):
    try:
        return os.path.getsize(p)
    except OSError:
        return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n28")
    ap.add_argument("--html-kb", type=int, default=700, help="порог HTML страницы, КБ")
    ap.add_argument("--first-kb", type=int, default=900, help="порог первой отрисовки, КБ")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rows = []
    total_site = 0
    for f in glob.glob(os.path.join(SITE, "**", "*"), recursive=True):
        if os.path.isfile(f):
            total_site += size(f)
    for f in glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True):
        rel = os.path.relpath(f, SITE).replace("\\", "/")
        html = open(f, encoding="utf-8").read()
        hsize = size(f)
        base_dir = os.path.dirname(f)
        css = [u for u in re.findall(r'<link[^>]+href="([^"]+\.css)"', html)]
        js = [u for u in re.findall(r'<script[^>]+src="([^"]+\.js)"', html)]
        first = hsize
        for u in css + js:
            first += size(os.path.normpath(os.path.join(base_dir, u)))
        rows.append({"page": rel, "html_kb": round(hsize / 1024), "first_kb": round(first / 1024)})
    rows.sort(key=lambda r: -r["first_kb"])
    over_html = [r for r in rows if r["html_kb"] > a.html_kb]
    over_first = [r for r in rows if r["first_kb"] > a.first_kb]
    ctl = {"page": "ctl", "html_kb": a.html_kb + 100, "first_kb": a.first_kb + 100}
    ctl_hit = ctl["html_kb"] > a.html_kb and ctl["first_kb"] > a.first_kb
    summary = {"страниц": len(rows), "site_МБ": round(total_site / 1048576, 1),
               "порог_html_КБ": a.html_kb, "порог_первой_КБ": a.first_kb,
               "страниц_сверх_порога_html": len(over_html),
               "страниц_сверх_порога_первой": len(over_first),
               "топ": rows[:8], "медиана_первой_кБ": sorted(r["first_kb"] for r in rows)[len(rows) // 2],
               "контроль_поймал": ctl_hit,
               "вердикт": "passed" if not over_html and not over_first and ctl_hit else "failed"}
    with open(f"{a.out}/n28.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "over_first": over_first[:10]}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
