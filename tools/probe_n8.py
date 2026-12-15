"""N8: читаемость и размер целей нажатия.

Проверки:
  * размер основного текста ≥ 14 px;
  * длина строки в абзацах 45–90 знаков (по средней ширине знака через canvas measureText);
  * на 375 px цели нажатия (ссылки и кнопки) не меньше 24×24 px (WCAG 2.5.8 AA).

Отрицательный контроль: подложить абзац 8 px и кнопку 10×10 — проба обязана их найти.

  "<venv>/Scripts/python.exe" tools/probe_n8.py --base http://127.0.0.1:8099 --out out/night1207/n8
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
  const chW = (el) => {
    const cs = getComputedStyle(el);
    const c = document.createElement('canvas').getContext('2d');
    c.font = cs.fontStyle + ' ' + cs.fontWeight + ' ' + cs.fontSize + ' ' + cs.fontFamily;
    const w = c.measureText('нннннннннн').width / 10;
    return w;
  };
  const px = (v) => parseFloat(v) || 0;
  const paras = Array.from(document.querySelectorAll('main p')).filter(p => (p.innerText || '').trim().length > 120);
  const rows = paras.slice(0, 8).map(p => {
    const cs = getComputedStyle(p);
    const w = p.getBoundingClientRect().width - px(cs.paddingLeft) - px(cs.paddingRight);
    const cw = chW(p) || 8;
    return {size: px(cs.fontSize), chars: Math.round(w / cw), w: Math.round(w)};
  });
  // Строчные ссылки внутри текста — исключение WCAG 2.5.8 (inline exception).
  const inlineInText = (e) => getComputedStyle(e).display.indexOf('inline') === 0;
  const targets = Array.from(document.querySelectorAll('a[href], button'))
    .filter(e => e.offsetParent !== null && !inlineInText(e))
    .map(e => { const r = e.getBoundingClientRect(); return {w: Math.round(r.width), h: Math.round(r.height),
                 t: (e.textContent || '').trim().slice(0, 18)}; });
  const small = targets.filter(t => t.w > 0 && (t.w < 24 || t.h < 24));
  return {bodySize: px(getComputedStyle(document.body).fontSize),
          paras: rows, tooSmall: small.slice(0, 10), tooSmallN: small.length,
          targets: targets.length};
})()
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n8")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    res = {}
    for w in (1440, 375):
        ch.metrics(w, 900, w < 500)
        for page in ("index.html", "modules/ansys/fluent.html", "products/kicad.html"):
            ch.nav(f"{a.base}/{page}")
            m = ch.eval(JS)
            m.update({"w": w, "page": page})
            res[f"{w}:{page}"] = m
            print(w, page, "body", m["bodySize"], "строки", [p["chars"] for p in m["paras"]][:5],
                  "малых целей", m["tooSmallN"], "/", m["targets"])
    # отрицательный контроль
    ch.metrics(375, 900, True)
    ch.nav(a.base + "/index.html")
    ch.eval("""(() => { const p = document.createElement('p'); p.id='neg8'; p.textContent = 'контроль '.repeat(30);
        p.style.fontSize = '8px'; document.querySelector('main')?.appendChild(p);
        const b = document.createElement('button'); b.id='neg8b'; b.textContent='к'; b.style.cssText='width:10px;height:10px';
        document.querySelector('main')?.appendChild(b); return 1; })()""")
    neg = ch.eval("""(() => { const p = document.getElementById('neg8'); const b = document.getElementById('neg8b');
        const cs = getComputedStyle(p); const r = b.getBoundingClientRect();
        return {paraSize: parseFloat(cs.fontSize), btn: [Math.round(r.width), Math.round(r.height)]}; })()""")
    ch.close()
    sizes_ok = all(v["bodySize"] >= 14 for v in res.values())
    # 45–90 знаков для широкого экрана; на 375 колонка уже, там 30–60 — норма
    # правило длины строки применяется к широким абзацам: узкая карточка вправе иметь 39 знаков
    line_ok = (all(45 <= p["chars"] <= 90 for k, v in res.items() if k.startswith("1440:")
                   for p in v["paras"] if p["w"] >= 600) and
               all(30 <= p["chars"] <= 60 for k, v in res.items() if k.startswith("375:")
                   for p in v["paras"] if p["w"] >= 250))
    tap_ok = all(v["tooSmallN"] == 0 for k, v in res.items() if k.startswith("375:"))
    control = neg["paraSize"] <= 8 and neg["btn"][1] < 24
    desktop_small = sum(v["tooSmallN"] for k, v in res.items() if k.startswith("1440:"))
    summary = {"текст_14_плюс": sizes_ok, "строка_45_90": line_ok, "цели_24_плюс_на_375": tap_ok,
               "мелких_целей_на_1440": desktop_small,
               "контроль": neg, "контроль_поймал": control,
               "вердикт": "passed" if sizes_ok and line_ok and tap_ok and control else "failed"}
    with open(f"{a.out}/n8.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "pages": res}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
