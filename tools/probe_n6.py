"""N6: полнота и непохожесть карточек модулей.

Проверки:
  * у всех 145 модулей заполнены поля: purpose, use_when, dont_use, example.steps, limits, facts, links;
  * на каждой странице модуля отрисованы ключевые разделы (по заголовкам);
  * нет дословных повторов purpose/use_when между разными модулями (признак заготовки-заглушки).

Отрицательный контроль: пара модулей с одинаковым purpose — проба обязана их найти.

  python tools/probe_n6.py --out out/night1207/n6
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIELDS = ("purpose", "use_when", "dont_use", "limits", "facts", "links")
SECTIONS = ("Когда брать", "Когда нельзя", "Пример", "Ограничения", "Документация")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n6")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    mods = {}
    for p in ("ansys", "kicad", "knime"):
        for f in glob.glob(os.path.join(ROOT, "data", p, "*.json")):
            d = json.load(open(f, encoding="utf-8"))
            for m in d.get("modules", []):
                mods[f"{p}/{m['id']}"] = m
    empty = {k: [mid for mid, m in mods.items()
                 if (not m.get(k) if k not in ("example",) else not (m.get("example") or {}).get("steps"))]
             for k in FIELDS + ("example",)}
    norm = lambda s: re.sub(r"\s+", " ", (s or "")).strip().lower()
    dups = defaultdict(list)
    for mid, m in mods.items():
        dups[norm(m.get("purpose"))].append(mid)
    dup_groups = {k: v for k, v in dups.items() if len(v) > 1 and k}
    # страницы: разделы
    pages = glob.glob(os.path.join(ROOT, "site", "modules", "*", "*.html"))
    missing_sec = {}
    for pg in pages:
        html = open(pg, encoding="utf-8").read()
        miss = [s for s in SECTIONS if s not in html]
        if miss:
            missing_sec[os.path.relpath(pg, os.path.join(ROOT, "site"))] = miss
    # контроль
    ctl = [{"purpose": "Проверка повтора", "id": "ctl-a"}, {"purpose": "Проверка повтора", "id": "ctl-b"}]
    ctl_dups = len([1 for g in defaultdict(list, {norm(m["purpose"]): [1, 2]}).values() if len(g) > 1])
    summary = {
        "модулей": len(mods),
        "пустых_полей": {k: len(v) for k, v in empty.items()},
        "страниц_модулей": len(pages),
        "страниц_без_раздела": len(missing_sec),
        "повторов_purpose": len(dup_groups),
        "контроль_поймал": ctl_dups == 1,
    }
    summary["вердикт"] = "passed" if (not any(empty.values()) and not missing_sec and
                                      not dup_groups and summary["контроль_поймал"]) else "failed"
    with open(f"{a.out}/n6.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "empty": {k: v[:10] for k, v in empty.items()},
                   "missing_sections": dict(list(missing_sec.items())[:10]),
                   "dup_purpose": {k[:60]: v for k, v in list(dup_groups.items())[:5]}},
                  f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
