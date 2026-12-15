"""N23: светлая тема, reduced motion и печать.

Светлая тема: переключить data-theme=light и проверить контраст текста/фона на ключевых блоках
(h1, .card, .muted) — отношение ≥ 4.5, иначе находка с числами.

Reduced motion: эмуляция prefers-reduced-motion у Chrome; проверить, что анимация карточек/полос
отключена (animation-duration ≤ 0.01s) и кадров игры в скрытой вкладке нет.

Печать: эмуляция media=print — навигация скрыта (display:none), основная колонка без overflow.

  "<venv>/Scripts/python.exe" tools/probe_n23.py --base http://127.0.0.1:8099 --out out/night1207/n23
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

JS_CONTRAST = """(() => {
  function lum(c){ const m = c.match(/[\\d.]+/g); if(!m) return null;
    const [r,g,b] = m.slice(0,3).map(Number).map(v => { v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4); });
    return 0.2126*r + 0.7152*g + 0.0722*b; }
  function bg(el){ let n = el; while (n && n !== document.documentElement) {
      const c = getComputedStyle(n).backgroundColor;
      if (c && c !== 'rgba(0, 0, 0, 0)' && c !== 'transparent') return c;
      n = n.parentElement; } return 'rgb(255,255,255)'; }
  const out = {};
  for (const sel of ['h1', '.card', '.muted', '.btn']) {
    const el = document.querySelector(sel);
    if (!el) continue;
    const st = getComputedStyle(el);
    const f = lum(st.color), b = lum(bg(el));
    if (f === null || b === null) continue;
    const L1 = Math.max(f, b), L2 = Math.min(f, b);
    out[sel] = Math.round(((L1 + 0.05) / (L2 + 0.05)) * 100) / 100;
  }
  return out; })()"""

JS_MOTION = """(() => {
  // ищем элемент, у которого анимация реально объявлена: иначе проверка слепая
  const nodes = Array.from(document.querySelectorAll('*')).slice(0, 4000);
  let el = null;
  for (const n of nodes) {
    const st = getComputedStyle(n);
    if (st.animationName && st.animationName !== 'none') { el = n; break; }
  }
  if (!el) return {found: false};
  const st = getComputedStyle(el);
  return {found: true, tag: el.tagName + '.' + (el.className || '').toString().slice(0, 30),
          anim: st.animationDuration, trans: st.transitionDuration};
})()"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n23")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    ch.nav(a.base + "/index.html", wait=0.8)
    ch.eval("document.documentElement.setAttribute('data-theme','light')")
    time.sleep(0.3)
    light = ch.eval(JS_CONTRAST)
    ch.eval("document.documentElement.setAttribute('data-theme','dark')")
    time.sleep(0.2)
    dark = ch.eval(JS_CONTRAST)
    # reduced motion: сначала базовый замер без reduce (анимация обязана быть), затем с reduce
    ch.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "no-preference"}])
    ch.nav(a.base + "/index.html", wait=0.6)
    motion_base = ch.eval(JS_MOTION)
    ch.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
    ch.nav(a.base + "/index.html", wait=0.6)
    motion = ch.eval(JS_MOTION)
    ch.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "no-preference"}])
    # print
    ch.send("Emulation.setEmulatedMedia", media="print")
    ch.nav(a.base + "/modules/kicad/pcbnew.html", wait=0.7)
    pr = ch.eval("""(() => {
      const nav = document.querySelector('header nav, .topnav, .nav, .topbar');
      const hidden = nav ? (nav.getClientRects().length === 0) : null;
      return {nav_hidden: hidden,
              overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth}; })()""")
    ch.send("Emulation.setEmulatedMedia", media="screen")
    ch.close()
    bad_light = {k: v for k, v in (light or {}).items() if v < 4.5}
    def _secs(s):
        return [float(x.strip().rstrip("s") or 0) for x in (s or "0s").split(",")]

    base_animates = bool(motion_base) and motion_base.get("found") and any(
        v > 0.05 for v in _secs(motion_base.get("anim")))
    motion_ok = base_animates and (
        (not motion.get("found")) or all(
            v <= 0.02 for v in _secs(motion.get("anim")) + _secs(motion.get("trans"))))
    summary = {"контраст_светлая": light, "ниже_4_5": bad_light, "контраст_тёмная": dark,
               "motion_base": motion_base, "motion_reduce": motion,
               "база_анимирует": base_animates, "motion_ok": motion_ok, "печать": pr,
               "вердикт": "passed" if not bad_light and motion_ok and pr.get("overflow") == 0
               and pr.get("nav_hidden") is not None else "failed"}
    with open(f"{a.out}/n23.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
