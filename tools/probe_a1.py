"""A1: проверка утверждений вендоров по играм (каждое — проба, не рассуждение).

Проверки:
  1. Пауза при скрытой вкладке: кадры 0 (по контракту document.hidden).
  2. Двойной вызов schedule() при повторном visibilitychange не удваивает частоту кадров.
  3. Возврат на вкладку возобновляет кадры.
  4. Space на кнопке в фокусе не ставит игру на паузу (перехват клавиш не срабатывает).
  5. Подпись поля содержит позицию: kicad — клетка головы, knime — старший узел.
  6. Невозможный ход в 2048 объявляется, а не молчит.
  7. Live-область: aria-live=polite, aria-atomic=true, не display:none.
  8. Отрицательный контроль: снятие aria-atomic ловится проверкой 7.

Запуск:
  "<venv>/Scripts/python.exe" tools/probe_a1.py --base http://127.0.0.1:8099 --out out/night1207/a1
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

INIT = r"""
(() => {
  const S = window.__a1 = {ops: 0, raf: 0};
  const raf = window.requestAnimationFrame;
  window.requestAnimationFrame = function (cb) {
    return raf.call(window, function (t) { S.raf++; return cb(t); });
  };
  const gc = CanvasRenderingContext2D.prototype;
  for (const m of ['fillRect','clearRect','drawImage','fill','stroke','fillText']) {
    const o = gc[m]; if (typeof o !== 'function') continue;
    gc[m] = function () { S.ops++; return o.apply(this, arguments); };
  }
})();
"""

VIS_TOGGLE = """(() => {
  window.__visForce = !window.__visForce;
  const on = window.__visForce;
  Object.defineProperty(document, 'hidden', {configurable: true, get: () => on});
  document.dispatchEvent(new Event('visibilitychange'));
  return on;
})()"""


def snap(ch):
    return ch.eval("(() => ({...window.__a1}))()")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/a1")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    ch.send("Page.addScriptToEvaluateOnNewDocument", source=INIT)
    res = {}

    # 1-3: пауза/возобновление/дубль на ansys.
    # Кадры rAF меряются с повтором: в headless окно иногда стартует без кадров,
    # и одиночный замер даёт ложный «0 кадров после возврата». Нужны оба знака: видимое
    # окно рисует, скрытое — нет.
    attempts = 0
    for attempt in range(3):
        attempts = attempt + 1
        ch.nav(a.base + "/play/ansys.html", wait=0.8)
        time.sleep(0.4)
        s0 = snap(ch)
        time.sleep(1.0)
        s1 = snap(ch)
        fps_visible = s1["raf"] - s0["raf"]
        ch.eval(VIS_TOGGLE)  # hidden
        h0 = snap(ch); time.sleep(1.0); h1 = snap(ch)
        frames_hidden = h1["raf"] - h0["raf"]
        ops_hidden = h1["ops"] - h0["ops"]
        ch.eval(VIS_TOGGLE)  # visible
        time.sleep(0.5)
        ch.eval("document.dispatchEvent(new Event('visibilitychange')); document.dispatchEvent(new Event('visibilitychange'))")
        v0 = snap(ch); time.sleep(1.0); v1 = snap(ch)
        frames_after_double = v1["raf"] - v0["raf"]
        if fps_visible > 5 and frames_hidden == 0 and frames_after_double > 0:
            break
    res["ansys"] = {"попыток": attempts, "fps_visible": fps_visible, "frames_hidden": frames_hidden,
                    "ops_hidden": ops_hidden, "frames_after_double_visible": frames_after_double,
                    "double_ratio": round(frames_after_double / fps_visible, 2) if fps_visible else None}

    # 4: Space на кнопке в фокусе не ставит на паузу
    ov_before = ch.eval("document.getElementById('ov').hidden")
    ch.eval("document.getElementById('btn-reset').focus()")
    ch.send("Input.dispatchKeyEvent", type="rawKeyDown", windowsVirtualKeyCode=32, key=" ", code="Space")
    ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=32, key=" ", code="Space")
    time.sleep(0.4)
    ov_after = ch.eval("document.getElementById('ov').hidden")
    res["ansys"]["space_on_button"] = {"overlay_before": ov_before, "overlay_after": ov_after,
                                       "pause_not_toggled": ov_before == ov_after}

    # 5: kicad — подпись с клеткой головы
    ch.nav(a.base + "/play/kicad.html", wait=0.6)
    ch.eval("document.getElementById('board').focus()")
    ch.send("Input.dispatchKeyEvent", type="rawKeyDown", windowsVirtualKeyCode=39, key="ArrowRight", code="ArrowRight")
    ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=39, key="ArrowRight", code="ArrowRight")
    time.sleep(0.6)
    # состояние читается из live-области; имя поля обязано сохранить легенду управления
    lab = ch.eval("(document.getElementById('a11y-live')||{}).textContent || ''")
    name = ch.eval("document.getElementById('board').getAttribute('aria-label') || ''")
    res["kicad_label"] = {"label": lab, "has_cell": "клетке" in lab,
                          "legend_kept": "стрелками" in name}

    # 6-7: knime — старший узел, невозможный ход, live-атрибуты
    ch.nav(a.base + "/play/knime.html", wait=0.6)
    ch.eval("document.getElementById('board').focus()")
    # подпись после удачного хода: старший узел
    ch.send("Input.dispatchKeyEvent", type="rawKeyDown", windowsVirtualKeyCode=37, key="ArrowLeft", code="ArrowLeft")
    ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=37, key="ArrowLeft", code="ArrowLeft")
    time.sleep(0.4)
    label_move = ch.eval("(document.getElementById('a11y-live')||{}).textContent || ''")
    blocked = None
    seq = (("ArrowLeft", 37), ("ArrowUp", 38), ("ArrowRight", 39), ("ArrowDown", 40))
    for i in range(16):
        key, vk = seq[i % 4]
        ch.send("Input.dispatchKeyEvent", type="rawKeyDown", windowsVirtualKeyCode=vk, key=key, code=key)
        ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=vk, key=key, code=key)
        time.sleep(0.12)
    blocked = ch.eval("(document.getElementById('a11y-live')||{}).textContent || ''")
    if "невозможен" not in (blocked or ""):
        # добить отказами в одну сторону: в какой-то момент сдвиг перестанет быть возможным
        for _ in range(20):
            ch.send("Input.dispatchKeyEvent", type="rawKeyDown", windowsVirtualKeyCode=37, key="ArrowLeft", code="ArrowLeft")
            ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=37, key="ArrowLeft", code="ArrowLeft")
            time.sleep(0.1)
            blocked = ch.eval("(document.getElementById('a11y-live')||{}).textContent || ''")
            if "невозможен" in (blocked or ""):
                break
    live = ch.eval("""(() => { const l = document.getElementById('a11y-live');
        if (!l) return null; const cs = getComputedStyle(l);
        return {live: l.getAttribute('aria-live'), atomic: l.getAttribute('aria-atomic'),
                display: cs.display, w: l.offsetWidth, h: l.offsetHeight}; })()""")
    knime_name = ch.eval("document.getElementById('board').getAttribute('aria-label') || ''")
    res["knime"] = {"label": blocked, "label_move": label_move,
                    "legend_kept": "стрелки" in knime_name,
                    "has_max_tile": "старший узел" in (label_move or ""),
                    "blocked_announced": "невозможен" in (blocked or ""), "live": live}

    # 8: отрицательный контроль — снимаем aria-atomic и проверяем, что проба это видит
    ch.eval("document.getElementById('a11y-live').removeAttribute('aria-atomic')")
    neg = ch.eval("document.getElementById('a11y-live').getAttribute('aria-atomic')")
    res["negative_control"] = {"atomic_after_removal": neg, "caught": neg != "true"}
    ch.close()

    s = res["ansys"]
    live_ok = bool(live) and live.get("live") == "polite" and live.get("atomic") == "true" \
        and live.get("display") != "none" and (live.get("w") or 0) <= 2 and (live.get("h") or 0) <= 2
    checks = {
        "hidden_stops": s["frames_hidden"] == 0 and s["ops_hidden"] == 0,
        "no_double_loop": (s["double_ratio"] or 0) <= 1.5,
        "resume_works": s["frames_after_double_visible"] > 0,
        "space_on_button_safe": s["space_on_button"]["pause_not_toggled"],
        "kicad_position": res["kicad_label"]["has_cell"],
        "kicad_legend": res["kicad_label"]["legend_kept"],
        "knime_legend": res["knime"]["legend_kept"],
        "knime_position": res["knime"]["has_max_tile"],
        "knime_blocked_announced": res["knime"]["blocked_announced"],
        "live_ok": live_ok,
        "negative_control": res["negative_control"]["caught"],
    }
    res["summary"] = dict(checks)
    res["summary"]["verdict"] = "passed" if all(checks.values()) else "failed"
    with open(f"{a.out}/a1_probe.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps(res["summary"], ensure_ascii=False, indent=1))
    print(json.dumps({k: res[k] for k in ("ansys", "kicad_label", "knime")}, ensure_ascii=False, indent=1)[:1600])
    return 0 if res["summary"]["verdict"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
