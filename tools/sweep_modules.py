"""Обход всех страниц модулей: ошибки JS и горизонтальный перелив.

Запуск: <venv>/Scripts/python.exe tools/sweep_modules.py --base http://127.0.0.1:8099 --out out/n1212/sweep
"""
import argparse, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--base", default="http://127.0.0.1:8099")
ap.add_argument("--out", default="out/n1212/sweep")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)

root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "site", "modules")
pages = []
for prod in sorted(os.listdir(root)):
    d = os.path.join(root, prod)
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith(".html"):
                pages.append(f"modules/{prod}/{f}")

ch = Chrome()
ch.connect(a.base + "/index.html")
ch.send("Page.enable")
ch.send("Runtime.enable")
ch.send("Emulation.setDeviceMetricsOverride", width=1366, height=768, deviceScaleFactor=1, mobile=False)
# Считаем ошибки на каждой новой странице.
ch.send("Page.addScriptToEvaluateOnNewDocument",
        source="window.__errs=[];addEventListener('error',e=>window.__errs.push(String(e.message)));"
               "addEventListener('unhandledrejection',e=>window.__errs.push('rej:'+String(e.reason)));")

bad, rows = [], 0
for u in pages:
    ch.send("Page.bringToFront")
    ch.nav(a.base + "/" + u, wait=0.35)
    r = ch.eval("(()=>({ov:document.documentElement.scrollWidth-document.documentElement.clientWidth,"
                "errs:(window.__errs||[]).length, first:(window.__errs||[])[0]||''}))()")
    rows += 1
    if r["ov"] > 2 or r["errs"]:
        bad.append({"page": u, **r})
    if rows % 40 == 0:
        print(rows, "из", len(pages), "плохих", len(bad), flush=True)

ch.close()
res = {"страниц": rows, "плохих": len(bad), "список": bad}
json.dump(res, open(os.path.join(a.out, "sweep.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: res[k] for k in ("страниц", "плохих")}, ensure_ascii=False))
sys.exit(0 if not bad else 1)
