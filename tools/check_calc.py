"""Оракул волны C1: калькуляторы формул (data/calc.json + tools/blocks_calc.py).

Что проверяется:
  1) схема data/calc.json: обязательные поля, типы, уникальность id, ровно 12 калькуляторов;
     k входов — корректные идентификаторы, уникальные в пределах карточки; def >= min;
  2) expr: только арифметика (+ - * /), Math.pow, Math.sqrt, Math.PI и имена inputs[].k;
  3) математика: expr считается в Питоне (безопасный разбор ast с math) для def-входов и всех
     tests; результат сверяется с expect с относительным допуском 1e-6;
  4) осмысленность tests: все входы заданы, числа конечные, при min > 0 значение строго
     положительно и не ниже min; у каждого калькулятора есть тест, отличный от def-набора;
  5) разметка: calc_block() возвращает <section id="calc">, 12 карточек, JSON в
     <script id="calc-data"> парсится, тестовых полей в нём нет, поля и id совпадают с данными.

Флаги:
  --json       итог в JSON;
  --self-test  мутант: ожидание одного теста умножается на 1.1; оракул обязан поймать
               мутанта и вернуть rc=2 со строкой «мутант пойман».

Коды: 0 чисто, 2 самотест поймал мутанта, 1 провалы или мутант не пойман, 3 нет входа.
"""
import argparse
import ast
import copy
import html
import json
import keyword
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
EXPECTED = 12
REL_TOL = 1e-6
REQUIRED = ("id", "title", "formula", "result", "unit", "decimals",
            "inputs", "expr", "note", "error", "tests")
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
RESERVED = {"pi", "sqrt", "pow", "math", "Math"}
TOKENS = ("text", "muted", "panel", "line", "accent", "ok", "bad", "warn", "radius")


# ------------------------------------------------------------------ выражение

def expr_problem(expr, names):
    """Проверка допустимости expr; None если выражение в разрешённом подмножестве."""
    if not isinstance(expr, str) or not expr.strip():
        return "expr пуст"
    if re.search(r"[^A-Za-z0-9_+\-*/().,\s]", expr):
        return "expr: недопустимые символы"
    if "**" in expr or "//" in expr:
        return "expr: оператор ** или // запрещён"
    rest = expr.replace("Math.pow", " ").replace("Math.sqrt", " ").replace("Math.PI", " ")
    if "Math" in rest:
        return "expr: из Math разрешены только pow, sqrt, PI"
    for m in re.finditer(r"[A-Za-z_][A-Za-z0-9_]*", rest):
        if m.group(0) not in names:
            return "expr: неизвестное имя %s" % m.group(0)
    if not re.search(r"[0-9A-Za-z)]", rest):
        return "expr: нет операндов"
    return None


def to_python(expr):
    return (expr.replace("Math.pow", "pow").replace("Math.sqrt", "sqrt")
            .replace("Math.PI", "pi"))


def eval_expr(expr, values):
    """Та же математика, что в браузере: безопасный разбор ast, функции math."""
    tree = ast.parse(to_python(expr), mode="eval")

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.BinOp):
            left, right = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right
            raise ValueError("оператор не разрешён")
        if isinstance(node, ast.UnaryOp):
            val = ev(node.operand)
            if isinstance(node.op, ast.USub):
                return -val
            if isinstance(node.op, ast.UAdd):
                return +val
            raise ValueError("унарный оператор не разрешён")
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise ValueError("не числовая константа")
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id == "pi":
                return math.pi
            if node.id in values:
                return float(values[node.id])
            raise ValueError("неизвестное имя " + node.id)
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in ("pow", "sqrt"):
                raise ValueError("вызов функции не разрешён")
            if node.keywords:
                raise ValueError("именованные аргументы не разрешены")
            args = [ev(a) for a in node.args]
            if node.func.id == "sqrt":
                if len(args) != 1:
                    raise ValueError("sqrt: один аргумент")
                return math.sqrt(args[0])
            if len(args) != 2:
                raise ValueError("pow: два аргумента")
            return math.pow(args[0], args[1])
        raise ValueError("узел не разрешён: " + type(node).__name__)

    return ev(tree)


def is_num(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def close(got, expect):
    return abs(got - expect) <= REL_TOL * max(abs(expect), 1e-12)


# ------------------------------------------------------------------ схема и математика

def check_items(doc):
    """Полная проверка данных. Возвращает (отчёт, проблемы)."""
    problems = []
    items = doc.get("items") if isinstance(doc, dict) else None
    if not isinstance(items, list):
        return {"калькуляторов": 0, "тестов": 0, "провалов": 1, "def_посчитано": 0,
                "тестов_совпало": 0, "тестов_всего": 0}, ["в документе нет списка items"]
    if len(items) != EXPECTED:
        problems.append("калькуляторов %d, ожидалось %d" % (len(items), EXPECTED))

    seen_ids = set()
    tests_total = tests_ok = defs_ok = 0
    for idx, it in enumerate(items):
        tag = "items[%d]" % idx
        if not isinstance(it, dict):
            problems.append("%s: не объект" % tag)
            continue
        missing = [k for k in REQUIRED if k not in it]
        if missing:
            problems.append("%s: нет полей %s" % (tag, ", ".join(missing)))
            continue
        cid = it.get("id")
        if not isinstance(cid, str) or not IDENT.match(cid or ""):
            problems.append("%s: некорректный id %r" % (tag, cid))
            continue
        tag = "калькулятор %s" % cid
        if cid in seen_ids:
            problems.append("%s: id повторяется" % tag)
        seen_ids.add(cid)
        for key in ("title", "formula", "result", "unit", "note", "error"):
            val = it.get(key)
            if not isinstance(val, str) or not val.strip():
                problems.append("%s: поле %s пустое или не строка" % (tag, key))
        dec = it.get("decimals")
        if isinstance(dec, bool) or not isinstance(dec, int) or dec < 0 or dec > 12:
            problems.append("%s: decimals вне 0..12" % tag)
        inputs = it.get("inputs")
        if not isinstance(inputs, list) or not inputs:
            problems.append("%s: inputs пуст" % tag)
            continue
        names = {}
        bad_inputs = False
        for inp in inputs:
            if not isinstance(inp, dict):
                problems.append("%s: вход не объект" % tag)
                bad_inputs = True
                continue
            k = inp.get("k")
            if not isinstance(k, str) or not IDENT.match(k) or keyword.iskeyword(k) or k in RESERVED:
                problems.append("%s: некорректное имя входа %r" % (tag, k))
                bad_inputs = True
                continue
            if k in names:
                problems.append("%s: имя входа %s повторяется" % (tag, k))
                bad_inputs = True
                continue
            for key in ("label", "unit"):
                if not isinstance(inp.get(key), str) or not inp.get(key, "").strip():
                    problems.append("%s: у входа %s пустое поле %s" % (tag, k, key))
            if not is_num(inp.get("def")) or not is_num(inp.get("min")):
                problems.append("%s: у входа %s def/min не числа" % (tag, k))
                bad_inputs = True
                continue
            if inp["def"] < inp["min"]:
                problems.append("%s: у входа %s def %s ниже min %s" % (tag, k, inp["def"], inp["min"]))
            if inp["min"] > 0 and inp["def"] <= 0:
                problems.append("%s: у входа %s def не положителен при min > 0" % (tag, k))
            names[k] = inp
        if bad_inputs or not names:
            continue
        expr = it.get("expr")
        prob = expr_problem(expr, set(names))
        if prob:
            problems.append("%s: %s" % (tag, prob))
            continue
        defs = {k: inp["def"] for k, inp in names.items()}
        try:
            value = eval_expr(expr, defs)
            if not math.isfinite(value):
                problems.append("%s: def-результат не конечен" % tag)
            else:
                defs_ok += 1
        except Exception as exc:  # noqa: BLE001
            problems.append("%s: def-набор не считается: %s" % (tag, exc))
        tests = it.get("tests")
        if not isinstance(tests, list) or not tests:
            problems.append("%s: tests пуст" % tag)
            continue
        alt = False
        for t_idx, test in enumerate(tests):
            tests_total += 1
            ttag = "%s tests[%d]" % (tag, t_idx)
            if not isinstance(test, dict) or not isinstance(test.get("in"), dict):
                problems.append("%s: нет объекта in" % ttag)
                continue
            values = test["in"]
            if set(values) != set(names):
                problems.append("%s: набор входов не совпадает с inputs" % ttag)
                continue
            bad = False
            for k, v in values.items():
                if not is_num(v):
                    problems.append("%s: вход %s не число" % (ttag, k))
                    bad = True
                    continue
                low = names[k]["min"]
                if v < low:
                    problems.append("%s: вход %s = %s ниже min %s" % (ttag, k, v, low))
                    bad = True
                if low > 0 and v <= 0:
                    problems.append("%s: вход %s = %s не положителен при min > 0" % (ttag, k, v))
                    bad = True
            expect = test.get("expect")
            if not is_num(expect):
                problems.append("%s: expect не число" % ttag)
                continue
            if bad:
                continue
            if any(abs(float(values[k]) - float(defs[k])) > 1e-12 for k in names):
                alt = True
            try:
                got = eval_expr(expr, values)
            except Exception as exc:  # noqa: BLE001
                problems.append("%s: не считается: %s" % (ttag, exc))
                continue
            if not math.isfinite(got):
                problems.append("%s: результат не конечен" % ttag)
                continue
            if close(got, expect):
                tests_ok += 1
            else:
                problems.append("%s: expect %s, посчитано %s" % (ttag, expect, got))
        if not alt:
            problems.append("%s: нет альтернативного набора в tests" % tag)

    report = {
        "калькуляторов": len(items),
        "тестов": tests_total,
        "тестов_всего": tests_total,
        "тестов_совпало": tests_ok,
        "def_посчитано": defs_ok,
        "провалов": len(problems),
    }
    return report, problems


# ------------------------------------------------------------------ разметка calc_block

def check_block(items):
    """Проверка HTML из calc_block(): 12 карточек, JSON без тестов, поля и id на месте."""
    problems = []
    info = {"карточек": 0, "входов": 0, "json_распарсен": False, "тестов_в_json": 0,
            "совпало_с_данными": 0}
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    try:
        from blocks_calc import calc_block  # noqa: E402
    except Exception as exc:  # noqa: BLE001
        return info, ["blocks_calc не импортируется: %s" % exc]
    block = calc_block()
    if not isinstance(block, str) or not block:
        return info, ["calc_block() вернул пустую строку"]
    if '<section id="calc">' not in block:
        problems.append("в блоке нет <section id=\"calc\">")
    if "<h2>Калькуляторы</h2>" not in block:
        problems.append("в блоке нет заголовка <h2>Калькуляторы</h2>")
    style = re.search(r"<style>(.*?)</style>", block, re.S)
    if not style:
        problems.append("в блоке нет <style>")
    else:
        css = style.group(1)
        lacking = [tok for tok in TOKENS if ("var(--%s" % tok) not in css]
        if lacking:
            problems.append("в стилях нет токенов: %s" % ", ".join(lacking))
    info["карточек"] = block.count('class="calc-card"')
    if info["карточек"] != len(items):
        problems.append("карточек %d, записей %d" % (info["карточек"], len(items)))
    if info["карточек"] != EXPECTED:
        problems.append("карточек %d, ожидалось %d" % (info["карточек"], EXPECTED))

    m = re.search(r'<script type="application/json" id="calc-data">(.*?)</script>', block, re.S)
    if not m:
        problems.append("нет <script type=\"application/json\" id=\"calc-data\">")
        return info, problems
    try:
        doc = json.loads(m.group(1).replace("<\\/", "</"))
        info["json_распарсен"] = True
    except ValueError as exc:
        return info, problems + ["JSON в #calc-data не парсится: %s" % exc]
    got_items = doc.get("items") if isinstance(doc, dict) else None
    if not isinstance(got_items, list):
        return info, problems + ["в JSON #calc-data нет items"]
    if len(got_items) != len(items):
        problems.append("в JSON #calc-data записей %d, в данных %d" % (len(got_items), len(items)))
    for it, got in zip(items, got_items):
        if "tests" in got:
            info["тестов_в_json"] += 1
            problems.append("в JSON #calc-data есть tests у %s" % it.get("id"))
        clean = {k: v for k, v in it.items() if k != "tests"}
        if got == clean:
            info["совпало_с_данными"] += 1
        else:
            problems.append("JSON #calc-data расходится с data/calc.json у %s" % it.get("id"))

    forms = re.findall(r'<form class="calc-card" data-calc="([^"]+)">(.*?)</form>', block, re.S)
    by_id = {str(it.get("id")): it for it in items}
    if len(forms) != len(items):
        problems.append("форм найдено %d, записей %d" % (len(forms), len(items)))
    for cid, body in forms:
        it = by_id.get(cid)
        if not it:
            problems.append("карточка %s не найдена в данных" % cid)
            continue
        inputs = it.get("inputs") or []
        inputs_in_html = len(re.findall(r'<input type="number" step="any" inputmode="decimal"', body))
        info["входов"] += inputs_in_html
        if inputs_in_html != len(inputs):
            problems.append("%s: полей ввода %d, входов в данных %d" % (cid, inputs_in_html, len(inputs)))
        for inp in inputs:
            k = inp.get("k")
            fid = "calc-%s-%s" % (cid, k)
            if ('id="%s"' % fid) not in body or ('data-k="%s"' % k) not in body:
                problems.append("%s: нет входа %s" % (cid, fid))
            if ('<label for="%s">' % fid) not in body:
                problems.append("%s: нет label для %s" % (cid, fid))
        for needle, what in (
            ('<button type="submit">Посчитать</button>', "кнопки Посчитать"),
            ('<button type="button" data-reset>Сбросить</button>', "кнопки Сбросить"),
            ('<output class="calc-out" data-out aria-live="polite">', "output"),
            ("<b>Применимость.</b>", "строки Применимость"),
            ("<b>Частая ошибка.</b>", "строки Частая ошибка"),
        ):
            if needle not in body:
                problems.append("%s: нет %s" % (cid, what))
        if html.escape(str(it.get("note", ""))) not in body:
            problems.append("%s: note не попал в карточку" % cid)
        if html.escape(str(it.get("error", ""))) not in body:
            problems.append("%s: error не попал в карточку" % cid)
    return info, problems


# ------------------------------------------------------------------ прогоны

def load_doc(path=None):
    with open(path or os.path.join(DATA, "calc.json"), encoding="utf-8") as f:
        return json.load(f)


def run(doc, with_block=True):
    report, problems = check_items(doc)
    items = doc.get("items") if isinstance(doc, dict) else []
    if with_block and isinstance(items, list) and items:
        info, block_problems = check_block(items)
        report["блок"] = info
        problems = problems + block_problems
        report["провалов"] = len(problems)
    report["проблемы"] = problems
    report["ok"] = report["провалов"] == 0
    return report


def self_test():
    """Мутант: expect первого теста первого калькулятора умножается на 1.1."""
    doc = load_doc()
    res = {"самотест": True, "проверок": 2}
    clean = run(doc, with_block=False)
    res["эталон"] = {"провалов": clean["провалов"], "ok": clean["ok"]}
    mutant = copy.deepcopy(doc)
    try:
        items = mutant["items"]
        target = items[0]["tests"][0]
        old = target["expect"]
        target["expect"] = old * 1.1
        res["мутант_описание"] = "tensile/items[0].tests[0].expect %s -> %s" % (old, target["expect"])
    except (KeyError, IndexError, TypeError) as exc:
        res["мутант"] = "мутант не пойман"
        res["ошибка"] = "не удалось построить мутанта: %s" % exc
        return res, 1
    mut = run(mutant, with_block=False)
    caught = (mut["провалов"] > 0 and any("expect" in p for p in mut["проблемы"]))
    res["провалов_на_мутанте"] = mut["провалов"]
    res["пример"] = mut["проблемы"][:2]
    res["мутант"] = "мутант пойман" if caught else "мутант не пойман"
    res["ok"] = caught and clean["ok"]
    res["сообщение"] = ("мутант пойман" if caught else "мутант не пойман")
    return res, (2 if caught else 1)


def dump_expected(doc, path):
    """Питон-эталон для node-проверки calc.js: значения def и всех tests по expr."""
    out = {"defs": {}, "tests": {}}
    for it in doc.get("items", []):
        cid = it.get("id")
        defs = {inp["k"]: inp["def"] for inp in it.get("inputs", [])}
        out["defs"][cid] = {
            "value": eval_expr(it["expr"], defs),
            "decimals": it.get("decimals"),
            "unit": it.get("unit", ""),
        }
        rows = []
        for test in it.get("tests", []):
            rows.append({"in": test["in"], "value": eval_expr(it["expr"], test["in"])})
        out["tests"][cid] = rows
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--dump-expected", default=None,
                    help="записать Питон-эталон значений для node-проверки calc.js")
    args = ap.parse_args()

    if args.self_test:
        res, rc = self_test()
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return rc

    path = os.path.join(DATA, "calc.json")
    if not os.path.exists(path):
        print(json.dumps({"ok": False, "нет_входа": path}, ensure_ascii=False))
        return 3
    doc = load_doc(path)
    if args.dump_expected:
        dump_expected(doc, args.dump_expected)
    report = run(doc)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        print("калькуляторов: %d, тестов: %d, совпало: %d, def посчитано: %d, провалов: %d"
              % (report["калькуляторов"], report["тестов"], report["тестов_совпало"],
                 report["def_посчитано"], report["провалов"]))
        block = report.get("блок") or {}
        print("блок: карточек %s, входов %s, JSON распарсен %s, tests в JSON %s"
              % (block.get("карточек"), block.get("входов"), block.get("json_распарсен"),
                 block.get("тестов_в_json")))
        for p in report["проблемы"]:
            print(" -", p)
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
