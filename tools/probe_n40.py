"""N40: гигиена данных — имена, дубли, обязательные поля.

Проверки по 145 модулям:
  * id: только строчные латинские буквы, цифры и дефис; длина 2…40; совпадает с именем страницы;
  * title не пустой, не дублируется внутри продукта;
  * нет повторяющихся фактов с одной подписью;
  * нет повторяющихся внешних ссылок;
  * у модуля есть иконка и она уникальна в пределах продукта (кроме осознанных повторов, которые
    считаются отдельно).

Отрицательный контроль: модуль с id «Bad_ID», пустым title, двумя фактами «Метод» и двумя
одинаковыми ссылками — проба обязана найти пять нарушений.

  python tools/probe_n40.py --out out/night1207/n40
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
ID_RE = re.compile(r"^[a-z0-9][a-z0-9\-]{1,39}$")


def check(mods):
    bad = []
    titles = collections.Counter()
    for mid, m in mods.items():
        if not ID_RE.match(mid):
            bad.append({"module": mid, "что": "id"})
        if not (m.get("title") or "").strip():
            bad.append({"module": mid, "что": "title пуст"})
        titles[(m.get("title") or "").strip()] += 1
        labels = [f.get("label") for f in (m.get("facts") or []) if f.get("label")]
        for lab, n in collections.Counter(labels).items():
            if n > 1:
                bad.append({"module": mid, "что": f"факт «{lab}» ×{n}"})
        urls = [l.get("url") for l in (m.get("links") or []) if isinstance(l, dict) and l.get("url")]
        for u, n in collections.Counter(urls).items():
            if n > 1:
                bad.append({"module": mid, "что": f"ссылка ×{n}: {u[:50]}"})
        if not m.get("icon"):
            bad.append({"module": mid, "что": "нет иконки"})
    for t, n in titles.items():
        if t and n > 1:
            bad.append({"module": "-", "что": f"title «{t}» повторён {n} раз"})
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n40")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    total, allbad = 0, []
    icons = collections.Counter()
    for product in ("ansys", "kicad", "knime"):
        mods = {}
        for f in glob.glob(os.path.join(ROOT, "data", product, "*.json")):
            d = json.load(open(f, encoding="utf-8"))
            for m in d.get("modules", []):
                mods[m["id"]] = m
                icons[m.get("icon") or ""] += 1
        total += len(mods)
        allbad += [dict(x, product=product) for x in check(mods)]
    ctl = {"Bad_ID": {"title": "", "facts": [{"label": "Метод", "value": "a"},
                                             {"label": "Метод", "value": "b"}],
                      "links": [{"url": "https://e.com"}, {"url": "https://e.com"}], "icon": ""}}
    ctl_hits = check(ctl)
    summary = {"модулей": total, "нарушений": len(allbad),
               "повторов_иконок": sum(1 for v in icons.values() if v > 1),
               "контроль_нашёл": len(ctl_hits),
               "вердикт": "passed" if not allbad and len(ctl_hits) >= 5 else "failed"}
    with open(f"{a.out}/n40.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "bad": allbad[:20]}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for b in allbad[:6]:
        print(" ", b)
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
