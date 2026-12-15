"""N42: axe-core по всем 195 страницам.

Страницы перебираются из site/**/*.html, для каждой — инжект axe 4.10.2 и прогон wcag2a/wcag2aa/
best-practice. Пишется сводка: страниц, нарушений по уровням, список страниц с serious/critical.

Порог: serious 0 и critical 0 на всём сайте.

  "<venv>/Scripts/python.exe" tools/probe_n42.py --base http://127.0.0.1:8099 --out out/night1207/n42
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AXE = os.path.join(ROOT, "out", "night1207", "n41", "axe.min.js")
RUN = """(async () => {
  const res = await axe.run(document, {runOnly: {type: 'tag',
    values: ['wcag2a','wcag2aa','best-practice']}});
  return res.violations.map(v => ({id: v.id, impact: v.impact, nodes: v.nodes.length}));
})()"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n42")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    axe_src = open(AXE, encoding="utf-8").read()
    pages = sorted(os.path.relpath(p, os.path.join(ROOT, "site")).replace("\\", "/")
                   for p in glob.glob(os.path.join(ROOT, "site", "**", "*.html"), recursive=True))
    if a.limit:
        pages = pages[:a.limit]
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    # одинаковый вьюпорт и снятая анимация появления: axe на полупрозрачном тексте
    # (opacity < 1 во время reveal) даёт ложный color-contrast
    ch.send("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)
    offenders, counts = [], {"critical": 0, "serious": 0, "moderate": 0, "minor": 0}
    for i, rel in enumerate(pages, 1):
        ch.nav(f"{a.base}/{rel}", wait=0.35)
        ch.eval("(() => { document.querySelectorAll('.reveal').forEach(e => e.classList.add('in')); return 1; })()")
        time.sleep(0.05)
        ch.eval(axe_src)
        v = ch.eval(RUN) or []
        for x in v:
            counts[x["impact"]] = counts.get(x["impact"], 0) + 1
        hard = [x for x in v if x["impact"] in ("critical", "serious")]
        if hard:
            offenders.append({"page": rel, "rules": [(x["id"], x["impact"], x["nodes"]) for x in hard]})
        if i % 25 == 0:
            print(f"{i}/{len(pages)}: hard {len(offenders)}", flush=True)
    ch.close()
    summary = {"страниц": len(pages), "уровни": counts, "страниц_с_нарушениями": len(offenders),
               "вердикт": "passed" if counts["critical"] == 0 and counts["serious"] == 0 else "failed"}
    with open(f"{a.out}/n42.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "offenders": offenders[:40]}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for o in offenders[:8]:
        print(" ", o["page"], o["rules"][:3])
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
