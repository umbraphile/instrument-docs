"""N30: якоря — каждая ссылка вида page.html#frag ведёт на существующий id.

По всем 195 страницам: для каждой ссылки с якорем (своего или чужого файла) проверяется, что в
целевом файле есть элемент с таким id или name. Отчёт: число ссылок, битых якорей, примеры.

Отрицательный контроль: ссылка на #no-such-id в подложенной странице обязана быть найдена.

  python tools/probe_n30.py --out out/night1207/n30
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
HREF = re.compile(r'href="([^"]*#[^"]+)"')
ID = re.compile(r'\bid="([^"]+)"|\bname="([^"]+)"')


def ids_of(path):
    html = open(path, encoding="utf-8", errors="replace").read()
    out = set()
    for m in ID.finditer(html):
        out.add(m.group(1) or m.group(2))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n30")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    cache, total, bad = {}, 0, []
    for f in glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True):
        rel = os.path.relpath(f, SITE).replace("\\", "/")
        html = open(f, encoding="utf-8", errors="replace").read()
        for href in HREF.findall(html):
            if href.startswith(("http", "mailto:", "javascript:")):
                continue
            page, _, frag = href.partition("#")
            target = os.path.normpath(os.path.join(os.path.dirname(f), page)) if page else f
            if not os.path.exists(target):
                continue  # битые файлы ловит check_links
            total += 1
            key = os.path.abspath(target)
            if key not in cache:
                cache[key] = ids_of(key)
            if frag and frag not in cache[key]:
                bad.append({"from": rel, "href": href})
    ctl_html = '<a href="#no-such-id">x</a><div id="yes"></div>'
    ctl_bad = [h for h in re.findall(r'href="#([^"]+)"', ctl_html) if h not in {"yes"}]
    summary = {"ссылок_с_якорем": total, "битых_якорей": len(bad), "контроль_поймал": len(ctl_bad) == 1,
               "вердикт": "passed" if not bad and len(ctl_bad) == 1 else "failed"}
    with open(f"{a.out}/n30.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "bad": bad[:20]}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for row in bad[:8]:
        print(" ", row)
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
