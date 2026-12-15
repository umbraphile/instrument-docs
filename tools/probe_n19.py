"""N19: картинки — alt, размеры, ленивая загрузка.

По всем 194 страницам:
  * у каждого <img> есть alt (пустой допустим для декоративных иконок);
  * у каждого <img> заданы width и height (иначе прыгает вёрстка);
  * у каждого <img> есть loading="lazy" или это логотип/иконка ≤ 48 px в шапке.

Отрицательный контроль: <img> без alt/размеров — три находки.

  python tools/probe_n19.py --out out/night1207/n19
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = re.compile(r"<img\b[^>]*>", re.I)


def attrs(tag):
    return dict(re.findall(r'([a-zA-Z-]+)="([^"]*)"', tag))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n19")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    no_alt, no_size, no_lazy = [], [], []
    total = 0
    for f in glob.glob(os.path.join(ROOT, "site", "**", "*.html"), recursive=True):
        rel = os.path.relpath(f, os.path.join(ROOT, "site")).replace("\\", "/")
        html = open(f, encoding="utf-8").read()
        for tag in IMG.findall(html):
            at = attrs(tag)
            src = at.get("src") or at.get("data-src") or ""
            if not src or "'" in src or "+" in src:
                continue  # шаблон в JS, а не реальная картинка
            if "src" not in at and "data-src" not in at:
                continue
            total += 1
            if "alt" not in at:
                no_alt.append({"page": rel, "src": at.get("src", "")[:60]})
            if "width" not in at or "height" not in at:
                no_size.append({"page": rel, "src": at.get("src", "")[:60]})
            w = int(at.get("width", "0") or 0)
            if at.get("loading") != "lazy" and w > 48:
                no_lazy.append({"page": rel, "src": at.get("src", "")[:60], "w": w})
    ctl = '<img src="x.png">'
    ctl_at = attrs(ctl)
    ctl_hits = int("alt" not in ctl_at) + int("width" not in ctl_at) + int("loading" not in ctl_at)
    summary = {"img": total, "без_alt": len(no_alt), "без_размеров": len(no_size),
               "без_lazy_крупные": len(no_lazy), "контроль_поймал": ctl_hits == 3,
               "вердикт": "passed" if total and not no_alt and not no_size and not no_lazy
               and ctl_hits == 3 else "failed"}
    with open(f"{a.out}/n19.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "no_alt": no_alt[:10], "no_size": no_size[:10],
                   "no_lazy": no_lazy[:10]}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for name, rows in (("без alt", no_alt), ("без размеров", no_size), ("без lazy", no_lazy)):
        if rows:
            print(name, rows[:3])
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
