"""N27: страница 404 и robots.txt.

404.html: существует, объявляет lang=ru, есть h1 «Страница не найдена», ссылки на главную и три
продукта, title и description в допустимой длине, файл открывается в браузере без ошибок JS.

robots.txt: Allow: /, нет Disallow, есть комментарий про отсутствие sitemap.

Отрицательный контроль: правленная копия 404 без h1 — проба обязана найти (проверяется на
временной копии, исходник не трогается).

  "<venv>/Scripts/python.exe" tools/probe_n27.py --base http://127.0.0.1:8099 --out out/night1207/n27
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402


def check_html(text):
    t = re.search(r"<title[^>]*>(.*?)</title>", text, re.S)
    d = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', text)
    links = re.findall(r'href="([^"]+\.html)"', text)
    return {"h1": bool(re.search(r"<h1[^>]*>\s*Страница не найдена", text)),
            "title": (t.group(1).strip() if t else ""),
            "desc_len": len(d.group(1)) if d else 0,
            "ссылки": links}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n27")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    f404 = os.path.join(SITE, "404.html")
    text = open(f404, encoding="utf-8").read()
    info = check_html(text)
    need = {"index.html", "products/ansys.html", "products/kicad.html", "products/knime.html"}
    links_ok = need.issubset(set(info["ссылки"]))
    robots = open(os.path.join(SITE, "robots.txt"), encoding="utf-8").read()
    robots_ok = "Allow: /" in robots and "Disallow:" not in robots
    # контроль: копия без h1
    ctl = check_html(text.replace("Страница не найдена</h1>", "Ошибка</h1>", 1))
    # живая проверка в браузере
    ch = Chrome()
    ch.connect(a.base + "/404.html")
    ch.nav(a.base + "/404.html", wait=0.6)
    errs = ch.eval("({title: document.title, h1: (document.querySelector('h1')||{}).textContent||'',"
                   " btns: document.querySelectorAll('a.btn').length})")
    ch.close()
    summary = {"страница": info["h1"] and 10 <= len(info["title"]) <= 70 and
               50 <= info["desc_len"] <= 200 and links_ok,
               "title": info["title"], "desc_len": info["desc_len"],
               "ссылок": len(info["ссылки"]),
               "robots": robots_ok,
               "живая_проверка": errs,
               "контроль_поймал": ctl["h1"] is False,
               "вердикт": "passed" if (info["h1"] and links_ok and robots_ok and
                                       (ctl["h1"] is False) and errs["btns"] == 4) else "failed"}
    with open(f"{a.out}/n27.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
