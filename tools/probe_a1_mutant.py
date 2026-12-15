"""A1: мутант — снятие защиты клавиш при фокусе на кнопке.

Делает копию страницы игры без строки-защиты (`.closest('button, ...')`) и прогоняет
одну и ту же пробу на живой и на испорченной странице: Space при фокусе на кнопке
«Сброс» не должен ставить игру на паузу. Мутант обязан провалиться.

  "<venv>/Scripts/python.exe" tools/probe_a1_mutant.py --base http://127.0.0.1:8099 \
      --src tools/play/ansys.html --site site --out out/night1207/a1
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

GUARD_RE = re.compile(r"\n\s*/\* Клавиши не перехватывают.*?\n\s*if \(t && t\.closest.*?\) return;", re.S)


def space_on_button(ch, url):
    ch.nav(url, wait=0.8)
    # игра начинается с оверлея «как играть»; пауза меняет его заголовок на «Пауза»
    before = ch.eval("document.getElementById('ovt').textContent.trim()")
    ch.eval("document.getElementById('btn-reset').focus()")
    ch.send("Input.dispatchKeyEvent", type="rawKeyDown", windowsVirtualKeyCode=32, key=" ", code="Space")
    ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=32, key=" ", code="Space")
    time.sleep(0.5)
    after = ch.eval("document.getElementById('ovt').textContent.trim()")
    return {"before": before, "after": after, "pause_toggled": after != before}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--src", default="tools/play/ansys.html")
    ap.add_argument("--site", default="site")
    ap.add_argument("--out", default="out/night1207/a1")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    html = open(a.src, encoding="utf-8").read()
    mutant, n = GUARD_RE.subn("", html, count=1)
    if n != 1:
        print(json.dumps({"ошибка": "строка-защита не найдена в исходнике"}, ensure_ascii=False))
        return 2
    mut_dir = os.path.join(a.site, "_mut")
    os.makedirs(mut_dir, exist_ok=True)
    mut_path = os.path.join(mut_dir, "ansys.html")
    with open(mut_path, "w", encoding="utf-8") as f:
        f.write(mutant)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    live = space_on_button(ch, a.base + "/play/ansys.html")
    mut = space_on_button(ch, a.base + "/_mut/ansys.html")
    ch.close()
    shutil.rmtree(mut_dir, ignore_errors=True)
    res = {"живая": live, "мутант": mut,
           "мутант_поймал": mut["pause_toggled"] is True,
           "живая_цела": live["pause_toggled"] is False}
    res["годно"] = res["мутант_поймал"] and res["живая_цела"]
    with open(f"{a.out}/a1_mutant_kbd.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res["годно"] else 1


if __name__ == "__main__":
    sys.exit(main())
