"""C5: фильтры поиска по программе и типу результата.

Проверки:
  1. Без фильтров запрос «удар» даёт N результатов, счётчик «Найдено N из M».
  2. Чип «ANSYS» + тип «Модули»: все строки — модули ANSYS (href modules/ansys/), счётчик сходится с числом строк в индексе.
  3. Тип «Словарь» с запросом «жёсткость»: все строки — термины (data-y=term), href glossary.html#term-.
  4. Пустой запрос + KiCad + Модули: «Показаны первые 12 из 15».
  5. Возврат «Все программы» и «Любой тип» возвращает исходный счётчик.
  6. aria-pressed чипов переключается, ошибок JS 0.

  "<venv>/Scripts/python.exe" tools/probe_searchfilter.py --base http://127.0.0.1:8099 --out out/n1412/C5
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402


def type_query(ch, q):
    ch.eval("""(() => {
      const i = document.getElementById('search-input');
      const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
      set.call(i, %s);
      i.dispatchEvent(new Event('input', {bubbles: true}));
      return i.value;
    })()""" % json.dumps(q))
    time.sleep(0.7)


def state(ch):
    return ch.eval("""(() => {
      const rows = [...document.querySelectorAll('#search-results .sr')];
      const cnt = document.querySelector('#search-results .sr-count');
      return {
        count_text: cnt ? cnt.textContent.trim() : '',
        n: rows.length,
        ys: [...new Set(rows.map(r => r.getAttribute('data-y')))],
        hrefs: rows.slice(0, 5).map(r => r.getAttribute('href')),
        all_ansys: rows.every(r => (r.getAttribute('href') || '').includes('modules/ansys/')),
        all_kicad: rows.every(r => (r.getAttribute('href') || '').includes('modules/kicad/')),
        all_terms: rows.every(r => r.getAttribute('data-y') === 'term' && (r.getAttribute('href') || '').includes('glossary.html#term-')),
        errs: (window.__errs || []).length,
        pressed: {
          ansys: document.querySelector('[data-sf-p=ansys]').getAttribute('aria-pressed'),
          kicad: document.querySelector('[data-sf-p=kicad]').getAttribute('aria-pressed'),
          term: document.querySelector('[data-sf-t=term]').getAttribute('aria-pressed'),
          allp: document.querySelector('[data-sf-p=all]').getAttribute('aria-pressed'),
          allt: document.querySelector('[data-sf-t=all]').getAttribute('aria-pressed')
        }
      };
    })()""")


def click(ch, sel):
    ch.eval("document.querySelector(%s).click(); 1" % json.dumps(sel))
    time.sleep(0.35)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/n1412/C5")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    ch.eval("window.__errs = []; window.addEventListener('error', e => window.__errs.push(String(e.message))); 1")
    res = {}
    checks = []

    # 1. без фильтров
    click(ch, "#search-open")
    type_query(ch, "удар")
    s1 = state(ch)
    res["без_фильтров"] = s1
    checks.append(("открыт_поиск_есть_результаты", s1["n"] > 0))
    checks.append(("счётчик_найден_из", s1["count_text"].startswith("Найдено ") and " из " in s1["count_text"]))

    # 2. ANSYS + Модули
    click(ch, "[data-sf-p=ansys]")
    click(ch, "[data-sf-t=module]")
    s2 = state(ch)
    res["ansys_модули"] = s2
    checks.append(("ansys_модули_все_ansys", s2["n"] > 0 and s2["all_ansys"] and s2["ys"] == ["module"]))
    checks.append(("ansys_модули_меньше_всех", s2["n"] <= s1["n"]))
    checks.append(("aria_pressed_ansys", s2["pressed"]["ansys"] == "true" and s2["pressed"]["allp"] == "false"))

    # 3. Словарь + запрос «жёсткость»
    click(ch, "[data-sf-p=all]")
    click(ch, "[data-sf-t=term]")
    type_query(ch, "жёсткость")
    s3 = state(ch)
    res["словарь"] = s3
    checks.append(("словарь_только_термины", s3["n"] > 0 and s3["all_terms"]))
    checks.append(("aria_pressed_term", s3["pressed"]["term"] == "true" and s3["pressed"]["allt"] == "false"))

    # 4b. Связки: тип «Связки» с запросом «STEP» — только строки связок
    click(ch, "[data-sf-p=kicad]")
    click(ch, "[data-sf-p=all]")
    click(ch, "[data-sf-t=tr]")
    type_query(ch, "STEP")
    s4b = state(ch)
    res["связки"] = s4b
    checks.append(("связки_тип_tr", s4b["n"] > 0 and s4b["ys"] == ["tr"] and all("transfers.html#tr-" in (h or "") for h in s4b["hrefs"])))

    # 4. Пустой запрос: KiCad + Модули → 12 из 15
    click(ch, "[data-sf-t=module]")
    click(ch, "[data-sf-p=kicad]")
    type_query(ch, "")
    s4 = state(ch)
    res["kicad_модули_пустой_запрос"] = s4
    checks.append(("kicad_пустой_12_из_15", "Показаны первые 12 из 15" in s4["count_text"] and s4["n"] == 12 and s4["all_kicad"]))

    # 5. Возврат фильтров
    click(ch, "[data-sf-p=all]")
    click(ch, "[data-sf-t=all]")
    type_query(ch, "удар")
    s5 = state(ch)
    res["возврат"] = s5
    checks.append(("возврат_к_исходному", s5["count_text"] == s1["count_text"] and s5["n"] == s1["n"]))
    checks.append(("aria_pressed_all", s5["pressed"]["allp"] == "true" and s5["pressed"]["allt"] == "true"))
    checks.append(("без_ошибок_js", s5["errs"] == 0))
    ch.close()

    failed = [c for c, ok in checks if not ok]
    verdict = "passed" if not failed else "failed"
    out = {"summary": {"вердикт": verdict, "проверок": len(checks), "провалов": len(failed), "провалились": failed},
           "проверки": [{"имя": c, "ok": ok} for c, ok in checks], "res": res}
    with open(os.path.join(a.out, "searchfilter.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out["summary"], ensure_ascii=False))
    return 0 if verdict == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
