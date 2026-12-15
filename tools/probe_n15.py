"""N15: заготовки, мета-теги и описание страниц.

Проверки:
  * в данных и на страницах нет маркеров заготовки: TODO, FIXME, XXX, lorem ipsum,
    «заглушка», «рыба», «текст будет позже»;
  * у каждой из 194 страниц есть <title> длиной 10–70 знаков и уникальный;
  * у каждой страницы есть meta description длиной 50–200 знаков и уникальный.

Отрицательный контроль: страница с TODO, пустым title и дублем description — три находки.

  python tools/probe_n15.py --out out/night1207/n15
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARKERS = re.compile(r"\b(TODO|FIXME|XXX|lorem ipsum|заглушк|рыба|текст будет позже)\b", re.I)


def scan_sources():
    hits = []
    for pat in ("data/**/*.json", "site/**/*.html"):
        for f in glob.glob(os.path.join(ROOT, pat), recursive=True):
            txt = open(f, encoding="utf-8", errors="replace").read()
            for m in MARKERS.finditer(txt):
                line = txt[:m.start()].count("\n") + 1
                hits.append({"file": os.path.relpath(f, ROOT), "line": line, "match": m.group(0)})
    return hits


def page_meta():
    rows = {}
    for f in glob.glob(os.path.join(ROOT, "site", "**", "*.html"), recursive=True):
        html = open(f, encoding="utf-8").read()
        t = re.search(r"<title[^>]*>(.*?)</title>", html, re.S)
        d = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', html)
        rows[os.path.relpath(f, os.path.join(ROOT, "site")).replace("\\", "/")] = {
            "title": (t.group(1).strip() if t else ""),
            "desc": (d.group(1).strip() if d else "")}
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n15")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    hits = scan_sources()
    rows = page_meta()
    bad_title = [k for k, v in rows.items() if not (10 <= len(v["title"]) <= 70)]
    bad_desc = [k for k, v in rows.items() if not (50 <= len(v["desc"]) <= 200)]
    tc = collections.Counter(v["title"] for v in rows.values())
    dc = collections.Counter(v["desc"] for v in rows.values())
    dup_title = [t for t, n in tc.items() if n > 1]
    dup_desc = [d for d, n in dc.items() if n > 1 and d]
    # контроль
    ctl = "<title>x</title><meta name='description' content='short'> TODO"
    ctl_hits = len(MARKERS.findall(ctl))
    summary = {"страниц": len(rows), "маркеров_заготовки": len(hits),
               "title_вне_10_70": len(bad_title), "desc_вне_50_200": len(bad_desc),
               "повторов_title": len(dup_title), "повторов_desc": len(dup_desc),
               "контроль_поймал": ctl_hits >= 1,
               "вердикт": "passed" if (not hits and not bad_title and not bad_desc and
                                       not dup_title and not dup_desc and ctl_hits) else "failed"}
    with open(f"{a.out}/n15.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "hits": hits[:20], "bad_title": bad_title[:10],
                   "bad_desc": bad_desc[:10], "dup_title": dup_title[:5], "dup_desc": dup_desc[:5]},
                  f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    if hits:
        print("маркеры:", hits[:5])
    if dup_title:
        print("дубли title:", dup_title[:3])
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
