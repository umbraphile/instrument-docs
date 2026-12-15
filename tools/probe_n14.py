"""N14: близкие повторы текста между модулями (признак переписывания одной карточки).

Для каждого модуля собирается текст: purpose + use_when + example.steps + limits.
Считаются 8-словные шинглы; пары модулей с пересечением ≥ 50 % шинглов считаются близкими.

Отрицательный контроль: два искусственных модуля с одинаковым purpose — обязаны попасть в пары.

  python tools/probe_n14.py --out out/night1207/n14
"""
from __future__ import annotations

import argparse
import glob
import itertools
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def text_of(m):
    ex = m.get("example") or {}
    parts = [m.get("purpose", "")]
    parts += m.get("use_when", []) or []
    parts += ex.get("steps", []) or []
    parts += m.get("limits", []) or []
    return " ".join(parts)


def shingles(text, k=8):
    words = re.findall(r"[\w\-]+", text.lower())
    return {tuple(words[i:i + k]) for i in range(max(0, len(words) - k + 1))}


def pairs(mods, thresh=0.5):
    sh = {k: shingles(v) for k, v in mods.items()}
    out = []
    for a, b in itertools.combinations(sh, 2):
        if not sh[a] or not sh[b]:
            continue
        inter = len(sh[a] & sh[b])
        ratio = inter / min(len(sh[a]), len(sh[b]))
        if ratio >= thresh:
            out.append({"a": a, "b": b, "ratio": round(ratio, 2), "общих": inter})
    return sorted(out, key=lambda r: -r["ratio"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n14")
    ap.add_argument("--thresh", type=float, default=0.5)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    mods = {}
    for p in ("ansys", "kicad", "knime"):
        for f in glob.glob(os.path.join(ROOT, "data", p, "*.json")):
            d = json.load(open(f, encoding="utf-8"))
            for m in d.get("modules", []):
                mods[f"{p}/{m['id']}"] = text_of(m)
    near = pairs(mods, a.thresh)
    ctl = {"ctl/a": "Один и тот же текст про напряжения и перемещения пластины под нагрузкой.",
           "ctl/b": "Один и тот же текст про напряжения и перемещения пластины под нагрузкой.",
           "ctl/c": "Совсем другой текст про течение жидкости в канале и перепад давления."}
    ctl_pairs = pairs(ctl, a.thresh)
    summary = {"модулей": len(mods), "пар_ближе_порога": len(near), "порог": a.thresh,
               "топ": near[:5], "контроль_поймал": len(ctl_pairs) == 1,
               "вердикт": "passed" if not near and len(ctl_pairs) == 1 else "failed"}
    with open(f"{a.out}/n14.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "pairs": near[:20]}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
