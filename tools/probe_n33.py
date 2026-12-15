"""N33: связи модулей и источники показаны на странице.

Проверки по 145 модулям:
  * каждый `compare[].id` присутствует ссылкой на страницу этого модуля;
  * каждая внешняя ссылка `links[].url` присутствует как href;
  * каждое `associations[]` упомянуто текстом или ссылкой.

Отрицательный контроль: вырезание одной ссылки из копии страницы — находка.

  python tools/probe_n33.py --out out/night1207/n33
"""
from __future__ import annotations

import argparse
import glob
import html as H
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n33")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    bad, total = [], 0
    for f in glob.glob(os.path.join(ROOT, "data", "*", "*.json")):
        product = os.path.basename(os.path.dirname(f))
        d = json.load(open(f, encoding="utf-8"))
        for m in d.get("modules", []):
            page = os.path.join(SITE, "modules", product, m["id"] + ".html")
            raw = open(page, encoding="utf-8").read()
            # теги снимаются один раз, затем раскрываются сущности: повторная чистка
            # уже раскрытого текста съедала куски после «&lt;»
            plain = re.sub(r"\s+", "", H.unescape(re.sub(r"<[^>]+>", " ", raw))).lower()
            for c in m.get("compare", []) or []:
                cid = c.get("id") if isinstance(c, dict) else c
                if not cid:
                    continue
                total += 1
                if f"{cid}.html" not in raw:
                    bad.append({"module": f"{product}/{m['id']}", "compare": cid})
            for l in m.get("links", []) or []:
                url = l.get("url") if isinstance(l, dict) else l
                if not url:
                    continue
                total += 1
                if H.escape(url, quote=True) not in raw and url not in raw:
                    bad.append({"module": f"{product}/{m['id']}", "link": url[:60]})
            for assoc in m.get("associations", []) or []:
                name = assoc.get("name") if isinstance(assoc, dict) else str(assoc)
                if not name:
                    continue
                total += 1
                if re.sub(r"\s+", "", name).lower() not in plain:
                    bad.append({"module": f"{product}/{m['id']}", "assoc": name[:40]})
    # контроль
    page = os.path.join(SITE, "modules", "ansys", "fluent.html")
    raw = open(page, encoding="utf-8").read()
    target = re.findall(r'href="\.\./\.\./modules/ansys/([a-z0-9\-]+)\.html"', raw)[0]
    broken = raw.replace(f"../../modules/ansys/{target}.html", "#")
    ctl = f"{target}.html" not in broken
    summary = {"связей_проверено": total, "пропусков": len(bad), "контроль_поймал": ctl,
               "вердикт": "passed" if not bad and ctl else "failed"}
    with open(f"{a.out}/n33.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "bad": bad[:20]}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for row in bad[:6]:
        print(" ", row)
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
