"""Браузерная проба конвертера единиц на units.html.

Открывает units.html, проверяет наличие #conv. Без блока — вердикт failed, причина «нет #conv», rc=2.
Иначе: Сила, 1 кгс -> строка Н около 9.807; Температура, 100 °C -> 373.15 K и 212 °F; 0 ошибок JS.

  "<venv>/Scripts/python.exe" tools/probe_units.py --base http://127.0.0.1:8099 --out out/n1412/units
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

SET_HELPERS = r"""
window.__probeSet = function(qtyTitle, value, unitId) {
  var sec = document.querySelector('#conv');
  if (!sec) return {error: 'нет #conv'};
  var qs = sec.querySelector('[data-conv-qty]');
  var us = sec.querySelector('[data-conv-unit]');
  var inp = sec.querySelector('[data-conv-val]');
  var opt = null;
  for (var i = 0; i < qs.options.length; i++) {
    if (qs.options[i].textContent.trim() === qtyTitle) { opt = qs.options[i]; break; }
  }
  if (!opt) return {error: 'нет величины ' + qtyTitle};
  qs.value = opt.value;
  qs.dispatchEvent(new Event('change', {bubbles: true}));
  if (us) {
    us.value = unitId;
    us.dispatchEvent(new Event('change', {bubbles: true}));
  }
  if (inp) {
    inp.value = String(value);
    inp.dispatchEvent(new Event('input', {bubbles: true}));
    inp.dispatchEvent(new Event('change', {bubbles: true}));
  }
  var out = {};
  var rows = sec.querySelectorAll('[data-conv-row]');
  for (var j = 0; j < rows.length; j++) {
    var r = rows[j];
    var symEl = r.querySelector('.conv-sym');
    var valEl = r.querySelector('.conv-val');
    if (symEl && valEl) out[symEl.textContent.trim()] = valEl.textContent.trim();
  }
  return {rows: out};
};
"""


def num(text):
    if text is None:
        return None
    m = re.search(r"[-+]?\d+(?:[.,]\d+)?(?:[eE][-+]?\d+)?", str(text))
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", "."))
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/n1412/units")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    out_path = os.path.join(a.out, "units.json")

    ch = Chrome()
    ch.connect("about:blank")
    ch.send("Page.addScriptToEvaluateOnNewDocument",
            source="window.__jsErrors=[];"
                   "window.addEventListener('error',function(e){"
                   "window.__jsErrors.push(String((e&&e.message)||(e&&e.error)||'error'));});")
    ch.nav(a.base.rstrip("/") + "/units.html", wait=1.0)
    res = {"вердикт": "failed", "причина": ""}

    has = ch.eval("!!document.querySelector('#conv')")
    if not has:
        res = {"вердикт": "failed", "причина": "нет #conv"}
        ch.close()
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 2

    ch.eval(SET_HELPERS)
    force = ch.eval("window.__probeSet('Сила', 1, 'kgf')")
    rows_f = (force or {}).get("rows", {})
    newton_text = rows_f.get("Н")
    newton_val = num(newton_text)
    force_ok = newton_val is not None and abs(newton_val - 9.807) <= 0.001

    temp = ch.eval("window.__probeSet('Температура', 100, 'C')")
    rows_t = (temp or {}).get("rows", {})
    k_val = num(rows_t.get("К"))
    f_val = num(rows_t.get("°F"))
    temp_ok = (k_val is not None and abs(k_val - 373.15) <= 0.01
               and f_val is not None and abs(f_val - 212.0) <= 0.01)

    errs = ch.eval("window.__jsErrors || []") or []
    ch.close()

    ok = force_ok and temp_ok and len(errs) == 0
    res = {
        "вердикт": "passed" if ok else "failed",
        "сила_1_кгс": {"строка_Н": newton_text, "число": newton_val, "ok": force_ok},
        "температура_100_C": {"K": rows_t.get("К"), "F": rows_t.get("°F"),
                              "K_число": k_val, "F_число": f_val, "ok": temp_ok},
        "ошибок_js": len(errs),
        "ошибки_js": errs[:5],
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
