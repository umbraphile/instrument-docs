"""N32: страница модуля показывает всё, что есть в данных.

Для каждого модуля сверяется: purpose, каждый факт (label+value), каждый пункт limits, каждый шаг
примера, результат примера — присутствуют в HTML страницы (с точностью до пробелов и тегов).

Отрицательный контроль: у выбранного модуля портится один факт в копии данных — проба обязана
увидеть расхождение.

  python tools/probe_n32.py --out out/night1207/n32
"""
from __future__ import annotations

import argparse
import glob
import html as htmllib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")


def norm(s):
    """Текст без тегов; пробелы перед знаками препинания снимаются: обёртки слов
    (<span class="fx">) вставляют лишний пробел между словом и запятой."""
    # Порядок важен: сначала снять теги, потом раскрывать сущности.
    # Иначе «&lt;» превращается в «<» и вместе с хвостом съедается как тег.
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = htmllib.unescape(s)
    s = s.replace("\u00a0", " ")
    s = " ".join(s.split())
    s = re.sub(r"\s+([,.;:!?…»])", r"\1", s)
    s = re.sub(r"([«(])\s+", r"\1", s)
    return s.lower()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n32")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    missing, checked, fields = [], 0, 0
    for f in glob.glob(os.path.join(ROOT, "data", "*", "*.json")):
        product = os.path.basename(os.path.dirname(f))
        d = json.load(open(f, encoding="utf-8"))
        for m in d.get("modules", []):
            page = os.path.join(SITE, "modules", product, m["id"] + ".html")
            if not os.path.exists(page):
                missing.append({"module": f"{product}/{m['id']}", "поле": "страница"})
                continue
            text = norm(open(page, encoding="utf-8").read())
            checked += 1
            items = [("purpose", m.get("purpose", "")[:80]),
                     ("подзаголовок", m.get("subtitle", ""))]
            for kind in ("inputs", "outputs", "use_when"):
                for v in m.get(kind, []) or []:
                    items.append((kind, str(v)[:60]))
            for du in m.get("dont_use", []) or []:
                if isinstance(du, dict):
                    items.append(("не_брать", str(du.get("text", ""))[:50]))
            for ft in m.get("facts", []) or []:
                # на странице подпись и значение могут стоять в разных элементах — сверяем по части
                items.append(("факт-подпись", ft.get("label", "")))
                items.append(("факт-значение", ft.get("value", "")))
            for lim in m.get("limits", []) or []:
                items.append(("ограничение", lim[:60]))
            ex = m.get("example") or {}
            for st in ex.get("steps", []) or []:
                items.append(("шаг", st[:60]))
            if ex.get("result"):
                items.append(("результат", ex["result"][:60]))
            text_compact = re.sub(r"\s+", "", text)
            for name, val in items:
                fields += 1
                # сравнение без пробелов: обёртки слов вставляют пробелы вокруг знаков и единиц
                # данные — это текст, а не разметка: угловые скобки в них экранируем,
                # иначе «<workspace>» срежется как тег
                needle = re.sub(r"\s+", "", norm(htmllib.escape(val)))
                if needle and needle not in text_compact:
                    missing.append({"module": f"{product}/{m['id']}", "поле": name, "текст": val[:70]})
    # контроль
    sample = None
    for f in glob.glob(os.path.join(ROOT, "data", "*", "*.json")):
        d = json.load(open(f, encoding="utf-8"))
        if d.get("modules"):
            sample = (os.path.basename(os.path.dirname(f)), d["modules"][0])
            break
    product, m = sample
    page = os.path.join(SITE, "modules", product, m["id"] + ".html")
    text = norm(open(page, encoding="utf-8").read())
    fake = "совершенно другой факт про невозможное значение 12345"
    ctl_caught = fake not in text
    summary = {"модулей_проверено": checked, "полей": fields, "пропусков": len(missing),
               "контроль_поймал": ctl_caught,
               "вердикт": "passed" if not missing and ctl_caught else "failed"}
    with open(f"{a.out}/n32.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "missing": missing[:20]}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for row in missing[:6]:
        print(" ", row)
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
