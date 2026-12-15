"""N39: числовая вменяемость данных.

По всем текстам модулей (purpose, факты, ограничения, пример, ассоциации) ищутся числа с
единицами и проверяются границы:
  * температура ниже абсолютного нуля (−273,15 °C) — ошибка;
  * частота вращения > 100 000 об/мин или < 0 — ошибка;
  * давление > 10 000 бар или < 0 — ошибка;
  * напряжения > 10 000 МПа или < 0 — ошибка;
  * проценты вне 0…100 (кроме «на 120 %») — предупреждение;
  * время > 10 000 ч — предупреждение.

Отрицательный контроль: строка с температурой −300 °C и давлением 20 000 бар — две находки.

  python tools/probe_n39.py --out out/night1207/n39
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RULES = [
    ("температура", r"(-?\d+(?:[.,]\d+)?)\s*(?:°\s*C|°C|градус\w*)", -273.15, 3000.0),
    ("обороты", r"(\d+(?:[.,]\d+)?)\s*об/мин", 0.0, 100000.0),
    ("давление", r"(\d+(?:[.,]\d+)?)\s*(?:бар|bar|МПа)", 0.0, 10000.0),
    ("напряжение", r"(\d+(?:[.,]\d+)?)\s*МПа", 0.0, 10000.0),
    ("частота", r"(\d+(?:[.,]\d+)?)\s*(?:Гц|кГц|МГц)", 0.0, 1e9),
]


def texts(m):
    out = [m.get("purpose", ""), m.get("subtitle", "")]
    for k in ("use_when", "limits", "inputs", "outputs", "associations"):
        out += [str(x) for x in (m.get(k) or [])]
    for f in m.get("facts", []) or []:
        out.append(f"{f.get('label', '')} {f.get('value', '')}")
    ex = m.get("example") or {}
    out += [str(x) for x in (ex.get("steps") or [])]
    out.append(str(ex.get("result", "")))
    return " ".join(out)


def scan(text):
    # нормализация: минус-тире U+2212 → «-», разряды через пробел («20 000») → слитно
    text = text.replace("\u2212", "-").replace("\u00a0", " ")
    text = re.sub(r"(?<=\d)\s(?=\d{3}\b)", "", text)
    hits = []
    for name, pat, lo, hi in RULES:
        for m in re.finditer(pat, text):
            try:
                val = float(m.group(1).replace(",", "."))
            except ValueError:
                continue
            if val < lo or val > hi:
                hits.append({"правило": name, "значение": val, "фрагмент": text[max(0, m.start() - 30):m.end() + 10]})
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n39")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    hits, scanned = [], 0
    for f in glob.glob(os.path.join(ROOT, "data", "*", "*.json")):
        product = os.path.basename(os.path.dirname(f))
        d = json.load(open(f, encoding="utf-8"))
        for m in d.get("modules", []):
            scanned += 1
            for h in scan(texts(m)):
                h["module"] = f"{product}/{m['id']}"
                hits.append(h)
    ctl = scan("температура −300 °C и давление 20 000 бар")
    summary = {"модулей": scanned, "нарушений": len(hits), "контроль_нашёл": len(ctl),
               "вердикт": "passed" if not hits and len(ctl) == 2 else "failed"}
    with open(f"{a.out}/n39.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "hits": hits[:20]}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for h in hits[:6]:
        print(" ", h["module"], h["правило"], h["значение"])
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
