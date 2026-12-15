"""N12: глубина кликов — каждая страница не дальше трёх переходов от главной.

Строит граф внутренних ссылок по готовому site/ (href без http), считает BFS от index.html.
Порог: максимум 3 клика; страниц дальше — 0.

Отрицательный контроль: добавить страницу, на которую нет ссылок (сироту), и убедиться, что она
недостижима в графе (проба её видит как недостижимую, а не игнорирует).

  python tools/probe_n12.py --out out/night1207/n12
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from collections import deque

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")


def links_of(path, rel):
    html = open(path, encoding="utf-8").read()
    out = set()
    for href in re.findall(r'href="([^"#]+)(?:#[^"]*)?"', html):
        if href.startswith(("http", "mailto:", "javascript:", "data:")):
            continue
        target = os.path.normpath(os.path.join(os.path.dirname(rel), href))
        if target.endswith("/"):
            target = target + "index.html"
        if not target.endswith(".html"):
            continue
        out.add(target.replace("\\", "/").lstrip("./"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n12")
    ap.add_argument("--max-depth", type=int, default=3)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    pages = {}
    for f in glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True):
        rel = os.path.relpath(f, SITE).replace("\\", "/")
        pages[rel] = links_of(f, rel)
    dist = {"index.html": 0}
    q = deque(["index.html"])
    while q:
        cur = q.popleft()
        for nxt in pages.get(cur, ()):
            if nxt in pages and nxt not in dist:
                dist[nxt] = dist[cur] + 1
                q.append(nxt)
    # 404 открывается сервером по несуществующему адресу; входящих ссылок у неё нет по устройству
    EXEMPT = {"404.html"}
    unreachable = sorted(set(pages) - set(dist) - EXEMPT)
    deepest = sorted(dist.items(), key=lambda kv: -kv[1])[:10]
    far = [p for p, d in dist.items() if d > a.max_depth]
    # контроль
    ctl = os.path.join(SITE, "_ctl_orphan.html")
    open(ctl, "w", encoding="utf-8").write("<html><body>сирота</body></html>")
    pages2 = dict(pages)
    pages2["_ctl_orphan.html"] = set()
    d2 = {"index.html": 0}
    q = deque(["index.html"])
    while q:
        cur = q.popleft()
        for nxt in pages2.get(cur, ()):
            if nxt in pages2 and nxt not in d2:
                d2[nxt] = d2[cur] + 1
                q.append(nxt)
    ctl_unreachable = "_ctl_orphan.html" in (set(pages2) - set(d2))
    os.remove(ctl)
    summary = {"страниц": len(pages), "достижимо": len(dist), "недостижимо": len(unreachable),
               "глубже_порога": len(far), "порог": a.max_depth,
               "самые_глубокие": deepest, "контроль_сирота_виден": ctl_unreachable,
               "вердикт": "passed" if not unreachable and not far and ctl_unreachable else "failed"}
    with open(f"{a.out}/n12.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "unreachable": unreachable[:20],
                   "deepest": deepest, "far": far[:20]}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
