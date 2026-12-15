# -*- coding: utf-8 -*-
"""Приёмка «где я»: крошки только в <header class="topbar">, ровно один nav.

Проверяет каждый site/**/*.html:
  * страница с шапкой  -> ровно один <nav class="crumbs"> и он внутри header;
  * страница без шапки (play/*.html, 404.html) -> ни одного nav.crumbs.

Код возврата 1, если есть нарушения. Печать — по одной строке на нарушение.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")

HEADER_RE = re.compile(r"<header class=\"topbar\">(.*?)</header>", re.S)
CRUMB_RE = re.compile(r"<nav class=\"crumbs\"", re.I)


def main():
    files = sorted(glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True))
    with_header = 0
    ok = 0
    bad = []
    for path in files:
        rel = os.path.relpath(path, SITE).replace("\\", "/")
        html = open(path, encoding="utf-8").read()
        header = HEADER_RE.search(html)
        total = len(CRUMB_RE.findall(html))
        if not header:
            if total:
                bad.append(f"{rel}: нет шапки, но крошек {total}")
            continue
        with_header += 1
        inside = len(CRUMB_RE.findall(header.group(1)))
        if total != 1 or inside != 1:
            bad.append(f"{rel}: всего {total}, внутри шапки {inside}")
        else:
            ok += 1
    print(f"страниц: {len(files)}; с шапкой: {with_header}; крошки в шапке: {ok}/{with_header}")
    for line in bad:
        print("НАРУШЕНИЕ:", line)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
