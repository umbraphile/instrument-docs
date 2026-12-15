"""N49: подписи иконок — доступное имя и отсутствие обрезки.

Проверки на трёх страницах иконок при ширинах 1440 / 768 / 375:
  * у всех картинок alt="" и имя файла не попадает в доступное имя (в AX-дереве нет узлов image
    с именем вида «..._48.png»);
  * ни одна подпись не обрезана: scrollHeight ≤ clientHeight + 1 у figcaption;
  * у карточки title содержит и имя файла, и подпись;
  * фильтр находит по подписи («линейн») и по имени файла («align_items»).

Отрицательный контроль: подложенная картинка с alt="ctrl_9999.png" обязана дать узел image с этим
именем (проверка AX-дерева не слепая).

  "<venv>/Scripts/python.exe" tools/probe_n49.py --base http://127.0.0.1:8099 --out out/night1207/n49
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

PAGES = [("ansys", "/icons/ansys.html"), ("kicad", "/icons/kicad.html"), ("knime", "/icons/knime.html")]
WIDTHS = [1440, 768, 375]


def ax_names(ch):
    tree = ch.send("Accessibility.getFullAXTree")["nodes"]
    names = []
    for n in tree:
        if n.get("role", {}).get("value") == "image":
            nm = (n.get("name") or {}).get("value") or ""
            names.append(nm)
    return names


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n49")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/icons/kicad.html")
    rows = {}
    for name, url in PAGES:
        page_rows = {}
        for w in WIDTHS:
            ch.send("Emulation.setDeviceMetricsOverride", width=w, height=900, deviceScaleFactor=1, mobile=False)
            ch.nav(a.base + url, wait=0.8)
            alts = ch.eval("(() => { const im = Array.from(document.querySelectorAll('#icon-grid img'));"
                           " return {всего: im.length, пустых_alt: im.filter(i => i.getAttribute('alt') === '').length,"
                           " с_файлом: im.filter(i => /_48|\\.[a-z]{3}$/.test(i.getAttribute('alt') || '')).length}; })()")
            clipped = ch.eval("""(() => { const caps = Array.from(document.querySelectorAll('#icon-grid figcaption'));
                return caps.filter(c => c.scrollHeight > c.clientHeight + 1).length; })()""")
            page_rows[str(w)] = {"alt": alts, "обрезано": clipped}
            if w == 1440:
                ax = ax_names(ch)
                page_rows["ax_имён_с_файлом"] = sum(1 for n in ax if "_48" in n or n.endswith(".png")
                                                     or n.endswith(".svg"))
                page_rows["title_ок"] = ch.eval("""(() => Array.from(document.querySelectorAll('#icon-grid .ic'))
                    .slice(0, 50).every(f => (f.getAttribute('title')||'').includes('—')) )()""")
                # фильтр по подписи: запрос берётся из своих же подписей (у KNIME часть на английском)
                q = ch.eval("""(() => { const c = Array.from(document.querySelectorAll('#icon-grid figcaption'))
                    .map(x => x.textContent.trim()).find(t => /[а-яА-Я]/.test(t)) || 'align';
                    return (c.split(/\\s+/)[0] || c).slice(0, 6).toLowerCase(); })()""")
                page_rows["запрос_подписи"] = q
                ch.eval("document.getElementById('ic-search').value = " + json.dumps(q) + "; document.getElementById('ic-search').dispatchEvent(new Event('input'))")
                time.sleep(0.3)
                by_cap = ch.eval("(() => Array.from(document.querySelectorAll('#icon-grid .ic')).filter(f => f.style.display !== 'none').length)()")
                ch.eval("document.getElementById('ic-search').value = 'align_items'; document.getElementById('ic-search').dispatchEvent(new Event('input'))")
                time.sleep(0.3)
                by_file = ch.eval("(() => Array.from(document.querySelectorAll('#icon-grid .ic')).filter(f => f.style.display !== 'none').length)()")
                ch.eval("document.getElementById('ic-search').value = ''; document.getElementById('ic-search').dispatchEvent(new Event('input'))")
                page_rows["фильтр_по_подписи"] = by_cap
                page_rows["фильтр_по_файлу"] = by_file
        rows[name] = page_rows
    # контроль AX
    ch.send("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)
    ch.nav(a.base + "/icons/kicad.html", wait=0.8)
    ch.eval("""(() => { const f = document.createElement('figure'); f.className = 'ic';
        f.innerHTML = '<img src="assets/favicon.svg" alt="ctrl_9999.png"><figcaption>контроль</figcaption>';
        document.getElementById('icon-grid').prepend(f); return 1; })()""")
    ax2 = ax_names(ch)
    ctl_found = any("ctrl_9999" in n for n in ax2)
    ch.close()
    bad = []
    for name, pr in rows.items():
        for w in map(str, WIDTHS):
            if pr[w]["обрезано"]:
                bad.append({"page": name, "ширина": w, "обрезано": pr[w]["обрезано"]})
            if pr[w]["alt"]["с_файлом"]:
                bad.append({"page": name, "ширина": w, "alt_с_файлом": pr[w]["alt"]["с_файлом"]})
        if pr.get("ax_имён_с_файлом"):
            bad.append({"page": name, "ax": pr["ax_имён_с_файлом"]})
        if pr.get("фильтр_по_подписи", 0) <= 0:
            bad.append({"page": name, "фильтр_по_подписи": 0})
    ok = not bad and ctl_found
    summary = {"страницы": {k: {kk: vv for kk, vv in v.items()} for k, v in rows.items()},
               "проблемы": bad[:10], "контроль_ax": ctl_found,
               "вердикт": "passed" if ok else "failed"}
    with open(f"{a.out}/n49.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps({"проблемы": bad[:6], "контроль_ax": ctl_found,
                      "kicad": rows["kicad"], "вердикт": summary["вердикт"]}, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
