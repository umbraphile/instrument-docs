"""Полнота подбора: перебор всех троек опций пикера.

Считает:
  * доля троек, где нашёлся хотя бы один модуль (любое совпадение);
  * доля троек с полным совпадением (модуль закрывает все три группы);
  * распределение лучшего счёта, 10 худших троек;
  * частоту тегов опций среди модулей (что тянет тройки вниз).

Правило вывода — как в blocks_picker.js: score = число совпавших тегов,
groupsHit = число групп, где совпал хотя бы один тег; полное совпадение = groupsHit == 3.

Запуск:
  python tools/check_picker.py --product kicad --product knime
  python tools/check_picker.py --self-test
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(product):
    with open(os.path.join(ROOT, "data", f"picker-{product}.json"), encoding="utf-8") as f:
        return json.load(f)


def score(module_tags, opt_tags):
    hit = [t for t in opt_tags if t in module_tags]
    return len(hit)


def analyse(data):
    groups = [q["options"] for q in data["questions"]]
    modules = {k: set(v.get("tags", [])) for k, v in data["modules"].items()}
    total = with_any = full = 0
    scores = []
    worst = []
    tag_hits = {}
    for opt in itertools.product(*groups):
        total += 1
        best_score = best_groups = 0
        best_key = None
        for key, tags in modules.items():
            g_hit = 0
            sc = 0
            for o in opt:
                h = score(tags, o.get("tags", []))
                if h:
                    g_hit += 1
                sc += h
            if g_hit > best_groups or (g_hit == best_groups and sc > best_score):
                best_groups, best_score, best_key = g_hit, sc, key
        if best_groups >= 1:
            with_any += 1
        if best_groups == len(opt):
            full += 1
        scores.append(best_score)
        for o in opt:
            tag_hits[o["id"]] = tag_hits.get(o["id"], 0) + best_score
        worst.append({"triple": [o["label"] for o in opt],
                      "tags": [o.get("tags", []) for o in opt],
                      "best": best_key, "groups": best_groups, "score": best_score})
    worst.sort(key=lambda r: (r["groups"], r["score"]))
    return {
        "triples": total,
        "with_any_module": with_any,
        "with_any_pct": round(with_any * 100.0 / total, 1) if total else 0,
        "full_match": full,
        "full_pct": round(full * 100.0 / total, 1) if total else 0,
        "score_hist": {str(s): scores.count(s) for s in sorted(set(scores))},
        "worst": worst[:10],
        "option_score_sum": dict(sorted(tag_hits.items(), key=lambda kv: kv[1])[:10]),
    }


def self_test():
    base = {
        "questions": [
            {"id": "a", "options": [{"id": "a1", "label": "A1", "tags": ["x"]},
                                    {"id": "a2", "label": "A2", "tags": ["y"]}]},
            {"id": "b", "options": [{"id": "b1", "label": "B1", "tags": ["p"]},
                                    {"id": "b2", "label": "B2", "tags": ["q"]}]},
            {"id": "c", "options": [{"id": "c1", "label": "C1", "tags": ["m"]},
                                    {"id": "c2", "label": "C2", "tags": ["n"]}]},
        ],
        "modules": {
            "ok/full": {"tags": ["x", "p", "m"]},
            "ok/part": {"tags": ["x", "p"]},
        },
    }
    good = analyse(base)
    # порча: модуль с полным набором теряет тег m
    bad = json.loads(json.dumps(base))
    bad["modules"]["ok/full"]["tags"] = ["x", "p"]
    broken = analyse(bad)
    checks = {
        "полных_было": good["full_match"],
        "полных_стало": broken["full_match"],
        "ловит_порчу": broken["full_match"] < good["full_match"],
        "всего_троек": good["triples"] == 8,
        "есть_хотя_бы_один": good["with_any_module"] == 7,
    }
    checks["годно"] = all([checks["ловит_порчу"], checks["всего_троек"], checks["есть_хотя_бы_один"]])
    print(json.dumps(checks, ensure_ascii=False, indent=1))
    return 0 if checks["годно"] else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--product", action="append", default=[])
    ap.add_argument("--json", default="")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    out = {}
    for p in a.product or ["ansys", "kicad", "knime"]:
        out[p] = analyse(load(p))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
    for p, r in out.items():
        print(f"{p:6s} троек={r['triples']:4d} с любым модулем={r['with_any_pct']:5.1f}% "
              f"полное совпадение={r['full_match']:4d} ({r['full_pct']:5.1f}%)")
        print("       худшие:", "; ".join(" / ".join(w["triple"]) + f" → {w['groups']}/{w['score']}"
                                          for w in r["worst"][:3]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
