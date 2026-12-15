"""N25: атлас самодостаточен — ни одного внешнего ресурса.

По всем 194 страницам и CSS/JS: src=, href= на .css/.js/.png/.jpg/.webp/@font-face url(...)
не должны вести на http(s). Внешние ссылки допустимы только как <a href> (источники), не как
ресурсы страницы.

Отрицательный контроль: подложенный <script src="https://cdn.example/x.js"> обязан быть найден.

  python tools/probe_n25.py --out out/night1207/n25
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
# ресурсы страницы: src="…" и <link href="…">; обычные <a href> — ссылки на источники, не ресурсы
RES = re.compile(r'(?:src="(https?://[^"]+)"|<link[^>]+href="(https?://[^"]+)")', re.I)
CSSURL = re.compile(r"url\(\s*['\"]?(https?://[^)'\"]+)", re.I)


def scan_text(text):
    out = []
    for m in RES.finditer(text):
        out.append(m.group(1) or m.group(2))
    return out + [m.group(1) for m in CSSURL.finditer(text)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n25")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    hits = []
    pages = 0
    for pat in ("**/*.html", "assets/*.css", "assets/*.js"):
        for f in glob.glob(os.path.join(SITE, pat), recursive=True):
            pages += 1
            text = open(f, encoding="utf-8", errors="replace").read()
            for u in scan_text(text):
                hits.append({"file": os.path.relpath(f, SITE), "url": u[:100]})
    ctl = scan_text('<script src="https://cdn.example/x.js"></script>'
                    '<style>@font-face{src:url(https://fonts.gstatic.com/a.woff2)}</style>')
    summary = {"файлов": pages, "внешних_ресурсов": len(hits), "контроль_поймал": len(ctl) == 2,
               "вердикт": "passed" if not hits and len(ctl) == 2 else "failed"}
    with open(f"{a.out}/n25.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "hits": hits[:20]}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    if hits:
        print(hits[:5])
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
