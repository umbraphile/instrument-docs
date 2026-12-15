"""N41: аудит доступности движком axe-core (4.10.2, локальная копия).

Шесть страниц (главная, продукт, модуль, иконки, сравнение, игра) прогоняются axe с набором
wcag2a + wcag2aa + best-practice. Считаются нарушения уровней serious и critical.

Порог приёмки: serious 0 и critical 0 на всех страницах; moderate/minor выводятся числом.

Отрицательный контроль: страница с <img> без alt и кнопкой без подписи обязана дать нарушения.

  "<venv>/Scripts/python.exe" tools/probe_n41.py --base http://127.0.0.1:8099 --out out/night1207/n41
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

PAGES = [("index", "/index.html"), ("product", "/products/ansys.html"),
         ("module", "/modules/ansys/fluent.html"), ("icons", "/icons/kicad.html"),
         ("compare", "/compare.html"), ("game", "/play/kicad.html")]
AXE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "out", "night1207", "n41", "axe.min.js")
RUN = """(async () => {
  const res = await axe.run(document, {runOnly: {type: 'tag',
    values: ['wcag2a','wcag2aa','best-practice']}});
  return res.violations.map(v => ({id: v.id, impact: v.impact, nodes: v.nodes.length,
                                   help: v.help}));
})()"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n41")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    axe_src = open(AXE, encoding="utf-8").read()
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    rows = {}
    for name, url in PAGES:
        ch.nav(a.base + url, wait=1.0)
        ch.eval(axe_src)
        time.sleep(0.2)
        v = ch.eval(RUN)
        rows[name] = v
    # контроль: подложенная страница с пороками
    ch.nav(a.base + "/index.html", wait=0.6)
    ch.eval("""(() => {
      const box = document.createElement('div'); box.id = 'ctl-bad';
      box.innerHTML = '<img src="assets/favicon.svg"><button></button><input>';
      document.body.appendChild(box); return 1; })()""")
    ch.eval(axe_src)
    time.sleep(0.2)
    ctl = ch.eval(RUN)
    ch.close()
    sev = {}
    for name, v in rows.items():
        sev[name] = {i: sum(1 for x in v if x["impact"] == i) for i in
                     ("critical", "serious", "moderate", "minor")}
    total_crit = sum(s["critical"] for s in sev.values())
    total_ser = sum(s["serious"] for s in sev.values())
    ctl_hits = sum(1 for x in ctl if x["impact"] in ("critical", "serious"))
    summary = {"по_страницам": sev, "critical": total_crit, "serious": total_ser,
               "moderate": sum(s["moderate"] for s in sev.values()),
               "minor": sum(s["minor"] for s in sev.values()),
               "контроль_нашёл": ctl_hits,
               "детали": {k: v[:8] for k, v in rows.items() if v},
               "вердикт": "passed" if total_crit == 0 and total_ser == 0 and ctl_hits >= 1 else "failed"}
    with open(f"{a.out}/n41.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: summary[k] for k in ("по_страницам", "critical", "serious", "moderate",
                                              "minor", "контроль_нашёл", "вердикт")},
                     ensure_ascii=False, indent=1))
    for name, v in rows.items():
        if v:
            print(name, [(x["id"], x["impact"], x["nodes"]) for x in v][:6])
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
