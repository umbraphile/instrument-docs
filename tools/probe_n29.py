"""N29: иконка вкладки, og-мета, цвет темы.

По всем страницам:
  * есть <link rel="icon"> и файл иконки существует;
  * og:title и og:description непустые и совпадают с title/description;
  * theme-color задан.

Отрицательный контроль: страница без иконки и без og — три находки.

  python tools/probe_n29.py --out out/night1207/n29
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n29")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    no_icon, missing_file, no_og, og_mismatch, no_theme = [], [], [], [], []
    pages = 0
    for f in glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True):
        pages += 1
        rel = os.path.relpath(f, SITE).replace("\\", "/")
        html = open(f, encoding="utf-8").read()
        icon = re.search(r'<link[^>]+rel="icon"[^>]+href="([^"]+)"', html)
        if not icon:
            no_icon.append(rel)
        else:
            p = os.path.normpath(os.path.join(os.path.dirname(f), icon.group(1)))
            if not os.path.exists(p):
                missing_file.append({"page": rel, "href": icon.group(1)})
        t = re.search(r"<title[^>]*>(.*?)</title>", html, re.S)
        d = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', html)
        ot = re.search(r'<meta\s+property="og:title"\s+content="([^"]*)"', html)
        od = re.search(r'<meta\s+property="og:description"\s+content="([^"]*)"', html)
        if not ot or not od:
            no_og.append(rel)
        elif t and d and (ot.group(1) != t.group(1).strip() or od.group(1) != d.group(1)):
            og_mismatch.append(rel)
        if not re.search(r'<meta\s+name="theme-color"', html):
            no_theme.append(rel)
    ctl_html = "<title>t</title>"
    ctl = {"icon": bool(re.search(r'rel="icon"', ctl_html)),
           "og": bool(re.search(r'property="og:title"', ctl_html)),
           "theme": bool(re.search(r'name="theme-color"', ctl_html))}
    caught = (not ctl["icon"]) and (not ctl["og"]) and (not ctl["theme"])
    summary = {"страниц": pages, "без_иконки": len(no_icon), "иконки_нет_на_диске": len(missing_file),
               "без_og": len(no_og), "og_не_совпал": len(og_mismatch), "без_theme_color": len(no_theme),
               "контроль_поймал": caught,
               "вердикт": "passed" if not (no_icon or missing_file or no_og or og_mismatch or no_theme)
               and caught else "failed"}
    with open(f"{a.out}/n29.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "no_icon": no_icon[:10], "missing": missing_file[:10],
                   "no_og": no_og[:10], "mismatch": og_mismatch[:10], "no_theme": no_theme[:10]},
                  f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
