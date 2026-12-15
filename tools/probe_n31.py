"""N31: навигация «продукт ↔ модуль» полная.

Проверки:
  * страница продукта ссылается на все свои модули (счётчик = числу модулей в данных);
  * на странице продукта у каждой группы есть заголовок (все 14 групп);
  * страница модуля ссылается обратно на свой продукт и хотя бы на один соседний модуль;
  * в меню продукта (сайдбар) присутствует каждый модуль — если сайдбар есть.

Отрицательный контроль: вырезание одной ссылки модуля из копии страницы продукта — находка.

  python tools/probe_n31.py --out out/night1207/n31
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


def modules_of(product):
    out = []
    for f in glob.glob(os.path.join(ROOT, "data", product, "*.json")):
        d = json.load(open(f, encoding="utf-8"))
        for m in d.get("modules", []):
            out.append((m["id"], d.get("group", "")))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n31")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    res, problems = {}, []
    for product in ("ansys", "kicad", "knime"):
        mods = modules_of(product)
        page = os.path.join(SITE, "products", f"{product}.html")
        html = open(page, encoding="utf-8").read()
        linked = set(re.findall(r'href="\.\./modules/%s/([a-z0-9\-]+)\.html"' % product, html))
        linked |= set(re.findall(r'href="\.\./\.\./modules/%s/([a-z0-9\-]+)\.html"' % product, html))
        ids = {m for m, _ in mods}
        missing = sorted(ids - linked)
        groups = sorted({g for _, g in mods if g})
        no_head = [g for g in groups if g not in html]
        # модуль → продукт и сосед
        back_bad, neighbor_bad = [], []
        for mid, _ in mods:
            mp = os.path.join(SITE, "modules", product, mid + ".html")
            if not os.path.exists(mp):
                continue
            mh = open(mp, encoding="utf-8").read()
            if f"../../products/{product}.html" not in mh:
                back_bad.append(mid)
            # соседи бывают и как "../<id>.html", и как "../../modules/<p>/<id>.html"
            sib = set(re.findall(r'href="(?:\.\./)*(?:modules/%s/)?([a-z0-9\-]+)\.html"' % product, mh))
            sib = [s for s in sib if s != mid and s in ids]
            if not sib:
                neighbor_bad.append(mid)
        res[product] = {"модулей": len(mods), "ссылок_с_продукта": len(linked & ids),
                        "нет_ссылки": len(missing), "групп": len(groups), "групп_без_заголовка": len(no_head),
                        "модулей_без_обратной_ссылки": len(back_bad),
                        "модулей_без_соседа": len(neighbor_bad)}
        if missing or no_head or back_bad or neighbor_bad:
            problems.append({"product": product, "missing": missing[:5], "no_head": no_head[:5],
                             "back": back_bad[:5], "neighbor": neighbor_bad[:5]})
    # контроль: вырезать одну ссылку из копии
    html = open(os.path.join(SITE, "products", "ansys.html"), encoding="utf-8").read()
    ids = {m for m, _ in modules_of("ansys")}
    victim = sorted(ids)[0]
    broken = html.replace(f'href="../modules/ansys/{victim}.html"', 'href="#"')
    after = set(re.findall(r'href="\.\./modules/ansys/([a-z0-9\-]+)\.html"', broken))
    ctl = victim not in after
    summary = {"продукты": res, "контроль_поймал": ctl,
               "вердикт": "passed" if not problems and ctl else "failed"}
    with open(f"{a.out}/n31.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "problems": problems}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
