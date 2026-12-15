"""Сироты: страницы, на которые никто не ссылается. Только чтение."""
import glob
import os
import posixpath
import re
import collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")

pages = set()
for p in glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True):
    pages.add(os.path.relpath(p, SITE).replace(os.sep, "/"))

links = collections.Counter()
for p in pages:
    with open(os.path.join(SITE, p), encoding="utf-8", errors="replace") as f:
        t = f.read()
    base = posixpath.dirname(p)
    for href in re.findall(r'href="([^"#?]+\.html)', t):
        href = href.split("?")[0]
        if href.startswith("http"):
            continue
        target = posixpath.normpath(posixpath.join(base, href.lstrip("/")))
        links[target] += 1

# 404 открывается сервером по несуществующему адресу, входящих ссылок у неё нет по устройству
EXEMPT = {"index.html", "404.html"}
orphans = sorted(x for x in pages if links[x] == 0 and x not in EXEMPT)
print("страниц:", len(pages))
print("без входящих ссылок:", len(orphans))
for o in orphans[:20]:
    print("  ", o)

# Код возврата — часть контракта: пока прибор всегда отдавал 0, находка «сирота» не
# отличалась от чистого дерева (мутация A12/M3: лишняя страница → код 0, ворота зелёные).
if orphans:
    print(f"вердикт: failed, сирот {len(orphans)}")
    raise SystemExit(2)
print("вердикт: passed")
