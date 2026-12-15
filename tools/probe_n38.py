"""N38: все ресурсы страниц лежат на диске.

Для каждой страницы: src=, <link href>, url() в инлайн-CSS, poster= — файлы обязаны существовать
в site/. Внешние ссылки (<a href>) не проверяются — это источники, их проверяет отдельный прибор.

  python tools/probe_n38.py --out out/night1207/n38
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
SRC = re.compile(r'(?:src|poster)="([^"]+)"|<link[^>]+href="([^"]+\.(?:css|js|svg|png|ico))"')
CSSU = re.compile(r"url\(['\"]?([^'\")]+)['\"]?\)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n38")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    checked, missing = 0, []
    for f in glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True):
        rel = os.path.relpath(f, SITE).replace("\\", "/")
        html = open(f, encoding="utf-8").read()
        urls = []
        for m in SRC.finditer(html):
            urls.append(m.group(1) or m.group(2))
        for style in re.findall(r"<style[^>]*>(.*?)</style>", html, re.S):
            urls += CSSU.findall(style)
        for u in urls:
            if not u or u.startswith(("http", "data:", "#", "mailto:", "javascript:")):
                continue
            if "'" in u or "+" in u:
                continue  # склейка в JS-шаблоне, а не путь к файлу
            u = u.split("?")[0].split("#")[0]
            if not u:
                continue
            checked += 1
            p = os.path.normpath(os.path.join(os.path.dirname(f), u))
            if not os.path.exists(p):
                missing.append({"page": rel, "url": u[:80]})
    ctl = [u for u in ["nope.png"] if not os.path.exists(os.path.join(SITE, u))]
    summary = {"ресурсов_проверено": checked, "нет_на_диске": len(missing),
               "контроль_поймал": len(ctl) == 1,
               "вердикт": "passed" if not missing and len(ctl) == 1 else "failed"}
    with open(f"{a.out}/n38.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "missing": missing[:20]}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for row in missing[:8]:
        print(" ", row)
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
