"""F3: устойчивость игр — утечки, пауза при скрытой вкладке, память.

Меряет:
  1. Слушатели: вызовы addEventListener минус removeEventListener (счётчик из init-скрипта).
  2. Таймеры: setInterval/setTimeout созданы минус очищены.
  3. Скрытая вкладка: rAF-колбэки и рисующие вызовы 2d-контекста за 3 с при document.hidden = true.
  4. Память: JSHeapUsedSize на 30-й и 180-й секунде, рост в процентах.

Отрицательный контроль: при hidden=false те же счётчики обязаны быть > 0 (проба видит работу),
а подложенный таймер без очистки — попасть в счётчик.

Запуск:
  "<venv>/Scripts/python.exe" tools/probe_f3.py --base http://127.0.0.1:8099 --out out/night1207/r3 --soak 180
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
  const S = window.__probe = {listeners: 0, timers: 0, intervals: 0, raf: 0, ops: 0};
  const add = EventTarget.prototype.addEventListener;
  const rem = EventTarget.prototype.removeEventListener;
  EventTarget.prototype.addEventListener = function () { S.listeners++; return add.apply(this, arguments); };
  EventTarget.prototype.removeEventListener = function () { S.listeners--; return rem.apply(this, arguments); };
  const si = window.setInterval, ci = window.clearInterval, st = window.setTimeout, ct = window.clearTimeout;
  const live = new Set();
  window.setInterval = function () { const id = si.apply(window, arguments); live.add(id); S.intervals = live.size; return id; };
  window.clearInterval = function (id) { live.delete(id); S.intervals = live.size; return ci.call(window, id); };
  window.setTimeout = function () { S.timers++; return st.apply(window, arguments); };
  window.clearTimeout = function (id) { S.timers--; return ct.call(window, id); };
  const raf = window.requestAnimationFrame;
  window.requestAnimationFrame = function (cb) { return raf.call(window, function (t) { S.raf++; return cb(t); }); };
  const gc = CanvasRenderingContext2D.prototype;
  for (const m of ['fillRect','clearRect','drawImage','fill','stroke','fillText','strokeText','putImageData']) {
    const o = gc[m]; if (typeof o !== 'function') continue;
    gc[m] = function () { S.ops++; return o.apply(this, arguments); };
  }
})();
"""

VIS = r"""
(() => {
  const on = window.__visForce = !window.__visForce;
  Object.defineProperty(document, 'hidden', {configurable: true, get: () => on});
  Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => on ? 'hidden' : 'visible'});
  document.dispatchEvent(new Event('visibilitychange'));
  return on;
})()
"""


def snap(ch):
    return ch.eval("(() => ({...window.__probe}))()")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/r3")
    ap.add_argument("--soak", type=int, default=180)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    ch.send("Page.addScriptToEvaluateOnNewDocument", source=INIT)
    ch.send("Performance.enable")
    res = {"games": {}}

    for p in ("ansys", "kicad", "knime"):
        ch.nav(f"{a.base}/play/{p}.html", wait=1.0)
        ch.send("Performance.enable")
        heap0 = ch.eval("(() => { const m = performance.memory; return m ? m.usedJSHeapSize : null; })()")
        s0 = snap(ch)
        time.sleep(20)
        s1 = snap(ch)
        heap1 = ch.eval("(() => { const m = performance.memory; return m ? m.usedJSHeapSize : null; })()")

        # видимая вкладка: работает ли счётчик
        time.sleep(3)
        vis = snap(ch)
        vis_raf = vis["raf"] - s1["raf"]
        vis_ops = vis["ops"] - s1["ops"]

        # скрытая вкладка
        ch.eval(VIS)
        time.sleep(0.3)
        h0 = snap(ch)
        time.sleep(3)
        h1 = snap(ch)
        hidden_raf = h1["raf"] - h0["raf"]
        hidden_ops = h1["ops"] - h0["ops"]
        ch.eval(VIS)  # обратно в visible
        time.sleep(0.5)

        # soak
        rest = max(0, a.soak - 23)
        samples, nodes0, nodes1 = [], None, None
        nodes0 = ch.eval("document.getElementsByTagName('*').length")
        # ≥ 10 замеров: на пяти точках пила сборщика даёт разные знаки между прогонами
        step = max(6, rest // 12)
        spent = 0
        while spent < rest:
            time.sleep(min(step, rest - spent))
            spent += step
            samples.append(ch.eval("(() => { const m = performance.memory; return m ? m.usedJSHeapSize : null; })()"))
        s2 = snap(ch)
        nodes1 = ch.eval("document.getElementsByTagName('*').length")
        recent = [x for x in samples if x][1:] or [x for x in samples if x]
        heap2 = samples[-1] if samples else None
        heap_spread = (round((max(recent) - min(recent)) / min(recent) * 100, 2)
                       if len(recent) > 1 and min(recent) else None)
        # Пила сборщика мусора даёт размах без роста. Берём сдвиг середины:
        # среднее первой половины против средней второй.
        if len(recent) >= 4:
            h = len(recent) // 2
            a1 = sum(recent[:h]) / h
            a2 = sum(recent[h:]) / (len(recent) - h)
            heap_mid_pct = round((a2 - a1) / a1 * 100, 2) if a1 else None
        else:
            heap_mid_pct = heap_spread
        # Критерий роста по минимумам третей: пила сборщика мусора не сдвигает минимумы,
        # поэтому знак между прогонами не переворачивается.
        thirds_pct = None
        if len(recent) >= 6:
            k = max(2, len(recent) // 3)
            lo_first = min(recent[:k])
            lo_last = min(recent[-k:])
            thirds_pct = round((lo_last - lo_first) / lo_first * 100, 2) if lo_first else None
        g = {
            "listeners_end": s2["listeners"],
            "intervals_end": s2["intervals"],
            "timers_end": s2["timers"],
            "raf_total": s2["raf"],
            "ops_total": s2["ops"],
            "visible_raf_3s": vis_raf, "visible_ops_3s": vis_ops,
            "hidden_raf_3s": hidden_raf, "hidden_ops_3s": hidden_ops,
            "heap_20s": heap1, "heap_180s": heap2,
            "heap_samples": samples,
            "heap_spread_pct": heap_spread,
            "heap_mid_pct": heap_mid_pct,
            "heap_thirds_pct": thirds_pct,
            "heap_samples_n": len(recent),
            "heap_growth_pct": round((heap2 - heap1) / heap1 * 100, 2) if heap1 and heap2 else None,
            "nodes_start": nodes0, "nodes_end": nodes1,
            "listener_growth": s2["listeners"] - s1["listeners"],
            "interval_growth": s2["intervals"] - s1["intervals"],
            "timer_growth": s2["timers"] - s1["timers"],
        }
        res["games"][p] = g
        print(p, json.dumps(g, ensure_ascii=False))

    # отрицательный контроль: подложить неочищенный интервал и слушатель
    ch.nav(a.base + "/index.html", wait=0.5)
    c0 = snap(ch)
    ch.eval("""(() => { window.__leak1 = setInterval(() => {}, 1000);
        window.addEventListener('scroll', () => {}); return 1; })()""")
    c1 = snap(ch)
    res["negative_control"] = {"intervals_delta": c1["intervals"] - c0["intervals"],
                               "listeners_delta": c1["listeners"] - c0["listeners"]}
    ch.close()

    gs = res["games"].values()
    hidden_ok = all(g["hidden_raf_3s"] == 0 or g["hidden_ops_3s"] == 0 for g in gs)
    def mem_ok_one(g):
        # основной критерий — рост по минимумам третей ≤ 5 %; сдвиг середины — для сведения
        v = g.get("heap_thirds_pct")
        return v is not None and v <= 5

    mem_ok = all(mem_ok_one(g) for g in gs)
    dom_ok = all(g["nodes_end"] == g["nodes_start"] for g in gs)
    leak_ok = all(g["listener_growth"] <= 0 and g["interval_growth"] <= 0 for g in gs)
    visible_ok = all(g["visible_raf_3s"] > 0 for g in gs)
    res["summary"] = {
        "hidden_pause_ok": hidden_ok,
        "memory_ok": mem_ok,
        "dom_stable_ok": dom_ok,
        "leak_ok": leak_ok,
        "visible_work_ok": visible_ok,
        "negative_control": res["negative_control"],
        "neg_caught": res["negative_control"]["intervals_delta"] >= 1,
        "verdict": "passed" if (hidden_ok and mem_ok and dom_ok and leak_ok and visible_ok and
                                res["negative_control"]["intervals_delta"] >= 1) else "failed",
    }
    with open(f"{a.out}/f3.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps(res["summary"], ensure_ascii=False, indent=1))
    return 0 if res["summary"]["verdict"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
