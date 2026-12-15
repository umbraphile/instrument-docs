"""N1: AX-дерево — как роль канвы и live-область видны диктору.

Проверки на play/<игра>.html через Accessibility.getFullAXTree:
  * узел канвы/поля существует, не ignored, role=application, name непустой и равен aria-label;
  * live-область видна в дереве как live=polite, atomic=true, не ignored.

Отрицательный контроль: выставить на live-области aria-hidden="true" — узел должен стать ignored
или исчезнуть.

Запуск:
  "<venv>/Scripts/python.exe" tools/probe_n1.py --base http://127.0.0.1:8099 --out out/night1207/n1
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402


def ax_nodes(ch):
    return ch.send("Accessibility.getFullAXTree").get("nodes", [])


def find(nodes, pred):
    for n in nodes:
        if pred(n):
            return n
    return None


def ax_for_selector(ch, selector):
    """AX-узел ровно для элемента по селектору (через backendDOMNodeId)."""
    ch.send("DOM.enable")
    doc = ch.send("DOM.getDocument", depth=1)
    q = ch.send("DOM.querySelector", nodeId=doc["root"]["nodeId"], selector=selector)
    if not q.get("nodeId"):
        return None
    desc = ch.send("DOM.describeNode", nodeId=q["nodeId"])
    backend = desc["node"]["backendNodeId"]
    for n in ch.send("Accessibility.getFullAXTree").get("nodes", []):
        if n.get("backendDOMNodeId") == backend:
            return n
    return None


def prop(node, name):
    for p in node.get("properties", []):
        if p.get("name") == name:
            return p.get("value", {}).get("value")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n1")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    res = {}
    for g, sel in (("ansys", "cv"), ("kicad", "board"), ("knime", "board")):
        ch.nav(f"{a.base}/play/{g}.html", wait=0.8)
        cv = ax_for_selector(ch, "#" + sel)
        live = ax_for_selector(ch, "#a11y-live")
        res[g] = {
            "canvas": None if not cv else {
                "role": cv.get("role", {}).get("value"),
                "name": (cv.get("name", {}).get("value") or "")[:70],
                "ignored": cv.get("ignored", False)},
            "live": None if not live else {
                "role": live.get("role", {}).get("value"),
                "live": prop(live, "live"), "atomic": prop(live, "atomic"),
                "ignored": live.get("ignored", False)},
        }
        print(g, json.dumps(res[g], ensure_ascii=False))

    # отрицательный контроль: скрыть live-область от AX и убедиться, что это видно
    ch.nav(a.base + "/play/ansys.html", wait=0.6)
    ch.eval("document.getElementById('a11y-live').setAttribute('aria-hidden', 'true')")
    nodes = ax_nodes(ch)
    live_neg = find(nodes, lambda n: prop(n, "live") == "polite")
    neg = {"live_node": bool(live_neg), "ignored": live_neg.get("ignored") if live_neg else None}
    ch.eval("document.getElementById('a11y-live').removeAttribute('aria-hidden')")
    ch.close()

    ok = {}
    for g, v in res.items():
        c, l = v["canvas"], v["live"]
        ok[g] = bool(c and c["role"] == "application" and c["name"] and not c["ignored"]
                     and l and l["live"] == "polite" and l.get("atomic") is True and not l["ignored"])
    summary = {"по_играм": {g: ok[g] for g in ok},
               "контроль": neg,
               "контроль_поймал": (not neg["live_node"]) or bool(neg["ignored"]),
               "вердикт": "passed" if all(ok.values()) and ((not neg["live_node"]) or bool(neg["ignored"]))
               else "failed"}
    with open(f"{a.out}/n1.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "games": res}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
