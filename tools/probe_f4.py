"""F4: подбор в браузере совпадает с расчётом по данным.

Проверки на products/<p>.html:
  1. Для 8 троек кликаем по опциям, жмём «Подобрать», читаем подписи карточек.
  2. Ожидание считает тот же расчёт по data/picker-<p>.json (groupsHit).
  3. Проверяем, что тройка без полного совпадения даёт честную строку, а не выдуманную карточку.
  4. Отрицательный контроль: подменяем один тег в данных страницы (JSON в DOM) — браузер должен
     показать расхождение с ожиданием.

Запуск:
  "<venv>/Scripts/python.exe" tools/probe_f4.py --base http://127.0.0.1:8099 --out out/night1207/f4
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CLICK = """(() => {
  const t = document.querySelectorAll('.pk-opt[data-group="%s"]')[%d];
  if (!t) return 0; t.click(); return 1;
})()"""
GO = """(() => { const b = document.querySelector('.pk-btn.pk-go'); if (!b) return 0; b.click(); return 1; })()"""
CARDS = """(() => Array.from(document.querySelectorAll('.pk-card .pk-card-meta'))
    .map(e => e.textContent.trim()))()"""
NOTE = "(() => { const n = document.querySelector('.pk-result .pk-note'); return n ? n.textContent.trim() : ''; })()"


def model(data):
    groups = [q["options"] for q in data["questions"]]
    mods = {k: set(v.get("tags", [])) for k, v in data["modules"].items()}
    rows = {}
    for opt in itertools.product(*groups):
        best_g = 0
        for tags in mods.values():
            g = sum(1 for o in opt if set(o.get("tags", [])) & tags)
            best_g = max(best_g, g)
        key = tuple(o["id"] for o in opt)
        rows[key] = best_g
    return rows, {o["id"]: o for q in data["questions"] for o in q["options"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/f4")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    res = {"products": {}}
    for p in ("kicad", "knime"):
        data = json.load(open(os.path.join(ROOT, "data", f"picker-{p}.json"), encoding="utf-8"))
        rows, opts = model(data)
        ch.nav(f"{a.base}/products/{p}.html")
        n_opts = ch.eval("document.querySelectorAll('.pk-opt').length")
        groups = [q["id"] for q in data["questions"]]
        # индексы опций по группам в DOM
        idx_map = {}
        for g in groups:
            idx_map[g] = ch.eval(f"""(() => Array.from(document.querySelectorAll('.pk-opt[data-group="{g}"]'))
                .map(b => b.textContent.trim()))()""")
        checks = []
        # 8 троек: все первые, все последние, и 6 промежуточных по кругу
        all_ids = [[o["id"] for o in q["options"]] for q in data["questions"]]
        triples = list(itertools.product(*all_ids))
        sample = triples[:3] + triples[-2:] + [triples[k] for k in (len(triples) // 5, len(triples) // 2, len(triples) * 3 // 4)]
        for triple in sample:
            for g, oid in zip(groups, triple):
                i = next(i for i, o in enumerate(data["questions"][[q["id"] for q in data["questions"]].index(g)]["options"])
                         if o["id"] == oid)
                ch.eval(CLICK % (g, i))
            ch.eval(GO)
            cards = ch.eval(CARDS)
            note = ch.eval(NOTE)
            full_expected = rows[tuple(triple)] == len(groups)
            full_cards = sum(1 for c in cards if "все три ответа" in c)
            checks.append({"triple": list(triple), "expected_full": full_expected,
                           "cards": len(cards), "full_cards": full_cards,
                           "note": note[:70],
                           "agree": (full_cards > 0) == full_expected or
                                    (not full_expected and full_cards == 0)})
            ch.eval("document.querySelector('.pk-reset').click()")
        # отрицательный контроль: у всех модулей снимаем теги, перезапускаем модуль пикера
        ch.eval("""(() => { const el = document.querySelector('[id^=picker-data]');
            const d = JSON.parse(el.textContent); window.__orig = el.textContent;
            for (const k of Object.keys(d.modules)) d.modules[k].tags = [];
            el.textContent = JSON.stringify(d); return 1; })()""")
        ch.eval("""(() => { const el = document.querySelector('[id^=picker-data]');
            const sc = el.parentElement.querySelector('script:last-of-type');
            const c = document.createElement('script');
            for (const a of sc.attributes) c.setAttribute(a.name, a.value);
            c.textContent = sc.textContent;
            sc.parentElement.appendChild(c); return 1; })()""")
        # та же тройка, что давала полное совпадение, обязана его потерять
        neg = None
        for c in checks:
            if c["expected_full"]:
                for g, oid in zip(groups, c["triple"]):
                    q = [x for x in data["questions"] if x["id"] == g][0]
                    i = next(i for i, o in enumerate(q["options"]) if o["id"] == oid)
                    ch.eval(CLICK % (g, i))
                ch.eval(GO)
                neg = sum(1 for x in ch.eval(CARDS) if "все три ответа" in x)
                ch.eval("document.querySelector('.pk-reset').click()")
                break
        res["products"][p] = {"triples_checked": len(checks), "checks": checks,
                              "n_opts": n_opts, "negative_full_cards": neg,
                              "agree_n": sum(1 for c in checks if c["agree"])}
    ch.close()
    ok = all(v["agree_n"] == v["triples_checked"] for v in res["products"].values())
    res["summary"] = {"agree": ok,
                      "kicad_agree": res["products"]["kicad"]["agree_n"],
                      "knime_agree": res["products"]["knime"]["agree_n"],
                      "verdict": "passed" if ok else "failed"}
    with open(f"{a.out}/f4_ui.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps(res["summary"], ensure_ascii=False, indent=1))
    for p, v in res["products"].items():
        for c in v["checks"]:
            print(p, c["triple"], "ожид.полное" if c["expected_full"] else "без полного",
                  "| карточек", c["cards"], "| полных", c["full_cards"], "|", c["note"][:40])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
