"""Детерминированная сборка data/toolbox.json из установленного ANSYS 2024 R1.

Входы:
  data/toolbox-raw.json          — системы из XML-манифестов и языковых пакетов;
  D:/ANSYS Inc/v241/Framework/bin/Win64/GlobalTemplates.xml — Custom Systems;
  D:/ANSYS Inc/v241/Addins/DesignXplorer/Language/en-us/Ans.DesignXplorer.ts
                                 — подписи Design Exploration;
  data/toolbox-map.json          — caption/install_id -> страница, иконка, русская
                                   подпись, когда брать;
  data/ansys/*.json              — список страниц атласа: has_page и pages_without_system.

Выход побайтово одинаков при одинаковых входах: фиксированный порядок групп,
порядок систем из манифеста, дата из toolbox-map.json, без множеств в выводе.
"""
import glob
import json
import os
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
ANSYS = r"D:\ANSYS Inc\v241"
SITE = os.environ.get("ATLAS_SITE") or os.path.join(ROOT, "site")
OUT = os.path.join(DATA, "toolbox.json")
MAP = os.path.join(DATA, "toolbox-map.json")
RAW = os.path.join(DATA, "toolbox-raw.json")
GLOBAL_TEMPLATES = os.path.join(ANSYS, "Framework", "bin", "Win64", "GlobalTemplates.xml")
DX_TS = os.path.join(ANSYS, "Addins", "DesignXplorer", "Language", "en-us", "Ans.DesignXplorer.ts")

GROUP_ORDER = ["Analysis Systems", "Component Systems", "Custom Systems", "Design Exploration"]

# Статус записи — только по источнику, без догадок:
#   in_2024r1         — система из XML-манифестов систем установки (Analysis/Component Systems);
#   custom_system     — узел snippet-template в GlobalTemplates.xml;
#   design_exploration — подпись в Ans.DesignXplorer.ts;
#   plugin            — аддин Workbench без манифеста систем (только Addins/<X>, своего
#                       исполняемого файла продукта нет);
#   separate_product  — отдельный продукт установки вне Toolbox (свой каталог/бинарник).
STATUSES = ("in_2024r1", "custom_system", "design_exploration", "plugin", "separate_product")
STATUS_MANIFEST = "in_2024r1"
STATUS_EXTRA = {
    # аддины Workbench: каталог Addins/<X> с языковым пакетом, отдельного продукта нет
    "Icepak": "plugin",
    "Engineering Data": "plugin",
    "Geometry": "plugin",
    "Material Designer": "plugin",
    # отдельные продукты установки: свой каталог с исполняемыми файлами
    "Mechanical APDL": "separate_product",
    "ICEM CFD": "separate_product",
    "Autodyn": "separate_product",
    "Discovery": "separate_product",
    "Fluent": "separate_product",
    "Polyflow": "separate_product",
}


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def die(msg):
    print("ОШИБКА:", msg, file=sys.stderr)
    raise SystemExit(2)


def icon_ok(rel):
    return os.path.exists(os.path.join(SITE, "assets", "icons", rel))


def module_page_ids():
    """Страницы, объявленные в атласе (data/ansys/*.json)."""
    ids = set()
    for path in glob.glob(os.path.join(DATA, "ansys", "*.json")):
        doc = load(path)
        for m in doc.get("modules", []):
            ids.add(m["id"])
    return ids


def read_custom_systems():
    if not os.path.exists(GLOBAL_TEMPLATES):
        die(f"нет файла {GLOBAL_TEMPLATES}")
    tree = ET.parse(GLOBAL_TEMPLATES)
    out = []
    for node in tree.iter("snippet-template"):
        name = (node.attrib.get("name") or "").strip()
        if not name:
            continue
        group = (node.findtext("toolbox-group") or "").strip()
        out.append({"name": name, "group": group})
    return out


def read_design_exploration(captions):
    if not os.path.exists(DX_TS):
        die(f"нет файла {DX_TS}")
    text = open(DX_TS, encoding="utf-8", errors="ignore").read()
    absent = [c for c in captions if f"<source>{c}</source>" not in text]
    if absent:
        die(f"нет подписей в Ans.DesignXplorer.ts: {absent}")
    return len(captions)


def build():
    raw = load(RAW)
    mp = load(MAP)
    date = mp["date"]
    sysmap = mp["systems"]
    module_pages = module_page_ids()

    systems = []
    used_pages = set()
    for s in raw["systems"]:
        if not s.get("visible") or s.get("unsupported"):
            continue
        spec = sysmap.get(s["id"])
        if not spec:
            die(f"нет записи в toolbox-map.json для install_id={s['id']} ({s['caption']})")
        if not icon_ok(spec["icon"]):
            die(f"нет иконки {spec['icon']} для {s['caption']}")
        page = spec["page"]
        systems.append({
            "group": s["group"],
            "title": s["caption"],
            "install_id": s["id"],
            "ru": spec["ru"],
            "icon": spec["icon"],
            "image": s.get("image", ""),
            "page_id": spec["page_id"],
            "page": page,
            "has_page": spec["page_id"] in module_pages,
            "visible": True,
            "source": s["source"],
            "status": STATUS_MANIFEST,
            "note": spec["note"],
        })
        used_pages.add(spec["page_id"])

    custom = read_custom_systems()
    names_in_xml = [c["name"] for c in custom]
    custom_map = {c["title"]: c for c in mp["custom_systems"]}
    missing_custom = [c["title"] for c in mp["custom_systems"] if c["title"] not in names_in_xml]
    if missing_custom:
        die(f"нет snippet-template в GlobalTemplates.xml: {missing_custom}")
    unknown_custom = [n for n in names_in_xml if n not in custom_map]
    if unknown_custom:
        die(f"новые Custom Systems без записи в toolbox-map.json: {unknown_custom}")
    for entry in custom:
        spec = custom_map[entry["name"]]
        if spec["group"] != entry["group"]:
            die(f"группа {entry['name']}: {spec['group']} != {entry['group']}")
        if not icon_ok(spec["icon"]):
            die(f"нет иконки {spec['icon']} для {entry['name']}")
        page = spec["page"]
        systems.append({
            "group": "Custom Systems",
            "title": entry["name"],
            "install_id": "",
            "ru": spec["ru"],
            "icon": spec["icon"],
            "image": "",
            "page_id": spec["page_id"],
            "page": page,
            "has_page": spec["page_id"] in module_pages,
            "visible": True,
            "source": "Framework/bin/Win64/GlobalTemplates.xml",
            "status": "custom_system",
            "note": spec["note"],
        })
        used_pages.add(spec["page_id"])

    design = mp["design_exploration"]
    read_design_exploration([d["title"] for d in design])
    for spec in design:
        if not icon_ok(spec["icon"]):
            die(f"нет иконки {spec['icon']} для {spec['title']}")
        page = spec["page"]
        systems.append({
            "group": "Design Exploration",
            "title": spec["title"],
            "install_id": "",
            "ru": spec["ru"],
            "icon": spec["icon"],
            "image": "",
            "page_id": spec["page_id"],
            "page": page,
            "has_page": spec["page_id"] in module_pages,
            "visible": True,
            "source": "Addins/DesignXplorer/Language/en-us/Ans.DesignXplorer.ts",
            "status": "design_exploration",
            "note": spec["note"],
        })
        used_pages.add(spec["page_id"])

    extra = []
    for e in mp["extra_systems"]:
        src_abs = os.path.join(ANSYS, e["source"].replace("/", os.sep))
        if not os.path.exists(src_abs):
            die(f"нет источника extra-системы {e['title']}: {src_abs}")
        if not icon_ok(e["icon"]):
            die(f"нет иконки {e['icon']} для {e['title']}")
        status = STATUS_EXTRA.get(e["title"])
        if status not in STATUSES:
            die(f"нет статуса в STATUS_EXTRA для extra-системы {e['title']}")
        extra.append({
            "title": e["title"],
            "group": e["group"],
            "page_id": e["page_id"],
            "page": e["page"],
            "ru": e["ru"],
            "icon": e["icon"],
            "source": src_abs,
            "status": status,
        })
        used_pages.add(e["page_id"])

    pages_without_system = sorted(module_pages - used_pages)

    produced = {e["title"] for e in extra}
    stale = [t for t in STATUS_EXTRA if t not in produced]
    if stale:
        print("ВНИМАНИЕ: в data/toolbox-map.json нет extra-систем (они выпадут из сборки): "
              + ", ".join(stale), file=sys.stderr)

    systems.sort(key=lambda s: GROUP_ORDER.index(s["group"]))

    counts = {}
    for g in GROUP_ORDER:
        counts[g] = sum(1 for s in systems if s["group"] == g)
    groups = [{"id": mp["groups"][g][0], "title": g, "note": mp["groups"][g][1], "count": counts[g]}
              for g in GROUP_ORDER]

    n_raw = sum(1 for s in raw["systems"] if s.get("visible") and not s.get("unsupported"))
    notes = [
        f"В манифестах установки {len(raw['systems'])} систем, видимых {n_raw}; в toolbox.json {len(systems)} записей: {n_raw} из манифестов, {len(custom)} Custom Systems, {len(design)} Design Exploration.",
        "Custom Systems взяты из GlobalTemplates.xml, узел snippet-template: 9 имён.",
        "Design Exploration: в Ans.DesignXplorer.ts найдены подписи Direct Optimization, Parameters Correlation, Six Sigma Analysis; Response Surface, Response Surface Optimization и 3D ROM в том же пакете есть, отдельными системами не заведены.",
        "Optics: группа не добавлена. В 295 файлах .ts и шаблонных .xml (Addins, Optical Products, Lumerical) строки Optics нет; по всей установке ToolboxGroup принимает только Analysis Systems, Component Systems, nCode DesignLife, Forced Response. Совпадения Optics в ресурсах Speos относятся к именам оптических деталей.",
        "Icepak в манифестах и языковом пакете не имеет узла <source>Icepak</source>, поэтому в systems не попал; страница icepak объявлена в pages_without_system.",
        "Иконки CFX, BladeGen, TurboGrid, Vista, ACP, Sherlock, Chemkin и Forte в наборе отсутствуют; использованы иконки ближайших систем, это отмечено в note каждой записи.",
        "has_page отражает наличие страницы в атласе (data/ansys), файл страницы собирает tools/build_site.py.",
        "Поле status: in_2024r1 — XML-манифест систем установки, custom_system — GlobalTemplates.xml, design_exploration — Ans.DesignXplorer.ts, plugin — аддин Workbench без манифеста систем, separate_product — отдельный продукт установки вне Toolbox; источник статуса — поле source той же записи.",
    ]

    doc = {
        "source": {"ansys_root": ANSYS, "extracted_by": "tools/extract_toolbox.py", "date": date},
        "groups": groups,
        "extra_groups": ["Custom Systems", "Design Exploration"],
        "systems": systems,
        "extra_systems": extra,
        "pages_without_system": pages_without_system,
        "notes": notes,
    }
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    no_page = [s for s in systems if s["page_id"] and not os.path.exists(os.path.join(SITE, s["page"]))]
    all_records = systems + extra
    by_status = {st: sum(1 for r in all_records if r.get("status") == st) for st in STATUSES}
    print(json.dumps({
        "систем_видимых": n_raw,
        "систем_в_toolbox": len(systems),
        "вне_манифестов": len(extra),
        "по_статусам": by_status,
        "групп": len(groups),
        "страниц_связано": len({s["page_id"] for s in systems if s["page_id"]}),
        "страниц_файла_нет": len(no_page),
        "страниц_вне_toolbox": len(pages_without_system),
    }, ensure_ascii=False, indent=1))
    if no_page:
        print("нет файлов страниц:", ", ".join(sorted({s["page_id"] for s in no_page})))
    return 0


if __name__ == "__main__":
    sys.exit(build())
