"""Извлечение фактического состава Toolbox из установленного ANSYS 2024 R1.

Читает XML-манифесты аддинов (System/Analysis/Global templates) и языковые
пакеты (.ts) там, где шаблон зашит в DLL, и складывает data/toolbox-raw.json:

  {"groups": ["Analysis Systems", ...],
   "systems": [{"caption", "id", "image", "group", "source", "visible",
                "unsupported", "beta"}],
   "sources": {"file": {"systems": N}}}

Ничего не выдумывает: каждая запись несёт путь к файлу-источнику.
"""
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

ANSYS = r"D:\ANSYS Inc\v241"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "toolbox-raw.json")

TEMPLATE_GLOBS = [
    "Addins/**/*Templates*.xml",
    "Addins/**/*Template.xml",
    "Framework/bin/Win64/GlobalTemplates.xml",
]

# Языковые пакеты аддинов, чьи шаблоны зашиты в DLL: берём только точные
# подписи систем из официального перевода самого продукта.
LANG_SYSTEMS = {
    "Addins/Fluent/Language/en-us/Ans.Fluent.ts": [
        ("Fluid Flow (Fluent)", "fluent", "Analysis Systems"),
        ("Fluid Flow (Fluent with Fluent Meshing)", "fluent_meshing", "Analysis Systems"),
    ],
    "Addins/Icepak/Language/en-us/Ans.Icepak.ts": [
        ("Icepak", "icepak", "Analysis Systems"),
    ],
    "Addins/Polyflow/Language/en-us/Ans.Polyflow.ts": [
        ("Fluid Flow (Polyflow)", "polyflow", "Analysis Systems"),
        ("Fluid Flow - Blow Molding (Polyflow)", "polyflow-blow", "Analysis Systems"),
    ],
}


def attr(node, *names):
    for n in names:
        if n in node.attrib:
            return node.attrib[n]
    return ""


def scan_templates():
    found = []
    seen = set()
    for pat in TEMPLATE_GLOBS:
        for path in glob.glob(os.path.join(ANSYS, pat), recursive=True):
            key = os.path.abspath(path)
            if key in seen:
                continue
            seen.add(key)
            try:
                tree = ET.parse(path)
            except Exception as exc:  # noqa: BLE001
                found.append({"file": path, "error": str(exc), "systems": []})
                continue
            systems = []
            for node in tree.iter("System"):
                caption = attr(node, "Caption")
                if not caption:
                    continue
                systems.append({
                    "caption": caption.strip(),
                    "id": attr(node, "Id"),
                    "image": attr(node, "Image"),
                    "group": attr(node, "ToolboxGroup"),
                    "visible": attr(node, "ShowInToolboxByDefault").lower() != "false",
                    "unsupported": attr(node, "Unsupported").lower() == "true",
                    "beta": attr(node, "Beta").lower() == "true",
                    "menu": attr(node, "MenuText", "MenuCaption"),
                })
            found.append({"file": os.path.relpath(path, ANSYS).replace("\\", "/"),
                          "systems": systems})
    return found


def main():
    found = scan_templates()
    systems = []
    groups = []
    for doc in found:
        for s in doc.get("systems", []):
            s["source"] = doc["file"]
            systems.append(s)
            if s["group"] and s["group"] not in groups:
                groups.append(s["group"])
    # Аддины с шаблоном в DLL: подписи берём из языкового пакета, группу —
    # из тех же манифестов, где она встречается у родственных систем.
    lang_added = []
    for rel, entries in LANG_SYSTEMS.items():
        path = os.path.join(ANSYS, rel)
        if not os.path.exists(path):
            continue
        text = open(path, encoding="utf-8", errors="ignore").read()
        for caption, sid, group in entries:
            if f"<source>{caption}</source>" not in text:
                continue
            systems.append({
                "caption": caption, "id": sid, "image": "", "group": group,
                "visible": True, "unsupported": False, "beta": False,
                "menu": "", "source": rel,
            })
            lang_added.append(caption)
            if group not in groups:
                groups.append(group)
    out = {
        "ansys_root": ANSYS,
        "template_files": [d["file"] for d in found],
        "groups": groups,
        "systems": systems,
        "lang_added": lang_added,
        "counts": {
            "template_systems": len(systems) - len(lang_added),
            "lang_systems": len(lang_added),
            "visible": sum(1 for s in systems if s["visible"] and not s["unsupported"]),
        },
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out["counts"], ensure_ascii=False))
    print("groups:", groups)
    print("written", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
