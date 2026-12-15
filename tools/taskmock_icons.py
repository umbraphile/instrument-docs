"""Привязка иконок к кнопкам ленты/узлам по установленным бинарникам.

Что делает:
  * ANSYS   — разбирает dsactions.xml + dsstringtable.xml (Mechanical) и имена
              файлов Ribbon/images (icon_<cmd>_<size>_<size>.png); для icepak
              смотрит отдельный набор site/assets/icons/ansys/icepak;
  * KiCad   — имена png из images.tar.gz (site/assets/icons/kicad);
  * KNIME   — имена png/svg/gif, извлечённые из org.knime.*.jar.

Для каждой кнопки без icon ищет файл по нормализованной подписи и команде,
копирует найденный файл в site/assets/icons/<product>/ (если его там нет)
и прописывает относительный путь в data/ribbon/<product>.json.

Правила подбора намеренно осторожные: точное совпадение нормализованных имён,
все слова подписи входят в имя команды (не больше двух лишних слов), затем
ручные псевдонимы для общепринятых команд. Случайные «похожие» имена
(Block -> black) не принимаются: лучше буква-заглушка, чем чужая иконка.

Запуск:
  python tools/taskmock_icons.py            # записать data/ribbon/*.json
  python tools/taskmock_icons.py --dry-run  # только отчёт
  python tools/taskmock_icons.py --report C:/.../icons-report.md
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
ICONS = os.path.join(ROOT, "site", "assets", "icons")

ANSYS_ROOT = r"D:\ANSYS Inc\v241"
ANSYS_XML = os.path.join(ANSYS_ROOT, "aisol", "DesignSpace", "DSPages", "xml", "dsactions.xml")
ANSYS_STRINGS = os.path.join(ANSYS_ROOT, "aisol", "DesignSpace", "DSPages", "Language",
                             "en-us", "xml", "dsstringtable.xml")
ANSYS_IMAGES = os.path.join(ANSYS_ROOT, "aisol", "DesignSpace", "DSPages", "Ribbon", "images")
KICAD_IMAGES = r"D:\KiCad\share\kicad\resources\images.tar.gz"

# Общепринятые команды, у которых имя файла не совпадает с подписью.
ANSYS_ALIASES = {
    "Solve": "boltsolve",
    "Save As...": "saveas",
    "Save As": "saveas",
    "Close": "close",
    "Delete": "delete",
    "Copy": "copy",
    "Paste": "paste",
    "Archive": "archive",
    "Duplicate": "duplicate",
    "Export": "export",
    "Add": "add",
    "Reset": "reset",
    "Update": "mesh_update",
    "Chart": "chart",
    "Results": "results",
    "Info": "info",
    "Open": "open",
    "Save": "save",
    "Symmetry": "symmetry",
    "Worksheet": "worksheet",
    "Wireframe": "wireframe",
    "Mesh Quality": "mesh_quality",
    "Show Vertices": "show_vertices",
    "Section Plane": "construction_line_section_plane",
    "Free Surface": "environment_acoustic_free_surface",
    "External Model": "external_model_browser",
    "Generate Mesh": "mesh_preview_generate",
    "Clear Generated Data": "clear",
    "Contour": "create_contour_from_result",
}
KICAD_ALIASES = {
    "About": "about",
    "BOM": "file_bom",
    "Board Setup": "options_board",
    "Close Project": "project_close",
    "Configure Paths": "path",
    "DRC": "drc",
    "Drill Files": "post_drill",
    "ERC": "erc",
    "Gerbers": "post_gerber",
    "Manage Footprint Libraries": "library",
    "Manage Symbol Libraries": "library",
    "Netlist": "netlist",
    "New Project": "new_project",
    "Open Project": "open_project",
    "PDF Plot": "file_pdf",
    "Preferences": "preference",
    "Render": "render_mode",
    "Report a Bug": "bug",
    "STEP Export": "export_step",
    "SVG": "export_svg",
    "SVG Plot": "export_svg",
    "Save Project": "save",
    "Scripting Console": "py_script",
    "Track Width": "width_track",
    "Via Size": "via_diameter",
}
KNIME_ALIASES = {
    "Execute All": "icons_execute_png.png",
    "Execute Selected": "icons_execute_png.png",
    "Cancel Execution": "icons_cancel_png.png",
    "Cancel": "icons_cancel_png.png",
    "Filter": "icons_filter_png.png",
    "Search": "icons_search_gif.gif",
    "Configure": "icons_actions_configure_gif.gif",
    "OK": "icons_ok_png.png",
    "Delete": "icons_delete_png.png",
    "Refresh": "icons_refresh_gif.gif",
    "Help": "icons_help_png.png",
}

KNIME_STOP = {"org", "knime", "base", "node", "nodes", "preproc", "viz", "io", "icon",
              "png", "svg", "gif", "16x16", "32x32", "64x64", "default", "new", "2",
              "mine", "ext", "time", "filehandling", "datetimedifference", "datetimeshift"}
SIZES = (24, 16, 32, 48, 20)


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")


def words(text: str) -> list[str]:
    return [w for w in re.split(r"[^a-z0-9]+", (text or "").lower()) if w]


def meaning(text: str) -> set[str]:
    return {w for w in words(text.rsplit(".", 1)[0]) if w not in KNIME_STOP}


def read_text(path: str) -> str:
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def ensure(product: str, name: str, sources: list[str]) -> bool:
    """Копирует файл иконки в site/assets/icons/<product>/ при отсутствии."""
    dst = os.path.join(ICONS, product, name)
    if os.path.exists(dst):
        return True
    for src_dir in sources:
        src = os.path.join(src_dir, name)
        if os.path.exists(src):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            return True
    return False


# ------------------------------------------------------------------ ANSYS

def ansys_index():
    """(label_lower -> (icon_cmd, size)) по dsactions.xml и по именам файлов."""
    strings = {}
    raw = read_text(ANSYS_STRINGS)
    for sid, body in re.findall(r'<string\s+id="([^"]+)"\s*>(.*?)</string>', raw, re.S):
        strings[sid] = re.sub(r"<[^>]+>", "", body).strip()
    actions = re.findall(r"<Action\b([^>]*)>", read_text(ANSYS_XML))
    variants = defaultdict(set)
    for attrs in actions:
        sid = re.search(r'stringid="([^"]+)"', attrs)
        icon = re.search(r'\bicon="([^"]*)"', attrs)
        if not sid or not icon or not icon.group(1):
            continue
        label = strings.get(sid.group(1), "")
        label = re.sub(r"&[a-z]+;", "", label).strip()
        if label:
            variants[label.lower()].add(icon.group(1))
    by_label = {}
    for label, icons in variants.items():
        # Одинаковая подпись с разными иконками — неоднозначно: не угадываем.
        if len(icons) != 1:
            continue
        icon = next(iter(icons))
        lw = words(label)
        iw = words(icon.replace("_", " "))
        if lw and all(w in iw for w in lw) and len(iw) - len(lw) <= 3:
            by_label[label] = icon
    # индекс файлов: команда -> размеры -> имя
    cmds = defaultdict(dict)
    for name in os.listdir(os.path.join(ICONS, "ansys")):
        m = re.match(r"^icon_(.+?)_(\d+)x(\d+)\.(png|bmp|gif|ico)$", name, re.I)
        if m:
            cmds[m.group(1).lower()][int(m.group(2))] = name
    return by_label, cmds


def pick_size(files_by_size):
    for size in SIZES:
        for size2, name in files_by_size.items():
            if size2 == size:
                return name
    return next(iter(files_by_size.values())) if files_by_size else ""


def ansys_resolve(label, by_label, cmds, app=""):
    low = (label or "").lower().strip()
    cmd = by_label.get(low)
    if not cmd:
        key = norm(label)
        if key in cmds:
            cmd = key
        else:
            alias = ANSYS_ALIASES.get(label)
            if alias and alias in cmds:
                cmd = alias
            elif len(words(label)) > 1:
                lw = words(label)
                cands = []
                for name, sizes in cmds.items():
                    kw = words(name.replace("_", " "))
                    if all(w in kw for w in lw) and len(kw) - len(lw) <= 2:
                        cands.append((len(kw) - len(lw), len(name), name))
                if cands:
                    cmd = sorted(cands)[0][2]
    if cmd:
        sizes = cmds.get(cmd.lower())
        if sizes:
            name = pick_size(sizes)
            if ensure("ansys", name, [ANSYS_IMAGES]):
                return f"ansys/{name}"
    # отдельный набор Icepak: точное имя файла = подпись, только для Icepak
    if app != "icepak":
        return ""
    key = norm(label)
    for ext in (".png", ".gif", ".bmp"):
        name = key + ext
        if ensure("ansys", name, [os.path.join(ICONS, "ansys", "icepak")]):
            return f"ansys/{name}"
    return ""


# ------------------------------------------------------------------ KiCad

def kicad_index():
    stems = defaultdict(dict)
    for name in os.listdir(os.path.join(ICONS, "kicad")):
        m = re.match(r"^(.+?)(_dark)?_(16|24|32|48|64)\.png$", name)
        if m:
            stems[m.group(1)][int(m.group(3))] = name
    return stems


def kicad_resolve(label, stems):
    lw = words(label)
    key = norm(label)
    if key in stems:
        return f"kicad/{pick_size(stems[key])}"
    alias = KICAD_ALIASES.get(label)
    if alias and alias in stems:
        return f"kicad/{pick_size(stems[alias])}"
    if len(lw) > 1:
        cands = []
        for name, sizes in stems.items():
            kw = words(name.replace("_", " "))
            if all(w in kw for w in lw) and len(kw) - len(lw) <= 1:
                cands.append((len(kw) - len(lw), len(name), name))
        if cands:
            return f"kicad/{pick_size(stems[sorted(cands)[0][2]])}"
    return ""


# ------------------------------------------------------------------ KNIME

def knime_index():
    slugs = json.load(open(os.path.join(DATA, "icons.json"), encoding="utf-8")).get("knime") or []
    return {s: meaning(s) for s in slugs}


def knime_resolve(label, slugs):
    alias = KNIME_ALIASES.get(label)
    if alias and alias in slugs:
        return f"knime/{alias}"
    lt = meaning(label)
    if not lt:
        return ""
    cands = []
    for name, tokens in slugs.items():
        if not lt <= tokens:
            continue
        extra = len(tokens - lt)
        if extra <= 2:
            pref = 0 if name.lower().endswith(".png") else 1 if name.lower().endswith(".gif") else 2
            cands.append((extra, pref, len(name), name))
    if cands:
        return f"knime/{sorted(cands)[0][3]}"
    return ""


# ------------------------------------------------------------------ отчёт

def run(dry_run=False):
    stats = {"before": {}, "after": {}, "resolved": {}, "reasons": {}}
    for product in ("ansys", "kicad", "knime"):
        path = os.path.join(DATA, "ribbon", f"{product}.json")
        if not os.path.exists(path):
            continue
        doc = json.load(open(path, encoding="utf-8"))
        buttons = []
        for app, app_data in (doc.get("apps") or {}).items():
            for tab in app_data.get("tabs") or []:
                for group in tab.get("groups") or []:
                    for button in group.get("buttons") or []:
                        buttons.append((app, button))
        before = sum(1 for _, b in buttons if b.get("icon"))
        resolved = defaultdict(int)
        rejected = defaultdict(int)
        if product == "ansys":
            by_label, cmds = ansys_index()
            resolver = lambda label, app=app: ansys_resolve(label, by_label, cmds, app)  # noqa: E731
        elif product == "kicad":
            stems = kicad_index()
            resolver = lambda label: kicad_resolve(label, stems)  # noqa: E731
        else:
            slugs = knime_index()
            resolver = lambda label: knime_resolve(label, slugs)  # noqa: E731
        for app, button in buttons:
            if button.get("icon"):
                continue
            ref = resolver(button.get("label", ""), app) if product == "ansys" else resolver(button.get("label", ""))
            if ref:
                button["icon"] = ref
                resolved[button.get("label", "")] += 1
            else:
                rejected[button.get("label", "")] += 1
        after = sum(1 for _, b in buttons if b.get("icon"))
        stats["before"][product] = before
        stats["after"][product] = after
        stats["resolved"][product] = len(resolved)
        stats["reasons"][product] = sorted(rejected)
        if not dry_run:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(doc, f, ensure_ascii=False, indent=1)
                f.write("\n")
    return stats


def report_text(stats):
    lines = ["# Отчёт taskmock_icons.py", "", "| продукт | было | стало | прибавка |", "|---|---|---|---|"]
    for product in ("ansys", "kicad", "knime"):
        b, a = stats["before"].get(product, 0), stats["after"].get(product, 0)
        lines.append(f"| {product} | {b} | {a} | +{a - b} |")
    lines.append("")
    for product in ("ansys", "kicad", "knime"):
        left = stats["reasons"].get(product) or []
        lines.append(f"## {product}: без иконки после прогона — {len(left)} уникальных подписей")
        if left:
            lines.append("Причина: в установленном наборе нет файла с таким именем команды.")
            lines.append("")
            lines.append(", ".join(f"«{x}»" for x in left[:60]) + (" …" if len(left) > 60 else ""))
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--report", default="")
    args = parser.parse_args(argv)
    stats = run(args.dry_run)
    text = report_text(stats)
    print(text)
    if args.report:
        os.makedirs(os.path.dirname(args.report), exist_ok=True)
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print("report:", args.report)
    if not args.dry_run:
        print("data/ribbon/*.json обновлены", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
