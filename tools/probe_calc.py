"""Проба C1: калькуляторы формул на странице formulas.html через CDP.

Что проверяется для каждой карточки form.calc-card[data-calc]:
  * значение по умолчанию в [data-out] совпадает с пересчётом Питона (def-входы, decimals, unit);
  * смена одного поля через native setter + InputEvent меняет output и совпадает с пересчётом;
  * пустое поле даёт текст «Введите число» и data-state="err";
  * отрицательное значение при min >= 0 даёт «Значение должно быть больше 0» и data-state="err";
  * кнопка Сбросить возвращает значения по умолчанию и исходный результат;
  * ошибок JS (Runtime.exceptionThrown и console.error) ноль.

Если блока #calc на странице нет: печать {"вердикт":"failed","причина":"нет #calc"}, rc=2.
Иначе JSON пишется в <out>/probe.json, rc=0 при всех совпадениях, rc=1 при провалах.

Запуск (venv-питон стенда):
  "<venv>/Scripts/python.exe" tools/probe_calc.py --base http://127.0.0.1:8099 --out out/n1412/calc
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402
from check_calc import eval_expr, load_doc  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ERR_NUMBER = "Введите число"
ERR_MIN = "Значение должно быть больше 0"


class EventTap:
    """Прокси websocket: запоминает события CDP, которые send() иначе выбрасывает."""

    def __init__(self, ws, sink):
        self._ws = ws
        self._sink = sink

    def __getattr__(self, name):
        return getattr(self._ws, name)

    async def recv(self):
        raw = await self._ws.recv()
        try:
            msg = json.loads(raw)
        except ValueError:
            return raw
        if msg.get("method") in ("Runtime.exceptionThrown", "Runtime.consoleAPICalled"):
            self._sink.append(msg)
        return raw


def event_text(msg):
    method = msg.get("method")
    params = msg.get("params") or {}
    if method == "Runtime.exceptionThrown":
        d = params.get("exceptionDetails") or {}
        exc = d.get("exception") or {}
        text = exc.get("description") or d.get("text") or "exception"
        return str(text).split("\n")[0]
    if method == "Runtime.consoleAPICalled":
        if params.get("type") != "error":
            return None
        parts = [str(a.get("value", a.get("description", a.get("type", "?"))))
                 for a in (params.get("args") or [])]
        return "console.error: " + " ".join(parts)[:300]
    return None


def js_str(value):
    return json.dumps(value, ensure_ascii=False)


JS_STATE = r"""
((cid) => {
  const f = document.querySelector('form.calc-card[data-calc="' + cid + '"]');
  if (!f) return null;
  const o = f.querySelector('[data-out]');
  const inputs = {};
  f.querySelectorAll('input[data-k]').forEach((el) => {
    inputs[el.getAttribute('data-k')] = el.value;
  });
  return {out: o ? o.textContent : null, state: o ? o.getAttribute('data-state') : null,
          inputs: inputs, inputs_count: f.querySelectorAll('input[data-k]').length};
})(%s)
"""

JS_SET = r"""
((id, value) => {
  const el = document.getElementById(id);
  if (!el) return false;
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
  setter.call(el, value);
  el.dispatchEvent(new InputEvent('input', {bubbles: true, inputType: 'insertText', data: value}));
  return true;
})(%s, %s)
"""

JS_RESET = r"""
((cid) => {
  const f = document.querySelector('form.calc-card[data-calc="' + cid + '"]');
  if (!f) return false;
  const b = f.querySelector('[data-reset]');
  if (!b) return false;
  b.click();
  return true;
})(%s)
"""


def out_number(text):
    m = re.match(r"^\s*(-?\d+(?:\.\d+)?)", text or "")
    return float(m.group(1)) if m else None


def same_out(text, value, decimals, unit):
    """Сверка текста output с Питон-значением: строка либо число с тем же округлением."""
    want = ("%.*f" % (decimals, value)) + ((" " + unit) if unit else "")
    if (text or "") == want:
        return True
    num = out_number(text)
    if num is None:
        return False
    ref = float("%.*f" % (decimals, value))
    if abs(num - ref) > 1e-9 * max(1.0, abs(ref)):
        return False
    if unit and not (text or "").rstrip().endswith(unit):
        return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/n1412/calc")
    ap.add_argument("--page", default="formulas.html")
    a = ap.parse_args()
    out_dir = a.out if os.path.isabs(a.out) else os.path.join(ROOT, a.out)
    os.makedirs(out_dir, exist_ok=True)
    out_json = os.path.join(out_dir, "probe.json")
    url = a.base.rstrip("/") + "/" + a.page.lstrip("/")

    doc = load_doc()
    items = doc.get("items", [])

    ch = Chrome()
    ch.connect("about:blank")
    sink = []
    ch.ws = EventTap(ch.ws, sink)
    ch.nav(url, wait=0.8)

    has_calc = bool(ch.eval("!!document.querySelector('#calc')"))
    if not has_calc:
        res = {"вердикт": "failed", "причина": "нет #calc"}
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
        print(json.dumps(res, ensure_ascii=False))
        ch.close()
        return 2

    cards = []
    counts = {"def_ok": 0, "change_ok": 0, "empty_ok": 0, "min_ok": 0, "reset_ok": 0}

    for it in items:
        cid = it["id"]
        unit = it.get("unit", "")
        decimals = int(it.get("decimals", 2))
        defs = {inp["k"]: inp["def"] for inp in it["inputs"]}
        def_value = eval_expr(it["expr"], defs)
        card = {"id": cid}

        state = ch.eval(JS_STATE % js_str(cid))
        if not state:
            card["ошибка"] = "карточка не найдена"
            cards.append(card)
            continue

        # 1. значение по умолчанию
        card["по_умолчанию"] = {
            "output": state.get("out"), "state": state.get("state"),
            "ожидалось": "%.*f %s" % (decimals, def_value, unit),
            "ok": state.get("state") == "ok" and same_out(state.get("out"), def_value, decimals, unit),
        }
        if card["по_умолчанию"]["ok"]:
            counts["def_ok"] += 1

        # 2. смена одного поля: первый тест, где поле отличается от def
        pick = None
        for test in it.get("tests", []):
            for inp in it["inputs"]:
                k = inp["k"]
                if abs(float(test["in"][k]) - float(defs[k])) > 1e-12:
                    pick = (k, test["in"][k])
                    break
            if pick:
                break
        change = {"ok": False}
        if pick:
            k, new_value = pick
            merged = dict(defs)
            merged[k] = new_value
            want_value = eval_expr(it["expr"], merged)
            before = state.get("out")
            fid = "calc-%s-%s" % (cid, k)
            ch.eval(JS_SET % (js_str(fid), js_str(str(new_value))))
            got = None
            changed = False
            deadline = time.time() + 2.0
            while time.time() < deadline:
                got = ch.eval(JS_STATE % js_str(cid))
                if got and got.get("out") != before:
                    changed = True
                    break
                time.sleep(0.05)
            ok_change = bool(got and changed and got.get("state") == "ok"
                             and same_out(got.get("out"), want_value, decimals, unit))
            change = {"k": k, "было": defs[k], "стало": new_value,
                      "ожидалось": "%.*f %s" % (decimals, want_value, unit),
                      "получено": got.get("out") if got else None,
                      "output_сменился": changed, "ok": ok_change}
            if ok_change:
                counts["change_ok"] += 1
        card["смена_поля"] = change

        # 3. пустое поле
        fid = "calc-%s-%s" % (cid, it["inputs"][0]["k"])
        ch.eval(JS_SET % (js_str(fid), js_str("")))
        got = ch.eval(JS_STATE % js_str(cid))
        empty_ok = bool(got and got.get("out") == ERR_NUMBER and got.get("state") == "err")
        card["пустое_поле"] = {"ответ": got.get("out") if got else None,
                              "state": got.get("state") if got else None, "ok": empty_ok}
        if empty_ok:
            counts["empty_ok"] += 1

        # 4. сброс возвращает def
        ch.eval(JS_RESET % js_str(cid))
        got = ch.eval(JS_STATE % js_str(cid))
        restored = bool(got and all(
            abs(float(got["inputs"].get(inp["k"], "nan")) - float(inp["def"])) < 1e-12
            for inp in it["inputs"])) if got else False
        reset_ok = bool(restored and got.get("state") == "ok"
                        and same_out(got.get("out"), def_value, decimals, unit))
        card["сброс"] = {"восстановлены_поля": restored,
                         "output": got.get("out") if got else None, "ok": reset_ok}
        if reset_ok:
            counts["reset_ok"] += 1

        # 5. нарушение min: отрицательное значение
        ch.eval(JS_SET % (js_str(fid), js_str("-5")))
        got = ch.eval(JS_STATE % js_str(cid))
        min_ok = bool(got and got.get("out") == ERR_MIN and got.get("state") == "err")
        card["min"] = {"ответ": got.get("out") if got else None,
                       "state": got.get("state") if got else None, "ok": min_ok}
        if min_ok:
            counts["min_ok"] += 1
        ch.eval(JS_RESET % js_str(cid))

        cards.append(card)

    time.sleep(0.25)
    try:
        ch.eval("1")
    except Exception:  # noqa: BLE001
        pass
    errors = [t for t in (event_text(m) for m in sink) if t]
    ch.close()

    cards_ok = len(cards) == len(items) and len(items) > 0
    all_ok = (cards_ok and counts["def_ok"] == len(items) and counts["change_ok"] == len(items)
              and counts["empty_ok"] == len(items) and counts["min_ok"] == len(items)
              and counts["reset_ok"] == len(items) and not errors)
    res = {
        "вердикт": "passed" if all_ok else "failed",
        "base": a.base,
        "страница": a.page,
        "калькуляторов": len(items),
        "карточек_на_странице": len(cards),
        "сводка": {**counts, "всего": len(items), "ошибок_js": len(errors)},
        "ошибки_js": errors[:10],
        "по_карточкам": cards,
    }
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps({"вердикт": res["вердикт"], "сводка": res["сводка"],
                      "ошибки_js": res["ошибки_js"]}, ensure_ascii=False, indent=1))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
