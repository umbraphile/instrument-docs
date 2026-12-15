"""Проверка локальных ссылок и картинок в собранном сайте."""
import glob
import os
import re
import sys
from urllib.parse import unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
PAT = re.compile(r'(?:href|src)="([^"]+)"')


def main():
    bad = []
    for page in glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True):
        base_dir = os.path.dirname(page)
        text = open(page, encoding="utf-8").read()
        for ref in PAT.findall(text):
            if ref.startswith(("http://", "https://", "data:", "#", "mailto:")): 
                continue
            if "'" in ref or "+" in ref:
                continue
            target = os.path.normpath(os.path.join(base_dir, unquote(ref.split("#")[0].split("?")[0])))
            if not os.path.exists(target):
                bad.append(f"{os.path.relpath(page, SITE)} -> {ref}")
    print(f"страниц: {len(glob.glob(os.path.join(SITE, '**', '*.html'), recursive=True))}, битых ссылок: {len(bad)}")
    for b in bad[:40]:
        print(" ", b)
    return 2 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
