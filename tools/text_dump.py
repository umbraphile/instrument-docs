"""Выгрузка всех текстов атласа в корпус для линтера гигиены."""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "out", "corpus")
SKIP_KEYS = {"icon", "url", "file", "id", "product", "group", "key", "i", "h", "u"}


def strings(obj):
    if isinstance(obj, str):
        t = obj.strip()
        if len(t) >= 25 and re.search(r"[А-Яа-я]", t):
            yield t
    elif isinstance(obj, list):
        for x in obj:
            yield from strings(x)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in SKIP_KEYS:
                continue
            yield from strings(v)


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in glob.glob(os.path.join(OUT, "*.md")):
        os.remove(f)
    total = 0
    for path in sorted(glob.glob(os.path.join(ROOT, "data", "**", "*.json"), recursive=True)):
        rel = os.path.relpath(path, os.path.join(ROOT, "data")).replace("\\", "-").replace("/", "-")
        try:
            doc = json.load(open(path, encoding="utf-8"))
        except Exception:
            continue
        items = list(strings(doc))
        if not items:
            continue
        total += len(items)
        with open(os.path.join(OUT, rel.replace(".json", ".md")), "w", encoding="utf-8") as f:
            f.write("\n\n".join(items))
    print(f"файлов: {len(glob.glob(os.path.join(OUT, '*.md')))}, строк: {total}")


if __name__ == "__main__":
    main()
