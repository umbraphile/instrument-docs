"""OQ10: детерминизм сборки при разном PYTHONHASHSEED.

Собирает сайт три раза с сидами 1, 7, 13 и сравнивает sha256 контрольных файлов.
При расхождении печатает, какие файлы и чем отличаются (первая различающаяся строка).

  python tools/probe_oq10.py --out out/night1207/oq10
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["site/index.html", "site/products/kicad.html",
         "site/modules/knime/csv-reader.html", "site/assets/search.js"]


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/oq10")
    ap.add_argument("--seeds", default="1,7,13")
    a = ap.parse_args()
    os.makedirs(f"{a.out}", exist_ok=True)
    seeds = [s.strip() for s in a.seeds.split(",") if s.strip()]
    res = {}
    for seed in seeds:
        env = dict(os.environ, PYTHONHASHSEED=seed)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build_site.py")],
                           cwd=ROOT, env=env, capture_output=True, text=True, timeout=600)
        if r.returncode != 0:
            print("сборка упала", seed, r.stderr[-300:])
            return 2
        res[seed] = {f: sha(os.path.join(ROOT, f)) for f in FILES}
    diff = {}
    for f in FILES:
        vals = {s: res[s][f] for s in seeds}
        if len(set(vals.values())) > 1:
            diff[f] = vals
    summary = {"сиды": seeds, "файлов": len(FILES), "расхождений": len(diff),
               "вердикт": "passed" if not diff else "failed",
               "sha256": {f: res[seeds[0]][f][:16] for f in FILES}}
    with open(f"{a.out}/oq10.json", "w", encoding="utf-8") as fh:
        json.dump({"summary": summary, "by_seed": res, "diff": diff}, fh, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if not diff else 1


if __name__ == "__main__":
    sys.exit(main())
