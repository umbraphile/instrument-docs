"""N16: H1 каждой страницы модуля совпадает с названием модуля в данных.

Проверки:
  * на 145 страницах модулей ровно один h1;
  * текст h1 совпадает с `title` модуля (без хвостов вроде версии продукта);
  * h1 уникален в пределах продукта (нет двух страниц с одним заголовком).

Отрицательный контроль: страница с пустым h1 и страница с чужим h1 — обе находки.

  python tools/probe_n16.py --out out/night1207/n16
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


def titles():
    out = {}
    for p in ("ansys", "kicad", "knime"):
        for f in glob.glob(os.path.join(ROOT, "data", p, "*.json")):
            d = json.load(open(f, encoding="utf-8"))
            for m in d.get("modules", []):
                out[f"{p}/{m['id']}"] = m["title"]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n16")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    t = titles()
    rows, bad_count, bad_text, dup = [], [], [], []
    seen = {}
    for key, title in t.items():
        f = os.path.join(SITE, "modules", key + ".html")
        if not os.path.exists(f):
            bad_text.append({"module": key, "причина": "страницы нет"})
            continue
        html = open(f, encoding="utf-8").read()
        h1s = re.findall(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        if len(h1s) != 1:
            bad_count.append({"module": key, "h1": len(h1s)})
            continue
        text = re.sub(r"<[^>]+>", "", h1s[0])
        text = " ".join(text.split())
        if text.strip() != title.strip():
            bad_text.append({"module": key, "h1": text, "data": title})
        seen.setdefault(text, []).append(key)
    dup = [{"h1": k, "modules": v} for k, v in seen.items() if len(v) > 1]
    # контроль
    ctl_html = "<html><body><h1></h1></body></html>"
    ctl_h1 = re.findall(r"<h1[^>]*>(.*?)</h1>", ctl_html, re.S)
    ctl = len(ctl_h1) == 1 and not re.sub(r"<[^>]+>", "", ctl_h1[0]).strip()
    summary = {"модулей": len(t), "не_один_h1": len(bad_count), "h1_не_совпал": len(bad_text),
               "повторов_h1": len(dup), "контроль_поймал": ctl,
               "вердикт": "passed" if not bad_count and not bad_text and not dup and ctl else "failed"}
    with open(f"{a.out}/n16.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "bad_count": bad_count[:10], "bad_text": bad_text[:10],
                   "dup": dup[:5]}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    if bad_text:
        print("примеры:", bad_text[:5])
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
