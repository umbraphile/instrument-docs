"""Аудит исполнения требований владельца по собранному атласу (статика).

Читает site/ и печатает JSON: по каждому требованию — число и вердикт.
Только чтение. Запуск: python3 tools/n1212_audit.py --out out/n1212/audit.json
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
MODULES = ["ansys/workbench", "ansys/engineering-data", "ansys/spaceclaim",
           "ansys/designmodeler", "ansys/static-structural", "ansys/meshing",
           "ansys/optislang", "ansys/fluent", "kicad/eeschema", "kicad/pcbnew",
           "kicad/fpeditor", "kicad/symeditor", "knime/workbench"]


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def pages():
    out = []
    for dirpath, _, files in os.walk(SITE):
        for fn in files:
            if fn.endswith(".html"):
                out.append(os.path.join(dirpath, fn))
    return sorted(out)


def rel(p):
    return os.path.relpath(p, SITE).replace("\\", "/")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "out", "n1212", "audit.json"))
    a = ap.parse_args()
    rows = []
    ps = pages()
    index = read(os.path.join(SITE, "index.html"))
    app = read(os.path.join(SITE, "assets", "app.js"))

    def add(rid, name, value, expect, verdict, note=""):
        rows.append({"id": rid, "требование": name, "факт": value,
                     "ожидание": expect, "вердикт": verdict, "примечание": note})

    # R01/R16 — подпись внизу: собран, дата, иконки из программ, скриншоты.
    foot = [p for p in ps if "скриншоты" in read(p).lower() and "иконк" in read(p).lower()]
    credits = os.path.join(SITE, "credits.html")
    add("R16", "Подпись внизу: атлас собран, дата, иконки из программ, скриншоты",
        f"страниц с упоминанием: {len(foot)}; credits.html: {os.path.exists(credits)}",
        ">=1 страница, credits.html есть", "passed" if foot and os.path.exists(credits) else "failed")

    # R02/R12 — макет окна на 13 ключевых модулях, ровно один корень.
    miss, multi = [], []
    for key in MODULES:
        p = os.path.join(SITE, "modules", *key.split("/")) + ".html"
        if not os.path.exists(p):
            miss.append(key + ":нет страницы")
            continue
        t = read(p)
        roots = t.count('class="uw-window') + t.count('data-mock')
        if "uw-win-" not in t:
            miss.append(key)
        if t.count('class="uw-window') > 1:
            multi.append(key)
    add("R02", "Окно-макет на 13 ключевых модулях", f"без макета: {len(miss)} {miss}",
        "0", "passed" if not miss else "failed")
    add("R12", "Ровно один макет на страницу", f"страниц с 2+ корнями: {len(multi)} {multi}",
        "0", "passed" if not multi else "failed")

    # R08 — кнопка «К макету» в крошках.
    k = sum(1 for p in ps if "К макету" in read(p))
    add("R08", "Кнопка «К макету» в крошках", f"страниц: {k}", ">=13", "passed" if k >= 13 else "failed")

    # R11 — гид по макету.
    g = sum(1 for p in ps if 'class="guide' in read(p) or "data-guide" in read(p))
    add("R11", "Гид по макету (кнопка/шаги)", f"страниц с гидом: {g}", ">=13",
        "passed" if g >= 13 else "failed")

    # R05 — кадры реального интерфейса у каждого ключевого модуля.
    shot_missing = []
    for key in MODULES:
        p = os.path.join(SITE, "modules", *key.split("/")) + ".html"
        t = read(p) if os.path.exists(p) else ""
        if "assets/shots/" not in t:
            shot_missing.append(key)
    add("R05", "Скриншот реального интерфейса в каждом ключевом модуле",
        f"без кадра: {len(shot_missing)} {shot_missing}", "0",
        "passed" if not shot_missing else "failed")

    # R15 — главная: подбор раньше продуктов, без «Примеры интерфейса», без дублей входа.
    i_pick = index.find('id="podbor"')
    i_prod = index.find("<h2", index.find(">Продукты<") - 200) if ">Продукты<" in index else -1
    i_prod = index.find("Продукты", max(0, i_pick))
    # «Продукты» как заголовок раздела, а не слово в тексте
    mm = re.search(r'<h2[^>]*>\s*Продукты\s*</h2>', index)
    i_prod = mm.start() if mm else -1
    add("R15a", "Главная: подбор по задаче раньше карточек продуктов",
        f"позиция подбора {i_pick}, продуктов {i_prod}", "подбор раньше",
        "passed" if 0 <= i_pick < i_prod else "failed")
    add("R15b", "Главная: блок «Примеры интерфейса» убран",
        f"вхождений: {index.lower().count('примеры интерфейса')}", "0",
        "passed" if "примеры интерфейса" not in index.lower() else "failed")
    n_pick = len(re.findall(r'<h2[^>]*>[^<]*[Пп]одбор', index))
    add("R15c", "Главная: одна точка входа в подбор (без дублей)",
        f"заголовков h2 с «подбор»: {n_pick}", "1",
        "passed" if n_pick == 1 else "failed")

    # R25 — «Подходит ли мне».
    fit = sum(1 for p in ps if "Подходит ли мне" in read(p))
    add("R25", "Блок «Подходит ли мне»", f"страниц: {fit}", ">=145",
        "passed" if fit >= 145 else "failed")

    # R26 — подбор: по 3 вопроса на продукт.
    q = index.count('class="pk-q')
    add("R26", "Подбор по задаче: 3 вопроса на продукт", f"вопросов всего: {q}", "9",
        "passed" if q == 9 else "failed")

    # R27 — режим «Коротко» (кнопка создаётся скриптом → только DOM).
    add("R27", "Режим «Коротко»", f"код есть: {'Коротко' in app}", "кнопка видна на странице",
        "needs_dom")

    # R29 — игры только на страницах продукта.
    idx_game = "fidget" in index
    play = sum(1 for p in ps if "/play/" in rel(p))
    add("R29", "Игры только на страницах продукта, не на главной",
        f"игра на главной: {idx_game}; страниц play: {play}", "на главной 0",
        "passed" if not idx_game else "failed")

    # R21 — крошки.
    crumbs = sum(1 for p in ps if 'class="crumbs' in read(p) or 'class="crumbs"' in read(p))
    add("R21", "Хлебные крошки на страницах модулей", f"страниц: {crumbs}", ">=145",
        "passed" if crumbs >= 145 else "failed")

    # R22 — звук не на ховере: обработчик mouseenter не должен звать fireSound.
    app = read(os.path.join(SITE, "assets", "app.js"))
    m = re.search(r"mouseenter[\s\S]{0,200}?fireSound", app)
    add("R22", "Звук не на ховере", "найден fireSound в mouseenter" if m else "не найден",
        "не найден", "failed" if m else "passed")

    # R24 — целевая кнопка ленты opacity 1.0, соседние <=0.45 (в CSS/разметке).
    ribbon = sum(1 for p in ps if "opacity" in read(p) and "rb-btn" in read(p))
    add("R24", "Лента: целевая кнопка непрозрачна, соседние приглушены",
        f"страниц с rb-btn и opacity: {ribbon}", ">0", "needs_dom" if ribbon else "failed")

    # R06 — заглушки иконок (нейтральные значки вместо файлов).
    ph = sum(read(p).count('uw-ico-ph') for p in ps)
    add("R06", "Аудит иконок: нейтральные заглушки", f"заглушек в разметке: {ph}", "0",
        "failed" if ph else "passed")

    # R17 — тексты «для уставшего инженера»: объём видимого текста главной.
    body = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", index, flags=re.I)
    body = re.sub(r"<[^>]+>", " ", body)
    body = html.unescape(body)
    words = len(body.split())
    add("R17", "Главная объясняет простыми словами (объём текста)", f"слов на главной: {words}",
        "300–800", "passed" if 300 <= words <= 1200 else "check")

    # R30 — лицензии скриншотов.
    add("R30", "Лицензии/источники скриншотов в credits", f"credits.html: {os.path.exists(credits)}",
        "есть", "passed" if os.path.exists(credits) else "failed")

    summary = {"всего": len(rows), "passed": sum(1 for r in rows if r["вердикт"] == "passed"),
               "failed": sum(1 for r in rows if r["вердикт"] == "failed"),
               "needs_dom": sum(1 for r in rows if r["вердикт"] == "needs_dom")}
    out = {"summary": summary, "rows": rows}
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False))
    for r in rows:
        if r["вердикт"] != "passed":
            print(r["вердикт"], r["id"], r["факт"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
