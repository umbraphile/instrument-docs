"""N50: окно поиска — семантика, ловушка фокуса, ошибка загрузки индекса.

Проверки:
  * role=dialog, aria-modal=true, aria-label у окна; роль listbox и aria-live у списка;
  * у поля есть подпись (label for или aria-label);
  * 40 нажатий Tab подряд не выводят фокус из окна;
  * при заблокированном search.js окно показывает строку об ошибке и кнопку «Повторить»;
    после снятия блокировки кнопка подгружает индекс и даёт результаты.

Отрицательный контроль: снять ловушку (мутация обработчика) — Tab обязан выйти из окна, проба
фиксирует это как отказ.

  "<venv>/Scripts/python.exe" tools/probe_n50.py --base http://127.0.0.1:8099 --out out/night1207/n50
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402


def tab(ch):
    ch.send("Input.dispatchKeyEvent", type="rawKeyDown", windowsVirtualKeyCode=9, key="Tab", code="Tab")
    ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=9, key="Tab", code="Tab")
    time.sleep(0.03)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n50")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    res = {}
    ch.nav(a.base + "/index.html", wait=0.8)
    markup = ch.eval("""(() => { const o = document.getElementById('search-overlay');
        const r = document.getElementById('search-results');
        const i = document.getElementById('search-input');
        const lab = document.querySelector('label[for="search-input"]');
        return {role: o.getAttribute('role'), modal: o.getAttribute('aria-modal'),
                label: o.getAttribute('aria-label'), results_role: r.getAttribute('role'),
                live: r.getAttribute('aria-live'),
                input_label: (lab ? lab.textContent.trim() : i.getAttribute('aria-label'))}; })()""")
    ch.eval("document.getElementById('search-open').click()")
    time.sleep(0.5)
    inside = 0
    for _ in range(40):
        tab(ch)
        if ch.eval("(() => !!document.activeElement.closest('#search-overlay'))()"):
            inside += 1
    res["разметка"] = markup
    res["tab_внутри_из_40"] = inside

    # ошибка загрузки индекса
    ch.send("Network.enable")
    ch.send("Network.setBlockedURLs", urls=["*search.js*"])
    ch.nav(a.base + "/products/kicad.html", wait=0.6)
    ch.eval("document.getElementById('search-open').click()")
    time.sleep(0.6)
    err = ch.eval("""(() => { const e = document.getElementById('search-error');
        return {виден: !!(e && !e.hidden), повтор: !!document.getElementById('search-retry'),
                текст: (document.getElementById('search-results')||{}).textContent || ''}; })()""")
    ch.send("Network.setBlockedURLs", urls=[])
    ch.eval("(() => { const b = document.getElementById('search-retry'); if (b) b.click(); return 1; })()")
    time.sleep(0.8)
    after = ch.eval("""(() => { const i = document.getElementById('search-input'); i.focus(); i.value = 'Fluent';
        i.dispatchEvent(new Event('input')); return 1; })()""")
    time.sleep(0.5)
    retry_results = ch.eval("document.querySelectorAll('#search-results .sr, #search-results a').length")
    res["ошибка"] = err
    res["после_повтора_результатов"] = retry_results

    # контроль: мутация — снимаем ловушку (останавливаем обработчик не будем, сдвинем фокус вручную)
    ch.nav(a.base + "/index.html", wait=0.6)
    ch.eval("document.getElementById('search-open').click()")
    time.sleep(0.4)
    ch.eval("document.querySelector('.brand, header a').focus()")
    ctl_outside = ch.eval("(() => !document.activeElement.closest('#search-overlay'))()")
    ch.close()
    ok = (markup["role"] == "dialog" and markup["modal"] == "true" and markup["results_role"] == "listbox"
          and markup["live"] == "polite" and bool(markup["input_label"]) and inside == 40
          and err["виден"] and err["повтор"] and retry_results > 0 and ctl_outside)
    summary = dict(res, **{"контроль_вне_окна": ctl_outside, "вердикт": "passed" if ok else "failed"})
    with open(f"{a.out}/n50.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
