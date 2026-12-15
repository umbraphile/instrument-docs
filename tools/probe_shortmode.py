"""C6: режим «Коротко» сохраняет критичное предупреждение «Когда нельзя».

Проверки на странице модуля (Static Structural):
  1. В полном режиме видны обе панели: «Когда брать» (.panel.good) и «Когда нельзя» (.panel.bad).
  2. После клика по #brief-toggle (короткий режим) «Когда нельзя» видна и содержит пункты,
     «Когда брать» скрыта, блок «Простыми словами» (.explain) скрыт.
  3. Высота документа в коротком режиме меньше полной не меньше чем на 30 %.
  4. Панель трекера (.tk-bar) в коротком режиме остаётся видимой.
  5. Ошибок JS 0.

  "<venv>/Scripts/python.exe" tools/probe_shortmode.py --base http://127.0.0.1:8099 --out out/n1412/C6
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

Q = """(() => {
  const vis = el => { if (!el) return false; const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && getComputedStyle(el).display !== 'none'; };
  const bad = document.querySelector('.two-col .panel.bad');
  const good = document.querySelector('.two-col .panel.good');
  const expl = document.querySelector('.explain');
  const bar = document.querySelector('.tk-bar');
  return {
    bad_vis: vis(bad), bad_text: bad ? bad.innerText.slice(0, 60) : '',
    bad_items: bad ? bad.querySelectorAll('li').length : 0,
    good_vis: vis(good), expl_vis: vis(expl), bar_vis: vis(bar),
    short: document.documentElement.classList.contains('short-mode'),
    docH: document.documentElement.scrollHeight,
    pressed: (document.getElementById('brief-toggle') || {}).getAttribute
      ? document.getElementById('brief-toggle').getAttribute('aria-pressed') : null,
    errs: (window.__errs || []).length
  };
})()"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/n1412/C6")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/modules/ansys/static-structural.html")
    ch.eval("window.__errs = []; window.addEventListener('error', e => window.__errs.push(String(e.message))); 1")
    time.sleep(0.4)
    full = ch.eval(Q)
    ch.eval("document.getElementById('brief-toggle').click(); 1")
    time.sleep(0.6)
    short = ch.eval(Q)
    ch.eval("document.getElementById('brief-toggle').click(); 1")
    time.sleep(0.5)
    back = ch.eval(Q)
    ch.close()
    reduction = round(1 - short["docH"] / max(full["docH"], 1), 3)
    # Контроль обоих знаков: со старым правилом (скрывать весь .two-col) панель
    # «Когда нельзя» исчезает — значит проба различает исправное и прежнее поведение.
    ch2 = Chrome()
    ch2.connect(a.base + "/modules/ansys/static-structural.html")
    time.sleep(0.4)
    ch2.eval("""(() => { const s=document.createElement('style');
        s.textContent='html.short-mode body[data-product] .two-col{display:none!important}';
        document.head.appendChild(s); document.getElementById('brief-toggle').click(); return 1; })()""")
    time.sleep(0.5)
    old = ch2.eval(Q)
    ch2.close()
    checks = [
        ("контроль_старое_правило_прячет_нельзя", not old["bad_vis"]),
        ("полный_режим_обе_панели", full["bad_vis"] and full["good_vis"] and not full["short"]),
        ("короткий_режим_включён", short["short"] and short["pressed"] == "true"),
        ("когда_нельзя_видна", short["bad_vis"] and short["bad_items"] >= 2 and "нельзя" in short["bad_text"].lower()),
        ("когда_брать_скрыта", not short["good_vis"]),
        ("объяснение_скрыто", not short["expl_vis"]),
        ("высота_упала_на_30пct", reduction >= 0.30),
        ("трекер_видим_в_коротком", short["bar_vis"]),
        ("возврат_в_полный", (not back["short"]) and back["good_vis"] and back["bad_vis"]),
        ("без_ошибок_js", short["errs"] == 0),
    ]
    failed = [c for c, ok in checks if not ok]
    verdict = "passed" if not failed else "failed"
    out = {"summary": {"вердикт": verdict, "проверок": len(checks), "провалов": len(failed),
                       "провалились": failed, "сжатие": reduction},
           "проверки": [{"имя": c, "ok": ok} for c, ok in checks],
           "полный": full, "короткий": short, "возврат": back}
    with open(os.path.join(a.out, "shortmode.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({"summary": out["summary"], "fullH": full["docH"], "shortH": short["docH"]}, ensure_ascii=False))
    return 0 if verdict == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
