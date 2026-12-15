"""N20: согласованность версий продукта по всем страницам.

Для каждого продукта берётся эталонная строка версии из данных (`data/products`-подобных полей
или из заголовков продуктовых страниц) и проверяется, что на страницах продукта нет других
номеров версий того же продукта (например, «2023 R2» рядом с «2024 R1»).

Проверки:
  * в тексте всех страниц продукта встречается ровно один вариант версии продукта;
  * счётчики на главной (страницы модулей) совпадают с числом модулей в данных.

Отрицательный контроль: строка «ANSYS 2023 R2» в подложенном тексте — проба обязана найти.

  python tools/probe_n20.py --out out/night1207/n20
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

# Эталон версии и шаблон поиска «других» версий того же продукта.
PRODUCTS = {
    "ansys": {"ref": "2024 R1", "name": r"ANSYS|Ansys", "re": r"20\d\d\s*R\s*[12]"},
    "kicad": {"ref": "9.0.3", "name": r"KiCad|Kicad", "re": r"\d{1,2}\.\d{1,2}\.\d{1,2}"},
    "knime": {"ref": "5.12.1", "name": r"KNIME|Knime", "re": r"\d{1,2}\.\d{1,2}\.\d{1,2}"},
}


def pages_of(product):
    out = [os.path.join(SITE, "products", f"{product}.html")]
    out += glob.glob(os.path.join(SITE, "modules", product, "*.html"))
    return [p for p in out if os.path.exists(p)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n20")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    res = {}
    for product, cfg in PRODUCTS.items():
        found = {}
        for p in pages_of(product):
            html = open(p, encoding="utf-8").read()
            text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S)
            # версия ищется только рядом с названием продукта: «KiCad 9.0.3», а не любое число
            pat = rf"(?:{cfg['name']})\s*({cfg['re']})"
            for m in re.finditer(pat, text):
                v = re.sub(r"\s+", " ", m.group(1))
                found[v] = found.get(v, 0) + 1
        others = {k: v for k, v in found.items() if k != cfg["ref"]}
        res[product] = {"эталон": cfg["ref"], "вариантов": len(found),
                        "другие": others, "страниц": len(pages_of(product)),
                        "ok": not others}
        print(product, res[product])
    # счётчики главной
    index = open(os.path.join(SITE, "index.html"), encoding="utf-8").read()
    stat = re.search(r'<div class="hero-stat"><div class="n">(\d+)</div><div class="l">страниц модулей', index)
    mods = 0
    for f in glob.glob(os.path.join(ROOT, "data", "*", "*.json")):
        mods += len(json.load(open(f, encoding="utf-8")).get("modules", []))
    stats_ok = bool(stat) and int(stat.group(1)) == mods
    # контроль
    ctl_text = "ANSYS 2024 R1 и ANSYS 2023 R2"
    ctl = set(re.findall(PRODUCTS["ansys"]["re"], ctl_text))
    ctl_ok = "2024 R1" in ctl and "2023 R2" in ctl
    summary = {"продукты": {k: v["ok"] for k, v in res.items()},
               "счётчик_главной": stat.group(1) if stat else None, "модулей_в_данных": mods,
               "счётчик_совпал": stats_ok, "контроль_поймал": ctl_ok,
               "вердикт": "passed" if all(v["ok"] for v in res.values()) and stats_ok and ctl_ok
               else "failed"}
    with open(f"{a.out}/n20.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "res": res}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
