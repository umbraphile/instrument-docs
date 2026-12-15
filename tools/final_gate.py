"""Финальный гейт: один прогон всех приборов приёмки, отчёт в JSON.

Каждый прибор запускается заново и оценивается по коду возврата и строке вердикта.
Результат: out/night1207/final/gate.json с таблицей «прибор — код — вердикт — время».

  python tools/final_gate.py [--only static|browser|all]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENV = ("C:/Users/osakadrift/AppData/Local/hermes/installs/e980ef9245bfc4cb/environments/"
        "5315b0b71c1d46bd9d44c30908c3257b/venv/Scripts/python.exe")
BASE = "http://127.0.0.1:8099"

STATIC = [
    ("ссылки", [sys.executable, "tools/check_links.py"]),
    ("сироты", [sys.executable, "tools/check_orphans.py"]),
    ("иконки", [sys.executable, "tools/check_icons.py"]),
    ("данные", [sys.executable, "tools/audit_data.py"]),
    ("структура", [sys.executable, "tools/probe_n3.py", "--out", "out/night1207/n3"]),
    ("глубина", [sys.executable, "tools/probe_n12.py", "--out", "out/night1207/n12"]),
    ("целостность", [sys.executable, "tools/probe_n13.py", "--out", "out/night1207/n13"]),
    ("повторы", [sys.executable, "tools/probe_n14.py", "--out", "out/night1207/n14"]),
    ("мета", [sys.executable, "tools/probe_n15.py", "--out", "out/night1207/n15"]),
    ("h1", [sys.executable, "tools/probe_n16.py", "--out", "out/night1207/n16"]),
    ("картинки", [sys.executable, "tools/probe_n19.py", "--out", "out/night1207/n19"]),
    ("версии", [sys.executable, "tools/probe_n20.py", "--out", "out/night1207/n20"]),
    ("автономность", [sys.executable, "tools/probe_n25.py", "--out", "out/night1207/n25"]),
    ("полнота", [sys.executable, "tools/probe_n26.py", "--out", "out/night1207/n26"]),
    ("вес", [sys.executable, "tools/probe_n28.py", "--out", "out/night1207/n28"]),
    ("иконка_og", [sys.executable, "tools/probe_n29.py", "--out", "out/night1207/n29"]),
    ("якоря", [sys.executable, "tools/probe_n30.py", "--out", "out/night1207/n30"]),
    ("навигация", [sys.executable, "tools/probe_n31.py", "--out", "out/night1207/n31"]),
    ("данные_на_странице", [sys.executable, "tools/probe_n32.py", "--out", "out/night1207/n32"]),
    ("связи", [sys.executable, "tools/probe_n33.py", "--out", "out/night1207/n33"]),
    ("ресурсы", [sys.executable, "tools/probe_n38.py", "--out", "out/night1207/n38"]),
    ("числа", [sys.executable, "tools/probe_n39.py", "--out", "out/night1207/n39"]),
    ("гигиена", [sys.executable, "tools/probe_n40.py", "--out", "out/night1207/n40"]),
]

BROWSER = [
    ("a11y", [VENV, "tools/probe_f2.py", "--out", "out/night1207/f2"]),
    ("макеты", [VENV, "tools/probe_f5.py", "--out", "out/night1207/f5"]),
    ("игры", [VENV, "tools/probe_a1.py", "--out", "out/night1207/a1"]),
    ("поиск", [VENV, "tools/probe_n2.py", "--out", "out/night1207/n2"]),
    ("клавиатура", [VENV, "tools/probe_n24.py", "--out", "out/night1207/n24"]),
    ("404", [VENV, "tools/probe_n27.py", "--out", "out/night1207/n27"]),
    ("игра-правила", [VENV, "tools/probe_n17.py", "--out", "out/night1207/n17"]),
    ("пикер", [VENV, "tools/probe_n18.py", "--out", "out/night1207/n18"]),
    ("сравнение", [VENV, "tools/probe_n21.py", "--out", "out/night1207/n21"]),
    ("настройки", [VENV, "tools/probe_n22.py", "--out", "out/night1207/n22"]),
    ("темы/печать", [VENV, "tools/probe_n23.py", "--out", "out/night1207/n23"]),
    ("узкий_экран", [VENV, "tools/probe_n35.py", "--out", "out/night1207/n35"]),
    ("кегль_200", [VENV, "tools/probe_n36.py", "--out", "out/night1207/n36"]),
    ("pdf_печать", [VENV, "tools/probe_n37.py", "--out", "out/night1207/n37"]),
    ("axe_6_страниц", [VENV, "tools/probe_n41.py", "--out", "out/night1207/n41"]),
    ("поиск_enter", [VENV, "tools/probe_n43.py", "--out", "out/night1207/n43"]),
    ("с_диска", [VENV, "tools/probe_n45.py", "--out", "out/night1207/n45"]),
    ("производительность", [VENV, "tools/probe_n47.py", "--out", "out/night1207/n47"]),
    ("к_содержанию", [VENV, "tools/probe_n48.py", "--out", "out/night1207/n48"]),
]


def run(name, cmd, timeout=900):
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
        rc = p.returncode
        tail = (p.stdout or "").strip().splitlines()[-6:]
    except subprocess.TimeoutExpired:
        rc, tail = "timeout", []
    return {"прибор": name, "код": rc, "вердикт": "passed" if rc == 0 else "failed",
            "секунд": round(time.time() - t0, 1), "хвост": tail}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="all", choices=["all", "static", "browser"])
    a = ap.parse_args()
    out = os.path.join(ROOT, "out", "night1207", "final")
    os.makedirs(out, exist_ok=True)
    jobs = []
    if a.only in ("all", "static"):
        jobs += STATIC
    if a.only in ("all", "browser"):
        jobs += BROWSER
    rows = [run(n, c) for n, c in jobs]
    summary = {"приборов": len(rows),
               "passed": sum(1 for r in rows if r["вердикт"] == "passed"),
               "failed": sum(1 for r in rows if r["вердикт"] != "passed"),
               "время_сек": round(sum(r["секунд"] for r in rows), 1),
               "вердикт": "passed" if all(r["вердикт"] == "passed" for r in rows) else "failed"}
    with open(os.path.join(out, f"gate-{a.only}.json"), "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "rows": rows}, f, ensure_ascii=False, indent=1)
    for r in rows:
        print(f'{r["вердикт"]:7} {r["прибор"]:14} {r["код"]:>4}  {r["секунд"]:>6} с')
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["вердикт"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
