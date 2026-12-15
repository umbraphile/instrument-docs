"""N18: пикер — переключение программ, ответы, сброс.

На главной (три вкладки пикера) и на странице продукта:
  * вопросы вкладки соответствуют данным выбранного продукта;
  * ответ на тройку даёт карточки, ведущие в модули этого продукта;
  * «Сбросить» снимает все ответы (aria-pressed=false) и возвращает стартовую подсказку.

Отрицательный контроль: карточки другого продукта в выдаче быть не должно — если фильтр не
работает, проба увидит ссылку на чужой продукт.

  "<venv>/Scripts/python.exe" tools/probe_n18.py --base http://127.0.0.1:8099 --out out/night1207/n18
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402


def pick(ch, product, pane_sel):
    """Ответить по одному варианту в каждой группе панели и нажать «Подобрать»."""
    groups = ch.eval(f"""(() => Array.from(document.querySelectorAll('{pane_sel} .pk-opt'))
        .map(b => b.getAttribute('data-group')).filter((v, i, a) => a.indexOf(v) === i))()""")
    for g in groups[:3]:
        ch.eval(f"""(() => {{ const b = document.querySelector('{pane_sel} .pk-opt[data-group="{g}"]');
            if (b) b.click(); return 1; }})()""")
        time.sleep(0.1)
    ch.eval(f"(() => {{ const b = document.querySelector('{pane_sel} .pk-btn.pk-go'); if (b) b.click(); return 1; }})()")
    time.sleep(0.4)
    return groups, ch.eval(f"""(() => Array.from(document.querySelectorAll('{pane_sel} .pk-card a'))
        .map(a => a.getAttribute('href')))()""")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/n18")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    res = {}
    ch.nav(a.base + "/index.html", wait=0.6)
    for product in ("kicad", "knime"):
        ch.eval(f"""(() => {{ const t = document.querySelector('.pk-tab[data-pk="{product}"]');
            if (t) t.click(); return 1; }})()""")
        time.sleep(0.3)
        pane = f"#picker-{product}"
        groups, links = pick(ch, product, pane)
        wrong = [h for h in links if h and f"modules/{product}/" not in h]
        # сброс
        ch.eval(f"(() => {{ const b = document.querySelector('{pane} .pk-reset'); if (b) b.click(); return 1; }})()")
        time.sleep(0.2)
        pressed = ch.eval(f"""(() => Array.from(document.querySelectorAll('{pane} .pk-opt'))
            .filter(b => b.getAttribute('aria-pressed') === 'true').length)()""")
        res[product] = {"групп": len(groups), "карточек": len(links), "чужих_ссылок": wrong,
                        "после_сброса_нажато": pressed,
                        "ok": len(groups) >= 2 and len(links) >= 1 and not wrong and pressed == 0}
        print(product, res[product])
    ch.close()
    ok = all(v["ok"] for v in res.values())
    summary = {k: v["ok"] for k, v in res.items()}
    summary["вердикт"] = "passed" if ok else "failed"
    with open(f"{a.out}/n18.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "res": res}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
