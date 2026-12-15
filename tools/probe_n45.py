"""N45: атлас работает с диска (file://), без веб-сервера.

Открывается file:///.../site/index.html: проверяется, что поиск открывается и находит модуль
(ленивая загрузка search.js по относительному пути), пикер отвечает, переход по ссылке ведёт на
страницу модуля, ошибок JS нет.

Отрицательный контроль: несуществующий путь в file:// даёт пустой документ (сравнение — проба
различает «страница загрузилась» и «нет документа»).

  "<venv>/Scripts/python.exe" tools/probe_n45.py --out out/night1207/n45
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def file_url(rel):
    p = os.path.join(ROOT, "site", rel).replace("\\", "/")
    return "file:///" + quote(p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n45")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(file_url("index.html"))
    res = {}
    ch.nav(file_url("index.html"), wait=1.2)
    res["страница"] = ch.eval("document.title")
    errors = []
    ch.eval("window.__err=[]; window.addEventListener('error', e => window.__err.push(String(e.message)))")

    ch.eval("document.getElementById('search-open').click()")
    time.sleep(0.8)
    ch.eval("document.getElementById('search-input').focus()")
    ch.send("Input.insertText", text="Fluent")
    time.sleep(0.8)
    res["поиск"] = {"результатов": ch.eval("document.querySelectorAll('#search-results a').length"),
                    "индекс": ch.eval("(window.ATLAS_INDEX||[]).length")}

    # по одному варианту в каждой группе — иначе «Подобрать» не срабатывает
    ch.eval("""(() => {
        const groups = Array.from(document.querySelectorAll('.pk-opt'))
          .map(b => b.getAttribute('data-group')).filter((v, i, a) => v && a.indexOf(v) === i);
        groups.forEach(g => { const b = document.querySelector('.pk-opt[data-group="' + g + '"]'); if (b) b.click(); });
        const go = document.querySelector('.pk-btn.pk-go'); if (go) go.click(); return 1; })()""")
    time.sleep(0.4)
    res["пикер_карточек"] = ch.eval("document.querySelectorAll('.pk-card').length")

    href = ch.eval("(document.querySelector('#search-results a')||{}).getAttribute ? document.querySelector('#search-results a').getAttribute('href') : null")
    if href:
        ch.nav(file_url(href.replace("../", "")), wait=1.0)
        res["модуль"] = ch.eval("document.title")
    else:
        ch.nav(file_url("modules/ansys/fluent.html"), wait=1.0)
        res["модуль"] = ch.eval("document.title")
    res["ошибки_js"] = ch.eval("window.__err || []")

    # контроль: несуществующий файл даёт другую страницу (иной заголовок), а не тот же атлас
    ch.nav("file:///C:/__no_such_page__.html", wait=0.6)
    res["контроль_заголовок"] = ch.eval("document.title")
    res["контроль_отличился"] = res["контроль_заголовок"] != res["страница"]
    ch.close()
    ok = (res["страница"] and res["поиск"]["результатов"] > 0 and res["пикер_карточек"] > 0
          and "Fluent" in (res["модуль"] or "") and not res["ошибки_js"] and res["контроль_отличился"])
    summary = dict(res, **{"вердикт": "passed" if ok else "failed"})
    with open(f"{a.out}/n45.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
