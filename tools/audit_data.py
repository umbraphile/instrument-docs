"""Аудит данных: дубли, битые ссылки сравнения, домены, маркеры-заглушки."""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOWED = ("ansyshelp.ansys.com", "ansys.com", "docs.kicad.org", "kicad.org",
           "docs.knime.com", "knime.com", "hub.knime.com")
BAD_WORDS = ["TODO", "FIXME", "???", "lorem", "пример текста", "важно отметить", "честно"]


def main():
    problems = []
    groups = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "data", "*", "*.json"))):
        product = os.path.basename(os.path.dirname(path))
        doc = json.load(open(path, encoding="utf-8"))
        for m in doc.get("modules", []):
            key = (product, m["id"])
            if key in groups:
                problems.append(f"дубль id {product}/{m['id']} в {os.path.basename(path)}")
            groups[key] = (m, os.path.basename(path))
    for (product, mid), (m, fname) in groups.items():
        for c in m.get("compare", []):
            if (product, c["id"]) not in groups:
                problems.append(f"{product}/{mid}: compare ссылается на {c['id']} — нет страницы")
        for link in m.get("links", []):
            host = re.sub(r"^https?://", "", link["url"]).split("/")[0].removeprefix("www.")
            if host not in ALLOWED:
                problems.append(f"{product}/{mid}: внешний домен {host}")
        text = json.dumps(m, ensure_ascii=False)
        for w in BAD_WORDS:
            if w.lower() in text.lower():
                problems.append(f"{product}/{mid}: маркер «{w}»")
        if not m.get("example", {}).get("result"):
            problems.append(f"{product}/{mid}: нет результата примера")
        if len(m.get("links", [])) < 1:
            problems.append(f"{product}/{mid}: нет ссылок")
    print(json.dumps({"модулей": len(groups), "проблем": problems}, ensure_ascii=False, indent=1))
    return 2 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
