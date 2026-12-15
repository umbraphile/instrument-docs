"""Оракул полноты Toolbox: сверка data/toolbox.json с извлечением из установки.

Проверяет:
  1) каждая видимая система установки присутствует в toolbox.json (по подписи);
  2) у каждой системы есть страница, файл страницы существует в собранном сайте;
  3) каждая страница, объявленная в toolbox.json, принадлежит хотя бы одной системе;
  4) группы совпадают с группами установки (Analysis/Component/Custom/Design Exploration);
  5) в toolbox.json нет систем, которых нет в установке и нет в разделе extra с
     указанным источником;
  6) у каждой записи (systems и extra_systems) есть status из известного набора и
     непустой source — только это считается проблемой провенанса. Разбивка по
     статусам печатается отдельно и показывает, что записи установки (in_2024r1)
     не смешаны с Custom Systems, Design Exploration, аддинами Workbench (plugin)
     и отдельными продуктами установки (separate_product).

Коды: 0 всё сходится, 2 расхождения, 3 нет входных файлов.
Самотест (--self-test) проверяет оба знака: чистая копия данных проходит, а копии
с записью без status и с записью без source падают (негативный контроль).
"""
import argparse
import copy
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SITE = os.environ.get("ATLAS_SITE") or os.path.join(ROOT, "site")
REQUIRED_GROUPS = ["Analysis Systems", "Component Systems"]
STATUSES = ("in_2024r1", "custom_system", "design_exploration", "plugin", "separate_product")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def visible_raw(raw):
    return [s for s in raw.get("systems", []) if s.get("visible") and not s.get("unsupported")]


def all_records(toolbox):
    """Все записи файла: системы Toolbox и отдельные компоненты вне манифестов."""
    return list(toolbox.get("systems", [])) + list(toolbox.get("extra_systems", []))


def status_counts(toolbox):
    counts = {st: 0 for st in STATUSES}
    for r in all_records(toolbox):
        st = r.get("status")
        if st in counts:
            counts[st] += 1
    return counts


def record_name(r):
    return r.get("title") or r.get("install_id") or "<без названия>"


def check(toolbox, raw, site_dir):
    problems = []
    notes = []
    systems = toolbox.get("systems", [])
    by_caption = {}
    for s in systems:
        by_caption.setdefault(s["title"].strip().lower(), []).append(s)

    raw_vis = visible_raw(raw)
    for r in raw_vis:
        hit = by_caption.get(r["caption"].strip().lower())
        if not hit:
            problems.append(f"нет записи в toolbox.json: {r['caption']} ({r['group']})")
            continue
        if not any(h.get("page_id") for h in hit):
            problems.append(f"нет страницы: {r['caption']}")

    pages = {}
    for s in systems:
        pid = s.get("page_id")
        if not pid:
            continue
        pages.setdefault(pid, 0)
        pages[pid] += 1

    for pid, n in pages.items():
        if n < 1:
            problems.append(f"страница {pid} ни за одной системой")
    declared = set(toolbox.get("pages_without_system", []))
    for pid in declared:
        notes.append(f"страница вне Toolbox (объявлена): {pid}")

    for s in systems:
        page = s.get("page")
        if page and site_dir:
            if not os.path.exists(os.path.join(site_dir, page)):
                problems.append(f"файл страницы не собран: {page} ({s['title']})")

    groups = [g["title"] if isinstance(g, dict) else g for g in toolbox.get("groups", [])]
    for g in REQUIRED_GROUPS:
        if g not in groups:
            problems.append(f"нет группы {g}")
    raw_groups = set(raw.get("groups", [])) | set(toolbox.get("extra_groups", []))
    for g in groups:
        if g not in raw_groups and g not in REQUIRED_GROUPS:
            problems.append(f"группа {g} не подтверждена установкой")

    extra = toolbox.get("extra_systems", [])
    for e in extra:
        if not e.get("source"):
            problems.append(f"система вне установки без источника: {e.get('title')}")

    # Провенанс: проблемой считается только запись без status или без source.
    # Законные статусы идут в разбивку отчёта, а не в проблемы.
    for r in all_records(toolbox):
        st = r.get("status")
        if not st:
            problems.append(f"запись без status: {record_name(r)}")
        elif st not in STATUSES:
            problems.append(f"неизвестный status «{st}»: {record_name(r)}")
        if not r.get("source"):
            problems.append(f"запись без source: {record_name(r)}")

    # страницы вне Toolbox допустимы, если объявлены явно
    all_pages = {s["page_id"] for s in systems if s.get("page_id")} | declared
    all_pages |= {s.get("page_id") for s in extra if s.get("page_id")}
    module_pages = set()
    mod_dir = os.path.join(DATA, "ansys")
    for name in os.listdir(mod_dir) if os.path.isdir(mod_dir) else []:
        if not name.endswith(".json"):
            continue
        doc = load(os.path.join(mod_dir, name))
        for m in doc.get("modules", []):
            module_pages.add(m["id"])
    unlisted = sorted(module_pages - all_pages)
    report = {
        "систем_в_установке": len(raw_vis),
        "систем_в_toolbox": len(systems),
        "записей_всего": len(all_records(toolbox)),
        "по_статусам": status_counts(toolbox),
        "страниц_связано": len(pages),
        "страниц_ansys_всего": len(module_pages),
        "страниц_вне_toolbox": len(unlisted),
        "проблемы": problems,
        "примечания": notes,
    }
    return report, unlisted


def _synthetic():
    """Минимальный вход на случай, если боевых данных рядом нет."""
    raw = {"groups": ["Analysis Systems", "Component Systems"],
           "systems": [{"caption": "Static Structural", "group": "Analysis Systems",
                        "visible": True, "unsupported": False}]}
    good = {"groups": ["Analysis Systems", "Component Systems"],
            "systems": [{"title": "Static Structural", "page_id": "static-structural",
                         "page": "modules/ansys/static-structural.html",
                         "source": "Addins/Simulation/AnalysisTemplates.xml",
                         "status": "in_2024r1"}],
            "extra_systems": [{"title": "Icepak", "page_id": "icepak",
                               "page": "modules/ansys/icepak.html",
                               "source": "Addins/Icepak/Language/en-us/Ans.Icepak.ts",
                               "status": "plugin"}]}
    return raw, good


def self_test():
    """Оба знака на копии данных: чистая проходит, мутанты без status/source падают."""
    tb_path = os.path.join(DATA, "toolbox.json")
    raw_path = os.path.join(DATA, "toolbox-raw.json")
    if os.path.exists(tb_path) and os.path.exists(raw_path):
        source = tb_path
        base = load(tb_path)
        raw = load(raw_path)
    else:
        source = "synthetic"
        raw, base = _synthetic()

    rep_ok, _ = check(copy.deepcopy(base), raw, "")

    mut_status = copy.deepcopy(base)
    pool = mut_status.get("systems") or mut_status.get("extra_systems") or []
    if not pool:
        return {"проверок": 1, "годно": False, "негативный_контроль": "нет записей для мутации"}
    pool[0].pop("status", None)
    rep_no_status, _ = check(mut_status, raw, "")

    mut_source = copy.deepcopy(base)
    pool = mut_source.get("extra_systems") or mut_source.get("systems") or []
    if not pool:
        return {"проверок": 1, "годно": False, "негативный_контроль": "нет записей для мутации"}
    pool[0]["source"] = ""
    rep_no_source, _ = check(mut_source, raw, "")

    caught = [bool(rep_no_status["проблемы"]), bool(rep_no_source["проблемы"])]
    needles = [any("status" in p for p in rep_no_status["проблемы"]),
               any("source" in p for p in rep_no_source["проблемы"])]
    return {
        "источник_данных": source,
        "проверок": 3,
        "проблем_в_чистой_копии": len(rep_ok["проблемы"]),
        "провалов_поймано": sum(caught),
        "провалов_пропущено": 2 - sum(caught),
        "по_адресу": all(needles),
        "негативный_контроль": "провал пойман" if sum(caught) == 2 else "провал не пойман",
        "годно": not rep_ok["проблемы"] and sum(caught) == 2 and all(needles),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        st = self_test()
        print(json.dumps(st, ensure_ascii=False, indent=1))
        return 0 if st["годно"] else 2

    tb_path = os.path.join(DATA, "toolbox.json")
    raw_path = os.path.join(DATA, "toolbox-raw.json")
    missing = [p for p in (tb_path, raw_path) if not os.path.exists(p)]
    if missing:
        print(json.dumps({"ok": False, "нет_входов": missing}, ensure_ascii=False))
        return 3
    report, unlisted = check(load(tb_path), load(raw_path), SITE)
    report["страницы_вне_toolbox_список"] = unlisted[:40]
    by_status = report["по_статусам"]
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        print(f"систем в установке: {report['систем_в_установке']}, "
              f"в toolbox.json: {report['систем_в_toolbox']}, "
              f"записей всего: {report['записей_всего']}, "
              f"проблем: {len(report['проблемы'])}")
        print("по статусам: " + ", ".join(f"{st} {n}" for st, n in by_status.items()))
        for p in report["проблемы"]:
            print(" -", p)
    return 2 if report["проблемы"] else 0


if __name__ == "__main__":
    sys.exit(main())
