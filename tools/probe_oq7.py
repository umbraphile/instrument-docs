"""OQ7: контраст макетов и пикера в тёмной и светлой теме.

Тёмная тема — по умолчанию; светлая — клик по #theme-toggle. Проверяются 6 пар
«текст/фон» в каждом макете и пикере, порог 4.5:1 (WCAG AA для обычного текста).

Отрицательный контроль: принудительный цвет #777 на #1a1a1a — проба обязана дать < 4.5.

Запуск:
  "<venv>/Scripts/python.exe" tools/probe_oq7.py --base http://127.0.0.1:8099 --out out/night1207/oq7
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

JS = r"""
(() => {
  const lum = (c) => {
    const m = c.match(/[\d.]+/g).map(Number);
    const f = m.slice(0, 3).map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
    return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2];
  };
  const bgOf = (el) => {
    let p = el, d = 0;
    while (p && d < 30) {
      const bg = getComputedStyle(p).backgroundColor;
      if (bg && !/rgba?\(0, 0, 0, 0\)|transparent/.test(bg)) {
        const a = bg.match(/[\d.]+/g); if (a.length < 4 || Number(a[3]) > 0.5) return bg;
      }
      p = p.parentElement; d++;
    }
    return getComputedStyle(document.body).backgroundColor;
  };
  const ratio = (el) => {
    if (!el) return null;
    const cs = getComputedStyle(el);
    const l1 = lum(cs.color), l2 = lum(bgOf(el));
    const hi = Math.max(l1, l2), lo = Math.min(l1, l2);
    return {ratio: Math.round(((hi + 0.05) / (lo + 0.05)) * 100) / 100,
            color: cs.color, bg: bgOf(el), sample: (el.textContent || '').trim().slice(0, 32)};
  };
  const sel = {
    mk_head: '.mk2-mock .mk2-head', mk_row: '.mk2-mock .mk2-row span',
    mk_status: '.mk2-mock .mk2-status, .mk2-mock .mk2-console',
    win_title: '.winmock .wm-title b', pk_opt: '.pk-opt', pk_lead: '.pk-lead'
  };
  const out = {theme: document.documentElement.getAttribute('data-theme') || 'dark', pairs: {}};
  for (const k in sel) out.pairs[k] = ratio(document.querySelector(sel[k]));
  return out;
})()
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/oq7")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    res = {}
    for theme in ("dark", "light"):
        ch.nav(a.base + "/products/kicad.html")
        if theme == "light":
            ch.eval("document.getElementById('theme-toggle').click()")
            time.sleep(0.4)
        m = ch.eval(JS)
        m["body_bg"] = ch.eval("getComputedStyle(document.body).backgroundColor")
        res[theme] = m
        worst = min([v["ratio"] for v in m["pairs"].values() if v] or [0])
        print(theme, m["theme"], "фон", m["body_bg"], "минимум", worst,
              {k: (v["ratio"] if v else None) for k, v in m["pairs"].items()})
    # отрицательный контроль
    ch.eval("""(() => { const p = document.createElement('p'); p.id='neg7'; p.textContent='контроль';
        p.style.cssText='color:#777;background:#1a1a1a;padding:4px'; document.body.appendChild(p); return 1; })()""")
    neg = ch.eval("""(() => { const el = document.getElementById('neg7'); const cs = getComputedStyle(el);
        const lum = (c) => { const m = c.match(/[\\d.]+/g).map(Number);
          const f = m.slice(0,3).map(v => { v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4); });
          return 0.2126*f[0]+0.7152*f[1]+0.0722*f[2]; };
        const a=lum(cs.color), b=lum('rgb(26,26,26)'); const hi=Math.max(a,b), lo=Math.min(a,b);
        return Math.round(((hi+0.05)/(lo+0.05))*100)/100; })()""")
    ch.eval("document.getElementById('neg7').remove()")
    ch.close()
    ok = {}
    for th in ("dark", "light"):
        vals = [v["ratio"] for v in res[th]["pairs"].values() if v]
        ok[th] = bool(vals) and min(vals) >= 4.5
    summary = {"темы": {"dark": res["dark"]["theme"], "light": res["light"]["theme"]},
               "фон_тёмный": res["dark"]["body_bg"], "фон_светлый": res["light"]["body_bg"],
               "минимум_тёмная": min([v["ratio"] for v in res["dark"]["pairs"].values() if v] or [0]),
               "минимум_светлая": min([v["ratio"] for v in res["light"]["pairs"].values() if v] or [0]),
               "контроль": neg, "контроль_поймал": neg < 4.5,
               "вердикт": "passed" if all(ok.values()) and neg < 4.5 else "failed"}
    with open(f"{a.out}/oq7.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "themes": res}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
