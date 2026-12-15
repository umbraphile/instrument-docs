"""N3: структура HTML на всех страницах сайта.

Проверки по каждой странице:
  * <html lang="ru">;
  * нет повторяющихся id;
  * нет перескока уровней заголовков (h1 → h3, h2 → h4);
  * у каждого <img> есть атрибут alt (пустой допустим: декоративные иконки);
  * у каждой <button> есть текст или aria-label.

Отрицательный контроль: страница с lang="" , дублем id, перескоком h1→h3, img без alt и кнопкой
без текста — проба обязана найти все пять.

Запуск:
  python tools/probe_n3.py --out out/night1207/n3
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.ids = []
        self.heads = []
        self.img_no_alt = 0
        self.btn_no_label = 0
        self._btn_depth = 0
        self._btn_text = []
        self._btn_aria = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if "id" in a:
            self.ids.append(a["id"])
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.heads.append(int(tag[1]))
        if tag == "img" and "alt" not in a:
            self.img_no_alt += 1
        if tag == "button":
            self._btn_depth += 1
            self._btn_text.append(a.get("aria-label") or a.get("title"))
            self._btn_aria.append(bool(a.get("aria-label") or a.get("title")))

    def handle_data(self, data):
        if self._btn_depth and data.strip():
            self._btn_aria[-1] = True

    def handle_endtag(self, tag):
        if tag == "button" and self._btn_depth:
            self._btn_depth -= 1
            if not self._btn_aria[-1]:
                self.btn_no_label += 1


def check(path):
    p = P()
    p.feed(open(path, encoding="utf-8").read())
    dup = len(p.ids) - len(set(p.ids))
    skips = 0
    prev = None
    for h in p.heads:
        if prev is not None and h > prev + 1:
            skips += 1
        prev = h
    return {"lang": p.lang, "dup_id": dup, "heading_skips": skips,
            "img_no_alt": p.img_no_alt, "btn_no_label": p.btn_no_label, "heads": len(p.heads)}


def run(root):
    rows = {}
    for f in glob.glob(os.path.join(root, "**", "*.html"), recursive=True):
        rel = os.path.relpath(f, root).replace("\\", "/")
        rows[rel] = check(f)
    bad = {k: v for k, v in rows.items()
           if v["lang"] != "ru" or v["dup_id"] or v["heading_skips"] or v["img_no_alt"] or v["btn_no_label"]}
    return rows, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/night1207/n3")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rows, bad = run(os.path.join(ROOT, "site"))
    # отрицательный контроль
    mut_dir = os.path.join(a.out, "mut")
    os.makedirs(mut_dir, exist_ok=True)
    with open(os.path.join(mut_dir, "bad.html"), "w", encoding="utf-8") as f:
        f.write("""<html lang=""><body><div id="a"></div><div id="a"></div>
            <h1>Один</h1><h3>Три</h3><img src="x.png"><button></button></body></html>""")
    _, bad_mut = run(mut_dir)
    m = list(bad_mut.values())[0] if bad_mut else {}
    summary = {"страниц": len(rows),
               "lang_не_ru": sum(1 for v in rows.values() if v["lang"] != "ru"),
               "дублей_id": sum(1 for v in rows.values() if v["dup_id"]),
               "перескоков_заголовков": sum(1 for v in rows.values() if v["heading_skips"]),
               "img_без_alt": sum(v["img_no_alt"] for v in rows.values()),
               "кнопок_без_подписи": sum(v["btn_no_label"] for v in rows.values()),
               "контроль": m,
               "контроль_поймал": bool(m) and m.get("dup_id", 0) >= 1 and m.get("heading_skips", 0) >= 1
                                  and m.get("img_no_alt", 0) >= 1 and m.get("btn_no_label", 0) >= 1,
               }
    summary["вердикт"] = "passed" if (not bad and summary["контроль_поймал"]) else "failed"
    with open(f"{a.out}/n3.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "bad": {k: v for k, v in list(bad.items())[:20]}}, f,
                  ensure_ascii=False, indent=1)
    print(json.dumps({"summary": summary, "примеры": list(bad.items())[:5]}, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
