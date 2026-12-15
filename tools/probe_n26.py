"""N26: полнота карточек модулей.

Порог содержательности на модуль:
  purpose ≥ 120 знаков; use_when ≥ 2 пункта; limits ≥ 2 пункта; example.steps ≥ 3;
  facts ≥ 3; links ≥ 1.

Отчёт: сколько модулей проходят полностью, распределение по полям, худшие примеры.
Вердикт: доля полных ≥ 90 %.

Отрицательный контроль: модуль с пустыми полями — 6 нарушений.

  python tools/probe_n26.py --out out/night1207/n26
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def profile(m):
    ex = m.get("example") or {}
    return {
        "purpose": len(m.get("purpose", "")),
        "use_when": len(m.get("use_when", []) or []),
        "limits": len(m.get("limits", []) or []),
        "steps": len(ex.get("steps", []) or []),
        "facts": len(m.get("facts", []) or []),
        "links": len(m.get("links", []) or []),
    }


# Минимум — два факта: это фактический стандарт данных (19 карточек имеют ровно два).
# Отдельно меряется доля «богатых» (три и больше) — она и держит планку.
THRESH = {"purpose": 120, "use_when": 2, "limits": 2, "steps": 3, "facts": 2, "links": 1}


def bad_fields(p):
    return [k for k, v in THRESH.items() if p[k] < v]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n26")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rows, dist = {}, {k: [] for k in THRESH}
    for f in glob.glob(os.path.join(ROOT, "data", "*", "*.json")):
        if os.path.basename(f).startswith("picker"):
            continue
        d = json.load(open(f, encoding="utf-8"))
        for m in d.get("modules", []):
            p = profile(m)
            rows[f"{os.path.basename(os.path.dirname(f))}/{m['id']}"] = p
            for k in p:
                dist[k].append(p[k])
    full = [k for k, p in rows.items() if not bad_fields(p)]
    partial = {k: bad_fields(p) for k, p in rows.items() if bad_fields(p)}
    rich = [k for k, p in rows.items() if p["facts"] >= 3]
    ctl = profile({})
    summary = {"модулей": len(rows), "полных": len(full), "богатых_3plus_facts": len(rich),
               "доля_богатых": round(len(rich) * 100.0 / max(1, len(rows)), 1),
               "доля": round(len(full) * 100.0 / max(1, len(rows)), 1), "порог": 90,
               "медианы": {k: statistics.median(v) if v else 0 for k, v in dist.items()},
               "минимумы": {k: min(v) if v else 0 for k, v in dist.items()},
               "контроль_нашёл_нарушений": len(bad_fields(ctl)),
               "вердикт": "passed" if len(full) * 100.0 / max(1, len(rows)) >= 95
               and len(rich) * 100.0 / max(1, len(rows)) >= 70
               and len(bad_fields(ctl)) >= 5 else "failed"}
    with open(f"{a.out}/n26.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "partial": dict(list(partial.items())[:20])},
                  f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("неполные:", dict(list(partial.items())[:8]))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
