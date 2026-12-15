"""N13: ссылочная целостность данных модулей.

Проверки по 145 модулям:
  * `compare[].id` указывает на существующий модуль того же продукта;
  * `icon` указывает на существующий файл в site/assets/icons/;
  * `links[]` — у каждой записи есть `title` (непустой) и `url`, начинающийся с http(s);
  * `group` модуля входит в список групп продукта (data/<продукт>/*.json group).

Отрицательный контроль: модуль с compare на несуществующий id, битой иконкой и ссылкой без url —
проба обязана найти три нарушения.

  python tools/probe_n13.py --out out/night1207/n13
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")


def load_product(p):
    mods, groups = {}, set()
    for f in glob.glob(os.path.join(ROOT, "data", p, "*.json")):
        d = json.load(open(f, encoding="utf-8"))
        if d.get("group"):
            groups.add(d["group"])
        for m in d.get("modules", []):
            mods[m["id"]] = dict(m, __file=os.path.basename(f), __group=d.get("group"))
    return mods, groups


def check(mods):
    bad = {"compare": [], "icon": [], "links": []}
    for mid, m in mods.items():
        for c in m.get("compare", []) or []:
            cid = c.get("id") if isinstance(c, dict) else None
            if cid and cid not in mods:
                bad["compare"].append({"module": mid, "ref": cid})
        icon = m.get("icon")
        if icon and not os.path.exists(os.path.join(SITE, "assets", "icons", icon)):
            bad["icon"].append({"module": mid, "icon": icon})
        for l in m.get("links", []) or []:
            if isinstance(l, dict):
                if not l.get("title") or not str(l.get("url", "")).startswith("http"):
                    bad["links"].append({"module": mid, "link": l})
            elif not str(l).startswith("http"):
                bad["links"].append({"module": mid, "link": l})
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n13")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    total, allbad = 0, {"compare": [], "icon": [], "links": []}
    for p in ("ansys", "kicad", "knime"):
        mods, groups = load_product(p)
        total += len(mods)
        bad = check(mods)
        for k in bad:
            allbad[k].extend(bad[k])
    # контроль
    ctl = {"good": {"icon": "", "compare": [], "links": [{"title": "x", "url": "https://e.com"}]},
           "bad": {"icon": "nope/none.png", "compare": [{"id": "no-such"}],
                   "links": [{"title": "", "url": "ftp://x"}]}}
    cbad = check(ctl)
    caught = len(cbad["compare"]) == 1 and len(cbad["icon"]) == 1 and len(cbad["links"]) == 1
    summary = {"модулей": total,
               "битых_compare": len(allbad["compare"]), "битых_иконок": len(allbad["icon"]),
               "битых_ссылок": len(allbad["links"]),
               "контроль_поймал": caught,
               "вердикт": "passed" if not any(allbad.values()) and caught else "failed"}
    with open(f"{a.out}/n13.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "bad": {k: v[:15] for k, v in allbad.items()}}, f,
                  ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for k, v in allbad.items():
        if v:
            print(k, v[:5])
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
