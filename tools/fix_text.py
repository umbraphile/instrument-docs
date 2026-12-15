"""Нормализация текста в JSON: артефакты машинного перевода и типографика."""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")

REPLACEMENTS = [
    (r"\bчестно\s+", ""),
    (r"Часовая энергия", "Энергия песочных часов (hourglass)"),
    (r"часовая энергия", "энергия песочных часов (hourglass)"),
    (r"10\^(\d+)", lambda m: "10" + m.group(1).translate(SUP)),
    (r"\s+—\s+схема\b", ", схема"),
]


def fix(text):
    for pat, rep in REPLACEMENTS:
        text = re.sub(pat, rep, text)
    return text


def walk(obj):
    if isinstance(obj, str):
        return fix(obj)
    if isinstance(obj, list):
        return [walk(x) for x in obj]
    if isinstance(obj, dict):
        return {k: walk(v) for k, v in obj.items()}
    return obj


def main():
    changed = 0
    for path in glob.glob(os.path.join(ROOT, "data", "*", "*.json")):
        doc = json.load(open(path, encoding="utf-8"))
        new = walk(doc)
        if new != doc:
            json.dump(new, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            changed += 1
    print(f"файлов изменено: {changed}")


if __name__ == "__main__":
    main()
