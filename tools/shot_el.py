"""Снимок элемента страницы: используется для глазной проверки макетов.

  "<venv>/Scripts/python.exe" tools/shot_el.py --url ... --sel "#kicad-mock" --out out/night1207/f5/kicad_mock.png
"""
from __future__ import annotations

import argparse
import base64
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--sel", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pad", type=int, default=8)
    a = ap.parse_args()
    ch = Chrome(width=1400, height=1000)
    ch.connect(a.url)
    ch.metrics(1400, 1000)
    ch.eval(f"(() => {{ const e = document.querySelector('{a.sel}'); e.scrollIntoView({{block:'center'}}); return 1; }})()")
    time.sleep(0.4)
    rect = ch.eval(f"""(() => {{ const r = document.querySelector('{a.sel}').getBoundingClientRect();
        return {{x: r.left, y: r.top, width: r.width, height: r.height}}; }})()""")
    clip = {"x": max(0, rect["x"] - a.pad), "y": max(0, rect["y"] - a.pad),
            "width": min(rect["width"] + 2 * a.pad, 1400), "height": min(rect["height"] + 2 * a.pad, 1000),
            "scale": 1}
    data = ch.send("Page.captureScreenshot", format="png", clip=clip, captureBeyondViewport=True)["data"]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "wb") as f:
        f.write(base64.b64decode(data))
    print(a.out, int(rect["width"]), "x", int(rect["height"]))
    ch.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
