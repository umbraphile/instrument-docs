"""OQ1: теснота подписей в макетах на узком экране (320 и 375 px).

Проверки для каждого элемента с текстом внутри макета:
  * правый край выходит за правый край ближайшего контейнера больше чем на 1 px;
  * текст обрезан своим же блоком (scrollWidth > clientWidth + 1 при overflow hidden/clip).

Отрицательный контроль: вставить в макет блок шириной 400 px при ширине 320 — проба обязана
показать выход.

Запуск:
  "<venv>/Scripts/python.exe" tools/probe_oq1.py --base http://127.0.0.1:8099 --out out/night1207/oq1
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

JS = r"""
(() => {
  const res = {cw: document.documentElement.clientWidth,
               docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
               over: [], clipped: []};
  const boxes = document.querySelectorAll('.mk2-mock, .mock, .winmock, .wb-mock');
  for (const b of boxes) {
    if (!b.getBoundingClientRect().width) continue;
    for (const el of b.querySelectorAll('*')) {
      const cs = getComputedStyle(el);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      const r = el.getBoundingClientRect();
      if (!r.width && !r.height) continue;
      const p = el.parentElement ? el.parentElement.getBoundingClientRect() : null;
      const txt = (el.childElementCount === 0 ? el.textContent : '').trim().slice(0, 40);
      if (p && r.right - p.right > 1 && txt) {
        res.over.push({tag: el.tagName.toLowerCase(), cls: (el.className || '').toString().slice(0, 40),
                       txt, over: Math.round(r.right - p.right)});
      }
      if ((cs.overflowX === 'hidden' || cs.overflowX === 'clip') && el.scrollWidth > el.clientWidth + 1 && txt) {
        res.clipped.push({tag: el.tagName.toLowerCase(), cls: (el.className || '').toString().slice(0, 40),
                          txt, by: el.scrollWidth - el.clientWidth});
      }
    }
  }
  res.overN = res.over.length; res.clippedN = res.clipped.length;
  return res;
})()
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/oq1")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    out = {}
    for w in (320, 375):
        ch.metrics(w, 900, True)
        for page in ("index.html", "products/kicad.html", "products/knime.html", "products/ansys.html"):
            ch.nav(a.base + "/" + page)
            r = ch.eval(JS)
            out[f"{w}:{page}"] = r
            print(f"{w:4d} {page:24s} overflow={r['docOverflow']:3d} over={r['overN']:3d} clipped={r['clippedN']:3d}")
            if r["overN"]:
                print("      примеры:", r["over"][:3])
    # отрицательный контроль
    ch.metrics(320, 900, True)
    ch.nav(a.base + "/products/kicad.html")
    ch.eval("""(() => { const b = document.querySelector('.mk2-mock');
        const d = document.createElement('div'); d.id = 'neg-oq1';
        d.style.cssText = 'width:400px;height:16px;background:red'; d.textContent = 'контроль';
        b.appendChild(d); return 1; })()""")
    neg = ch.eval(JS)
    ch.eval("(() => { const d = document.getElementById('neg-oq1'); if (d) d.remove(); return 1; })()")
    ch.close()
    total_over = sum(v["overN"] for v in out.values())
    total_clip = sum(v["clippedN"] for v in out.values())
    summary = {"ключей": len(out), "выходов": total_over, "обрезаний": total_clip,
               "контроль_поймал": neg["overN"] >= 1,
               "вердикт": "passed" if total_over == 0 and total_clip == 0 and neg["overN"] >= 1 else "failed"}
    with open(f"{a.out}/oq1.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "pages": out, "negative": neg}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
