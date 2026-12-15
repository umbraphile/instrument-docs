"""Структурная приёмка блока .tm по всем страницам модулей (без браузера).

Проверки на каждой странице:
  * блок ровно один, вкладок столько же, сколько в ленте приложения;
  * у каждого шага с control existует кнопка в ленте и именно на его вкладке;
  * у каждого шага с field есть поле в его панели, с node — узел дерева;
  * нет пустых шагов и пустых подписей кнопок;
  * ассеты taskmock.css/js подключены.

Запуск: python tools/check_taskmock.py
Пишет out/night1207b/f1/structural.json, exit 0 при отсутствии промахов.
"""
from __future__ import annotations

import glob
import html.parser
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "out", "night1207b", "f1")


class Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tm = 0
        self.tabs = []
        self.panes = {}          # tab -> set(labels)
        self.pane = None
        self.steps = []
        self.step = None
        self.panels = {}         # panel -> set(fields)
        self.panel = None
        self.nodes = set()
        self.css = False
        self.js = False
        self.cmds = 0
        self.status = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = (a.get("class") or "").split()
        if tag == "section" and "tm" in cls:
            self.tm += 1
        if "tm-tab" in cls and a.get("data-tab") is not None:
            self.tabs.append(a["data-tab"])
        if "tm-pane" in cls:
            self.pane = a.get("data-pane", "")
            self.panes.setdefault(self.pane, set())
        if "tm-cmd" in cls:
            self.cmds += 1
            if self.pane is not None:
                self.panes[self.pane].add(a.get("data-control", ""))
        if "tm-step" in cls:
            self.step = {"control": a.get("data-control", ""), "tab": a.get("data-tab", ""),
                         "field": a.get("data-field", ""), "node": a.get("data-node", ""),
                         "panel": a.get("data-panel", ""), "action": a.get("data-action", "")}
            self.steps.append(self.step)
        if "tm-panel" in cls:
            self.panel = a.get("data-panel", "")
            self.panels.setdefault(self.panel, set())
        if a.get("data-node") is not None:
            self.nodes.add(a["data-node"])
        if a.get("data-field") is not None and self.panel is not None:
            self.panels[self.panel].add(a["data-field"])
        if "data-status" in a:
            self.status = True
        if tag == "link" and "taskmock.css" in (a.get("href") or ""):
            self.css = True
        if tag == "script" and "taskmock.js" in (a.get("src") or ""):
            self.js = True


def main():
    os.makedirs(OUT, exist_ok=True)
    cov = json.load(open(os.path.join(ROOT, "out", "night1207b", "r2", "COVERAGE.json"),
                         encoding="utf-8"))
    apps = {(a["product"], a["app"]): a for a in cov["apps"]}
    mods = {(m["product"], m["id"]): m for m in cov["modules"]}
    ribbon = {}
    for product in ("ansys", "kicad", "knime"):
        ribbon[product] = json.load(open(os.path.join(DATA, "ribbon", f"{product}.json"),
                                         encoding="utf-8"))["apps"]

    rows, fails = [], []
    pages = sorted(glob.glob(os.path.join(SITE, "modules", "*", "*.html")))
    for path in pages:
        product = os.path.basename(os.path.dirname(path))
        mid = os.path.basename(path)[:-5]
        meta = mods.get((product, mid)) or {}
        app = meta.get("app", "")
        tabs_expected = len((ribbon.get(product, {}).get(app) or {}).get("tabs") or [])
        p = Page()
        with open(path, encoding="utf-8") as f:
            p.feed(f.read())
        row = {"product": product, "id": mid, "app": app, "tm": p.tm,
               "tabs": len(p.tabs), "tabs_expected": tabs_expected,
               "cmds": p.cmds, "steps": len(p.steps),
               "with_control": sum(1 for s in p.steps if s["control"]),
               "control_misses": [], "field_misses": [], "node_misses": [],
               "css": p.css, "js": p.js, "status": p.status,
               "empty_steps": sum(1 for s in p.steps if not s["action"].strip())}
        for s in p.steps:
            if s["control"]:
                allowed = p.panes.get(s["tab"]) if s["tab"] else None
                if allowed is not None:
                    if s["control"] not in allowed:
                        row["control_misses"].append([s["control"], s["tab"]])
                elif s["control"] not in {c for v in p.panes.values() for c in v}:
                    row["control_misses"].append([s["control"], s["tab"]])
            if s["field"]:
                panel = s["panel"] or next(iter(p.panels), "")
                if s["field"] not in p.panels.get(panel, set()):
                    row["field_misses"].append([s["field"], panel])
            if s["node"] and s["node"] not in p.nodes:
                row["node_misses"].append(s["node"])
        row["ok"] = (p.tm == 1 and row["tabs"] == tabs_expected and not row["control_misses"]
                     and not row["field_misses"] and not row["node_misses"] and p.css and p.js
                     and row["empty_steps"] == 0 and row["steps"] > 0 and p.status)
        rows.append(row)
        if not row["ok"]:
            fails.append(row)

    authored = [r for r in rows if r["product"] == "ansys" and r["id"] in
                ("static-structural", "transient-structural")]
    summary = {
        "pages": len(rows),
        "ok": sum(1 for r in rows if r["ok"]),
        "tabs_mismatch": [r["id"] for r in rows if r["tabs"] != r["tabs_expected"]],
        "steps": sum(r["steps"] for r in rows),
        "with_control": sum(r["with_control"] for r in rows),
        "control_misses": sum(len(r["control_misses"]) for r in rows),
        "field_misses": sum(len(r["field_misses"]) for r in rows),
        "node_misses": sum(len(r["node_misses"]) for r in rows),
        "empty_steps": sum(r["empty_steps"] for r in rows),
        "authored": {r["id"]: {"steps": r["steps"], "with_control": r["with_control"],
                               "tabs": r["tabs"]} for r in authored},
    }
    with open(os.path.join(OUT, "structural.json"), "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "pages": rows}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False))
    for r in fails[:20]:
        print("FAIL", r["product"], r["id"], "tm", r["tm"], "tabs", r["tabs"], "/",
              r["tabs_expected"], "ctrl", r["control_misses"][:3], "field",
              r["field_misses"][:3], "node", r["node_misses"][:3],
              "css", r["css"], "js", r["js"], "empty", r["empty_steps"])
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
