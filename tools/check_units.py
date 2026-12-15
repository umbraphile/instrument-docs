"""Оракул конвертера единиц: схема data/units-conv.json, эталонные пары, круговой пересчёт,
рендер units_block и разбор встроенного JSON.

  python3 tools/check_units.py --json
  python3 tools/check_units.py --self-test   (мутант factor * 1.02 -> rc=2)
"""
from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.join(ROOT, "tools"))

TOL = 1e-9


def _close(a, b, tol=TOL):
    if a is None or b is None:
        return False
    scale = max(abs(a), abs(b), 1e-30)
    return abs(a - b) <= tol * scale


def _load():
    with open(os.path.join(DATA, "units-conv.json"), encoding="utf-8") as f:
        return json.load(f)


def _eval(expr, x):
    return eval(expr, {"__builtins__": {}}, {"x": x})


def _to_base(qty, unit, x):
    if qty.get("kind") == "temp":
        return _eval(unit["to_base"], x)
    return x * unit["factor"]


def _from_base(qty, unit, base):
    if qty.get("kind") == "temp":
        return _eval(unit["from_base"], base)
    return base / unit["factor"]


def _qty_map(doc):
    return {q["id"]: q for q in doc.get("quantities", []) if isinstance(q, dict) and q.get("id")}


def _find_unit(qty, uid):
    for u in qty.get("units", []):
        if u.get("id") == uid:
            return u
    return None


def check(doc, block_html=None):
    """Возвращает (провалы, проверок)."""
    fails = []
    checks = 0

    def ok(cond, msg):
        nonlocal checks
        checks += 1
        if not cond:
            fails.append(msg)

    qs = doc.get("quantities")
    ok(isinstance(qs, list), "нет списка quantities")
    if not isinstance(qs, list):
        return fails, checks
    ok(len(qs) == 13, "величин %d, ожидалось 13" % len(qs))

    seen_q = set()
    total_units = 0
    for q in qs:
        qid = q.get("id")
        ok(bool(qid), "величина без id")
        ok(qid not in seen_q, "повтор id величины: %s" % qid)
        seen_q.add(qid)
        ok(bool((q.get("title") or "").strip()), "%s: нет title" % qid)
        ok(bool((q.get("def") or "").strip()), "%s: нет def" % qid)
        ok(bool((q.get("note") or "").strip()), "%s: нет note" % qid)
        units = q.get("units")
        ok(isinstance(units, list) and len(units) >= 3, "%s: единиц меньше трёх" % qid)
        if not isinstance(units, list):
            continue
        total_units += len(units)
        seen_u = set()
        temp = q.get("kind") == "temp"
        for u in units:
            uid = u.get("id")
            ok(bool(uid), "%s: единица без id" % qid)
            ok(uid not in seen_u, "%s: повтор id единицы %s" % (qid, uid))
            seen_u.add(uid)
            ok(bool((u.get("name") or "").strip()), "%s/%s: нет name" % (qid, uid))
            ok(bool((u.get("sym") or "").strip()), "%s/%s: нет sym" % (qid, uid))
            if temp:
                ok(isinstance(u.get("to_base"), str) and "x" in u["to_base"],
                   "%s/%s: нет выражения to_base" % (qid, uid))
                ok(isinstance(u.get("from_base"), str) and "x" in u["from_base"],
                   "%s/%s: нет выражения from_base" % (qid, uid))
            else:
                f = u.get("factor")
                ok(isinstance(f, (int, float)) and f > 0, "%s/%s: factor не больше нуля" % (qid, uid))

    qmap = _qty_map(doc)

    def pair(qid, src, dst, value, expected):
        q = qmap.get(qid)
        if not q:
            ok(False, "нет величины %s" % qid)
            return
        us = _find_unit(q, src)
        ud = _find_unit(q, dst)
        if not us or not ud:
            ok(False, "нет единицы %s/%s->%s" % (qid, src, dst))
            return
        try:
            base = _to_base(q, us, value)
            got = _from_base(q, ud, base)
        except Exception as exc:  # noqa: BLE001
            ok(False, "%s: ошибка пересчёта %s" % (qid, exc))
            return
        ok(_close(got, expected, 1e-9),
           "%s: %g %s -> %.17g %s, ожидалось %.17g" % (qid, value, src, got, dst, expected))

    pair("force", "kgf", "N", 1, 9.80665)
    pair("force", "lbf", "N", 1, 4.4482216152605)
    pair("pressure", "bar", "MPa", 1, 0.1)
    pair("pressure", "psi", "MPa", 1, 0.006894757293168)
    pair("pressure", "kgfcm2", "MPa", 1, 0.0980665)
    pair("moment", "lbfft", "Nm", 1, 1.3558179483314)
    pair("temp", "C", "K", 0, 273.15)
    pair("temp", "C", "F", 0, 32)
    pair("temp", "C", "F", 100, 212)
    pair("temp", "C", "K", 100, 373.15)
    pair("speed", "kmh", "ms", 1, 0.2777777777777778)
    pair("density", "kgm3", "tmm3", 7850, 7.85e-9)
    pair("power", "mW", "W", 1, 0.001)
    pair("thermal", "WmmK", "WmK", 1, 1000)
    pair("thermal", "mWmmK", "WmK", 1, 1)
    pair("resistivity", "Ohmmm2m", "Ohmm", 0.0172, 1.72e-08)
    pair("resistivity", "Ohmcm", "Ohmm", 1, 0.01)
    pair("visc_dyn", "mPas", "Pas", 1, 0.001)
    pair("visc_dyn", "P", "Pas", 1, 0.1)
    pair("visc_kin", "cSt", "m2s", 1, 1e-06)
    pair("visc_kin", "mm2s", "cSt", 15, 15)

    # «мВт» означает милливатт (0,001 Вт), «МВт» означает мегаватт
    pq = qmap.get("power")
    if pq:
        mw = _find_unit(pq, "mW")
        ok(mw is not None and mw.get("sym") == "мВт", "power: мВт не милливатт")
        if mw:
            ok(_close(mw.get("factor", 0), 0.001), "power: factor мВт не 0.001")
        for u in pq.get("units", []):
            ok("МВт" not in (u.get("sym") or "") and "MW" != u.get("id"),
               "power: в списке мегаватт вместо милливатта")

    # круговой пересчёт каждой единицы: value -> base -> value
    for q in qs:
        qid = q.get("id")
        units = q.get("units") or []
        for u in units:
            for x in (1.0, 2.5):
                try:
                    base = _to_base(q, u, x)
                    back = _from_base(q, u, base)
                except Exception as exc:  # noqa: BLE001
                    ok(False, "%s/%s: круговая ошибка %s" % (qid, u.get("id"), exc))
                    continue
                ok(_close(back, x, 1e-9),
                   "%s/%s: круг не сходится при x=%g: %r" % (qid, u.get("id"), x, back))

    # рендер блока и разбор JSON
    if block_html is not None:
        ok("<select" in block_html, "units_block: нет <select>")
        ok('data-conv-out' in block_html, "units_block: нет tbody data-conv-out")
        ok('id="units-conv-data"' in block_html, "units_block: нет JSON-скрипта")
        marker = 'id="units-conv-data">'
        i = block_html.find(marker)
        j = block_html.find("</script>", i) if i >= 0 else -1
        ok(i >= 0 and j > i, "units_block: JSON-скрипт не закрыт")
        if i >= 0 and j > i:
            raw = block_html[i + len(marker):j]
            try:
                parsed = json.loads(raw)
                ok(isinstance(parsed.get("quantities"), list) and len(parsed["quantities"]) == 13,
                   "units_block: JSON разобран, но величин не 13")
            except ValueError as exc:
                ok(False, "units_block: JSON не разбирается: %s" % exc)

    return fails, checks, total_units


def run(doc, with_block=True):
    block_html = None
    if with_block:
        from blocks_units import units_block
        block_html = units_block(DATA)
    res = check(doc, block_html)
    if len(res) == 2:
        fails, checks = res
        units = 0
    else:
        fails, checks, units = res
    return {
        "величин": len(doc.get("quantities", [])),
        "единиц": units,
        "проверок": checks,
        "провалов": len(fails),
        "ошибки": fails[:20],
    }


def self_test():
    doc = _load()
    clean = run(doc)
    mutant = json.loads(json.dumps(doc))
    done = False
    for q in mutant["quantities"]:
        for u in q["units"]:
            if isinstance(u.get("factor"), (int, float)):
                u["factor"] = u["factor"] * 1.02
                done = True
                break
        if done:
            break
    bad = run(mutant, with_block=False)
    caught = clean["провалов"] == 0 and bad["провалов"] > 0
    out = {"чистый": clean, "мутант": bad, "мутант_пойман": caught}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if clean["провалов"] != 0:
        return 1
    return 2 if caught else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    doc = _load()
    summary = run(doc)
    print(json.dumps(summary, ensure_ascii=False, indent=1 if a.json else None))
    return 0 if summary["провалов"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
