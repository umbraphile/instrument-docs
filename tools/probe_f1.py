"""F1: адаптив новых блоков на 375/768/1440.

Проверки на каждой ширине и странице:
  A. переполнение документа: scrollWidth - clientWidth
  B. элементы, чей правый край выходит за вьюпорт и НЕ обрезан предком
  C. макеты: правый край самого широкого потомка против правого края карточки
  D. интерактив главной: вкладки пикера и вкладки макета открыты и измерены

Отрицательный контроль: вставляет div шириной 2000 px и требует B >= 1.

Запуск:
  "<venv>/Scripts/python.exe" tools/probe_f1.py --base http://127.0.0.1:8099 --out out/night1207/r1
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

PAGES = [
    "index.html", "products/ansys.html", "products/kicad.html", "products/knime.html",
    "play/ansys.html", "play/kicad.html", "play/knime.html",
    "modules/ansys/acoustics.html", "modules/kicad/eeschema.html", "modules/knime/csv-reader.html",
]

JS = r"""
(() => {
  const cw = document.documentElement.clientWidth;
  const sw = document.documentElement.scrollWidth;
  const clippedBy = (el) => {
    let p = el.parentElement, d = 0;
    while (p && d < 40) {
      const cs = getComputedStyle(p);
      if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible')
        return p.tagName.toLowerCase() + '.' + (p.className || '').toString().split(' ')[0];
      p = p.parentElement; d++;
    }
    return null;
  };
  const real = [], inner = {};
  for (const el of document.querySelectorAll('body *')) {
    const cs = getComputedStyle(el);
    if (cs.position === 'fixed' || cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (!r.width && !r.height) continue;
    if (r.right > cw + 1) {
      const c = clippedBy(el);
      if (c) inner[c] = (inner[c] || 0) + 1;
      else real.push({tag: el.tagName.toLowerCase(), cls: (el.className||'').toString().slice(0,50),
                      right: Math.round(r.right)});
    }
  }
  const mocks = [];
  for (const box of document.querySelectorAll('.mk2-mock, .mk-card, .mock, .wb-mock')) {
    const br = box.getBoundingClientRect();
    if (br.width === 0 && br.height === 0) continue;  // скрытая панель
    let worst = 0, who = '';
    for (const ch of box.querySelectorAll('*')) {
      const r = ch.getBoundingClientRect();
      if (!r.width && !r.height) continue;
      const over = r.right - br.right;
      if (over > worst) { worst = over; who = ch.tagName.toLowerCase() + '.' + (ch.className||'').toString().slice(0,40); }
    }
    mocks.push({id: box.id || '', cls: (box.className||'').toString().slice(0,40),
                left: Math.round(br.left), right: Math.round(br.right),
                worstOver: Math.round(worst), who});
  }
  const tabs = Array.from(document.querySelectorAll('.pk-tab, .mk2-tab')).map(b => b.textContent.trim().slice(0,20));
  return {cw, sw, overflow: sw - cw, realN: real.length, real: real.slice(0,10), inner, mocks, tabs};
})()
"""


def click_all(ch, sel):
    n = ch.eval(f"document.querySelectorAll('{sel}').length")
    seen = []
    for i in range(n):
        ch.eval(f"(() => {{ const a = document.querySelectorAll('{sel}'); if (a[{i}]) a[{i}].click(); return 1; }})()")
        ch.eval("new Promise(r => setTimeout(r, 250))")
        seen.append(ch.eval(JS))
    return seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/r1")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    rows, worst = [], 0
    for w in (375, 768, 1440):
        ch.metrics(w, 900, w < 500)
        for p in PAGES:
            ch.nav(f"{a.base}/{p}")
            m = ch.eval(JS)
            m.update({"w": w, "page": p})
            rows.append(m)
            worst = max(worst, m["overflow"], m["realN"])
            print(f"{w:5d} {p:34s} doc_overflow={m['overflow']:3d} real={m['realN']:3d} mocks={len(m['mocks'])}")
            if p == "index.html" and w in (375, 1440):
                for i, st in enumerate(click_all(ch, ".pk-tab")):
                    st.update({"w": w, "page": p, "state": f"pk-tab#{i}"})
                    rows.append(st)
                    print(f"       pk-tab#{i}: overflow={st['overflow']} real={st['realN']}")
                for i, st in enumerate(click_all(ch, ".mk2-tab")):
                    st.update({"w": w, "page": p, "state": f"mk2-tab#{i}"})
                    rows.append(st)
                    worst = max(worst, st["overflow"], st["realN"])
                    print(f"       mk2-tab#{i}: overflow={st['overflow']} real={st['realN']} mocks={len(st['mocks'])} worstOver={max([x['worstOver'] for x in st['mocks']] or [0])}")
                ch.shot(f"{a.out}/index_{w}.png")
        # скриншоты основных страниц
    for p in ("products/kicad.html", "products/knime.html"):
        ch.metrics(375, 900, True)
        ch.nav(f"{a.base}/{p}")
        ch.shot(f"{a.out}/{p.replace('/', '_')}_375.png")

    # отрицательный контроль: подложить блок вдвое шире окна
    ch.metrics(375, 900, True)
    ch.nav(f"{a.base}/index.html")
    ch.eval("(() => { const d=document.createElement('div'); d.id='neg-ctl'; d.style.cssText='width:2000px;height:10px;background:red'; document.body.appendChild(d); return 1; })()")
    neg = ch.eval(JS)
    ch.eval("document.getElementById('neg-ctl').remove()")
    ch.close()

    mock_over = max([x["worstOver"] for r in rows for x in r["mocks"]] or [0])
    summary = {
        "rows": len(rows),
        "doc_overflow_max": max(r["overflow"] for r in rows),
        "real_overflow_max": max(r["realN"] for r in rows),
        "mock_over_max_px": mock_over,
        "negative_control_real": neg["realN"],
        "negative_control_caught": neg["realN"] >= 1,
        "verdict": "passed" if (max(r["overflow"] for r in rows) == 0 and max(r["realN"] for r in rows) == 0 and mock_over <= 0 and neg["realN"] >= 1) else "failed",
    }
    with open(f"{a.out}/f1.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "rows": rows}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["verdict"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
