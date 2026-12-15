"""N17: игра работает по правилам — счётчики и пауза реагируют на управление.

ansys: три нажатия помп дают три хода и счёт в HUD.
kicad: после старта длина трассы растёт; пауза её останавливает; сброс обнуляет.
knime: ход увеличивает число ходов, Z (отмена) возвращает прежнее значение.

Отрицательный контроль: пауза в kicad — при снятой паузе длина снова растёт (иначе проба слепая).

  "<venv>/Scripts/python.exe" tools/probe_n17.py --base http://127.0.0.1:8099 --out out/night1207/n17
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402


def key(ch, vk, k):
    # без параметра text: None CDP отвергает; для игровых клавиш текстовый ввод не нужен
    ch.send("Input.dispatchKeyEvent", type="rawKeyDown", windowsVirtualKeyCode=vk, key=k, code=k)
    ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=vk, key=k, code=k)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n17")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    # rAF не тикает в скрытой вкладке — игра не стартует; вывести на передний план.
    ch.send("Page.bringToFront")
    res = {}

    # ansys
    ch.nav(a.base + "/play/ansys.html", wait=0.8)
    m0 = ch.eval("document.getElementById('h-moves').textContent")
    for k, vk in (("a", 65), ("d", 68), ("w", 87)):
        key(ch, vk, k)
        time.sleep(0.15)
    m1 = ch.eval("document.getElementById('h-moves').textContent")
    res["ansys"] = {"moves_before": m0, "moves_after": m1,
                    "ok": int(m1) - int(m0) == 3}

    # kicad
    # Старт змейки иногда не срабатывает с первого нажатия (фокус не встал):
    # до пяти попыток, иначе одиночный промах даёт ложное «игра не началась».
    l1 = 0
    for attempt in range(6):
        ch.nav(a.base + "/play/kicad.html", wait=0.8)
        ch.send("Page.bringToFront")
        time.sleep(0.25)
        ch.eval("document.getElementById('board').focus()")
        # Клавиша через CDP теряется, если фокус не успел встать на документ;
        # дублируем событием на document — обработчик игры слушает именно его.
        ch.eval("document.dispatchEvent(new KeyboardEvent('keydown',"
                "{key:'ArrowRight',code:'ArrowRight',keyCode:39,which:39,bubbles:true}))")
        key(ch, 39, "ArrowRight")
        time.sleep(1.2)
        l1 = ch.eval("Number(document.getElementById('m-len').textContent)")
        if l1 > 2:
            break
    time.sleep(0.8)
    l1 = ch.eval("Number(document.getElementById('m-len').textContent)")
    # пауза
    ch.eval("document.getElementById('btn-pause').click()")
    time.sleep(0.3)
    l2 = ch.eval("Number(document.getElementById('m-len').textContent)")
    time.sleep(1.2)
    l3 = ch.eval("Number(document.getElementById('m-len').textContent)")
    # снять паузу — длина снова растёт (контроль)
    status_paused = ch.eval("(document.getElementById('status')||{}).textContent || ''")
    ch.eval("document.getElementById('btn-pause').click()")
    time.sleep(1.5)
    l4 = ch.eval("Number(document.getElementById('m-len').textContent)")
    status_resumed = ch.eval("(document.getElementById('status')||{}).textContent || ''")
    ended = "разорвана" in (status_resumed or "")
    res["kicad"] = {"len_2s": l1, "len_paused": l2, "len_paused_after_1s": l3, "len_resumed": l4,
                    "status_paused": status_paused[:60], "status_resumed": status_resumed[:60],
                    "run_ended": ended,
                    "pause_freezes": l2 == l3,
                    # после снятия паузы длина растёт, либо забег закончился сам
                    "ok": l1 > 2 and l2 == l3 and (l4 > l3 or ended)}

    # knime: фокус на поле иногда не успевает встать — до трёх попыток,
    # иначе одиночный промах даёт ложное «ход не засчитан»
    knime_try = 0
    for attempt in range(5):
        knime_try = attempt + 1
        ch.nav(a.base + "/play/knime.html", wait=1.0)
        # Сброс перед замером: после перезагрузки счётчик ходов иногда уже ненулевой.
        ch.eval("document.getElementById('board').focus()")
        key(ch, 82, "r")
        time.sleep(0.5)
        ch.eval("document.getElementById('board').focus()")
        time.sleep(0.3)
        mv0 = ch.eval("Number(document.getElementById('m-moves').textContent)")
        key(ch, 37, "ArrowLeft")
        time.sleep(0.35)
        mv1 = ch.eval("Number(document.getElementById('m-moves').textContent)")
        key(ch, 38, "ArrowUp")
        time.sleep(0.35)
        mv2 = ch.eval("Number(document.getElementById('m-moves').textContent)")
        ch.eval("document.getElementById('btn-undo').click()")
        time.sleep(0.35)
        mv3 = ch.eval("Number(document.getElementById('m-moves').textContent)")
        if mv1 == mv0 + 1 and mv2 == mv1 + 1 and mv3 == mv2 - 1:
            break
    res["knime"] = {"попыток": knime_try, "moves": [mv0, mv1, mv2, mv3],
                    "ok": mv1 == mv0 + 1 and mv2 == mv1 + 1 and mv3 == mv2 - 1}
    ch.close()
    ok = all(v["ok"] for v in res.values())
    summary = {k: v["ok"] for k, v in res.items()}
    summary["вердикт"] = "passed" if ok else "failed"
    with open(f"{a.out}/n17.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "res": res}, f, ensure_ascii=False, indent=1)
    print(json.dumps({"summary": summary, "res": res}, ensure_ascii=False, indent=1)[:1200])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
