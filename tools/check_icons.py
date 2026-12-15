"""Проверка ссылок на иконки и структуры страниц.

Коды: 0 всё на месте, 2 есть пропуски, 3 схема не прошла.
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICON_ROOT = os.path.join(ROOT, "site", "assets", "icons")
REQUIRED = ["id", "title", "icon", "purpose", "use_when", "dont_use", "example",
            "compare", "limits", "links", "tags"]


def icon_index():
    out = set()
    for base, _dirs, files in os.walk(ICON_ROOT):
        for f in files:
            rel = os.path.relpath(os.path.join(base, f), ICON_ROOT)
            out.add(rel.replace("\\", "/"))
    return out


def main():
    icons = icon_index()
    missing, bad = [], []
    count = 0
    for path in sorted(glob.glob(os.path.join(ROOT, "data", "*", "*.json"))):
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        for m in doc.get("modules", []):
            count += 1
            for key in REQUIRED:
                if key not in m or m[key] in ("", [], None):
                    bad.append(f"{os.path.basename(path)}:{m.get('id')} поле {key} пустое")
            refs = [m.get("icon", "")] + [t.get("icon", "") for t in m.get("toolbar", [])]
            for ref in refs:
                if ref and ref not in icons:
                    missing.append(f"{m.get('id')}: {ref}")
            for link in m.get("links", []):
                url = link.get("url", "")
                if not url.startswith("https://"):
                    bad.append(f"{m.get('id')}: ссылка без https {url}")
    print(json.dumps({"модулей": count, "нет_иконок": missing, "ошибки_схемы": bad},
                     ensure_ascii=False, indent=1))
    with open(os.path.join(ROOT, "out", "icons-check.json"), "w", encoding="utf-8") as f:
        json.dump({"missing": missing, "bad": bad, "modules": count}, f, ensure_ascii=False, indent=1)
    return 2 if missing else (3 if bad else 0)


if __name__ == "__main__":
    sys.exit(main())
