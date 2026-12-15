#!/usr/bin/env python3
"""Оракул волны C8: проверка data/module-errors.json по контракту
out/n1412/contracts/C8.md (строки 40-47).

Что проверяется:
  * множество id совпадает со списком модулей без блока errors в сценариях
    (data/scenarios/<product>/<id>.json) и с out/n1412/missing_errors.json;
  * у модуля ровно 3 разбора symptom/cause/fix, поля непустые, длины в норме,
    result начинается с «Задача закрыта, когда»;
  * каждый числовой токен (кроме годов 19xx/20xx) встречается в JSON исходного
    модуля data/<product>/*.json, с допуском разделителя точка/запятая;
  * нет точных дублей и почти-дублей (difflib ratio > 0.9 после нормализации)
    среди всех symptom/cause/fix, попарно, включая один модуль;
  * hygiene_lint.lint_file(дамп, "text", "ru") даёт 0 сигнальных срабатываний;
  * blocks_errors.block(product, id) для всех ожидаемых id непуст и содержит
    ровно три <details class="err">.

Коды возврата: 0 — провалов нет; 2 — есть провалы или нет входного файла.
Флаг --self-test проверяет сам оракул тремя мутантами (число 9973 в cause,
удалённый модуль, продублированный symptom); сам выходит с кодом 2, если
пойманы все три мутанта, и с кодом 0, если хотя бы один не пойман.
"""
from __future__ import annotations

import argparse
import copy
import difflib
import glob
import json
import os
import re
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import hygiene_lint  # noqa: E402
import blocks_errors  # noqa: E402

ROOT = os.path.dirname(TOOLS_DIR)
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "out", "n1412")
C8 = os.path.join(OUT, "C8")
TMP = os.path.join(C8, "tmp")
DEFAULT_FILE = os.path.join(DATA, "module-errors.json")
MISSING_LIST = os.path.join(OUT, "missing_errors.json")
PRODUCTS = ("ansys", "kicad", "knime")

# Длины полей (минимум, максимум) в знаках после strip().
LEN_RULES = {
    "symptom": (25, 140),
    "cause": (30, 180),
    "fix": (30, 220),
    "result": (30, 200),
}
RESULT_PREFIX = "Задача закрыта, когда"
ERROR_FIELDS = ("symptom", "cause", "fix")
NUM_RE = re.compile(r"\d+(?:[.,]\d+)?")
YEAR_RE = re.compile(r"^(?:19|20)\d{2}$")
DETAILS_MARK = '<details class="err"'


# ----------------------------------------------------------------- данные модулей

def load_modules() -> dict:
    """product -> {id: объект модуля} из data/<product>/*.json (ключ modules)."""
    mods: dict = {}
    for product in PRODUCTS:
        mods[product] = {}
        for path in sorted(glob.glob(os.path.join(DATA, product, "*.json"))):
            try:
                with open(path, encoding="utf-8") as f:
                    doc = json.load(f)
            except (OSError, ValueError):
                continue
            items = doc.get("modules") if isinstance(doc, dict) else None
            if not isinstance(items, list):
                continue
            for m in items:
                if isinstance(m, dict) and m.get("id"):
                    mods[product][m["id"]] = m
    return mods


def scenario_errors(product: str, module_id: str) -> list:
    path = os.path.join(DATA, "scenarios", product, f"{module_id}.json")
    try:
        with open(path, encoding="utf-8") as f:
            sc = json.load(f)
    except (OSError, ValueError):
        return []
    if not isinstance(sc, dict):
        return []
    errs = sc.get("errors") or []
    return errs if isinstance(errs, list) else []


def compute_expected_ids(mods: dict) -> dict:
    """product -> множество id, у которых сценарий не даёт блока errors."""
    exp: dict = {}
    for product in PRODUCTS:
        exp[product] = {mid for mid in mods[product] if not scenario_errors(product, mid)}
    return exp


# ----------------------------------------------------------------- числовые токены

def number_found(token: str, text: str) -> bool:
    parts = re.split(r"[.,]", token)
    pat = r"(?<!\d)" + r"[.,]".join(re.escape(p) for p in parts) + r"(?!\d)"
    return re.search(pat, text) is not None


def bad_numbers(text: str, source: str) -> list:
    """Токены из text (кроме годов), которых нет в source."""
    bad = []
    if not text:
        return bad
    for m in NUM_RE.finditer(text):
        token = m.group(0)
        if YEAR_RE.match(token):
            continue
        if not number_found(token, source):
            bad.append(token)
    return bad


# ----------------------------------------------------------------- нормализация

def normalize(text: str) -> str:
    s = text.lower().replace("ё", "е")
    s = re.sub(r"[^a-zа-я]", " ", s)
    return " ".join(s.split())


# ----------------------------------------------------------------- проверка

def _hygiene_path(file_path: str) -> str:
    canonical = os.path.normcase(os.path.abspath(DEFAULT_FILE))
    if os.path.normcase(os.path.abspath(file_path)) == canonical:
        return os.path.join(TMP, "hygiene_all.txt")
    stem = os.path.splitext(os.path.basename(file_path))[0]
    return os.path.join(TMP, f"hygiene_{stem}.txt")


def _is_canonical(file_path: str) -> bool:
    return os.path.normcase(os.path.abspath(file_path)) == os.path.normcase(
        os.path.abspath(DEFAULT_FILE))


def check(file: str, render: bool = True, expected_ids: dict | None = None) -> dict:
    """Проверить файл разборов. Возвращает словарь итога (см. result)."""
    result = {
        "файл": os.path.abspath(file),
        "модулей": 0,
        "ошибок": 0,
        "провалов": 0,
        "дублей": 0,
        "чисел": 0,
        "гигиена": 0,
        "рендер": 0,
        "структура": 0,
        "id_ошибки": 0,
        "поля": 0,
        "ожидалось": 0,
        "рендер_проверен": False,
        "гигиена_файл": "",
        "провалы": [],
    }
    fails: list = result["провалы"]

    def fail(msg: str) -> None:
        if len(fails) < 80:
            fails.append(msg)

    try:
        with open(file, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError) as exc:
        result["id_ошибки"] = 1
        result["структура"] = 1
        result["провалов"] = 1
        fail(f"файл не читается как JSON: {exc}")
        return result

    if not isinstance(doc, dict):
        result["id_ошибки"] = 1
        result["структура"] = 1
        result["провалов"] = 1
        fail("верхний уровень файла должен быть объектом {product: {id: {...}}}")
        return result

    mods = load_modules()
    if expected_ids is None:
        expected_ids = compute_expected_ids(mods)
    result["ожидалось"] = sum(len(v) for v in expected_ids.values())

    id_fails = 0
    field_fails = 0
    number_fails = 0

    # --- сверка с out/n1412/missing_errors.json
    try:
        with open(MISSING_LIST, encoding="utf-8") as f:
            missing = json.load(f)
        if not isinstance(missing, dict):
            raise ValueError("ожидался объект")
    except (OSError, ValueError) as exc:
        missing = None
        id_fails += 1
        fail(f"не читается {os.path.relpath(MISSING_LIST, ROOT)}: {exc}")
    if isinstance(missing, dict):
        for product in PRODUCTS:
            want = missing.get(product)
            if not isinstance(want, list):
                id_fails += 1
                fail(f"в missing_errors.json нет списка {product}")
                continue
            want_set = set(want)
            got_set = set(expected_ids.get(product, set()))
            if want_set != got_set:
                id_fails += 1
                fail(
                    f"{product}: ожидаемые по сценариям id не совпадают с missing_errors.json; "
                    f"лишние {sorted(got_set - want_set)[:5]}, недостающие {sorted(want_set - got_set)[:5]}"
                )

    # --- продукты и множество id
    for product in doc:
        if product not in PRODUCTS:
            id_fails += 1
            fail(f"лишний продукт в файле: {product}")

    present_ids: dict = {}
    sections: dict = {}
    for product in PRODUCTS:
        section = doc.get(product)
        if not isinstance(section, dict):
            id_fails += 1
            fail(f"нет раздела {product} (ожидался объект id -> модуль)")
            section = {}
        sections[product] = section
        exp = expected_ids.get(product, set())
        present = set(section)
        present_ids[product] = present & exp
        for extra in sorted(present - exp):
            id_fails += 1
            fail(f"{product}/{extra}: чужой id (сценарий уже даёт блоку errors или модуля нет)")
        for miss in sorted(exp - present):
            id_fails += 1
            fail(f"{product}/{miss}: пропущен id")

    # --- поля модулей, числа, сбор текстов для дублей и дампа
    texts_for_dups: list = []  # (product, id, field, idx, normalized, raw)
    dump_lines: list = []
    total_errors = 0

    for product in PRODUCTS:
        exp = expected_ids.get(product, set())
        for mid in sorted(present_ids[product]):
            entry = sections[product].get(mid)
            module_json = json.dumps(mods[product].get(mid, {}), ensure_ascii=False)
            result["модулей"] += 1
            dump_lines.append(f"# {product} / {mid}")

            if not isinstance(entry, dict):
                field_fails += 1
                fail(f"{product}/{mid}: запись модуля не объект")
                continue

            errors = entry.get("errors")
            if not isinstance(errors, list):
                field_fails += 1
                fail(f"{product}/{mid}: errors не список")
                errors = []
            total_errors += len(errors)
            if isinstance(entry.get("errors"), list) and len(entry["errors"]) != 3:
                field_fails += 1
                fail(f"{product}/{mid}: разборов {len(errors)}, нужно ровно 3")

            for idx, err in enumerate(errors):
                where = f"{product}/{mid} #{idx + 1}"
                if not isinstance(err, dict):
                    field_fails += 1
                    fail(f"{where}: разбор не объект")
                    continue
                keys = set(err)
                extra_keys = keys - set(ERROR_FIELDS)
                if extra_keys:
                    field_fails += 1
                    fail(f"{where}: лишние ключи {sorted(extra_keys)}")
                for field in ERROR_FIELDS:
                    value = err.get(field)
                    if not isinstance(value, str) or not value.strip():
                        field_fails += 1
                        fail(f"{where}: поле {field} пустое или не строка")
                        continue
                    text = value.strip()
                    lo, hi = LEN_RULES[field]
                    if not (lo <= len(text) <= hi):
                        field_fails += 1
                        fail(f"{where}: длина {field} {len(text)}, нужно {lo}-{hi}")
                    dump_lines.append(text)
                    texts_for_dups.append(
                        (product, mid, field, idx, normalize(text), text))
                    bad = bad_numbers(text, module_json)
                    if bad:
                        number_fails += len(bad)
                        fail(f"{where}: {field}, числа нет в JSON модуля: {bad[:5]}")

            res_value = entry.get("result")
            if not isinstance(res_value, str) or not res_value.strip():
                field_fails += 1
                fail(f"{product}/{mid}: поле result пустое или не строка")
            else:
                res_text = res_value.strip()
                lo, hi = LEN_RULES["result"]
                if not (lo <= len(res_text) <= hi):
                    field_fails += 1
                    fail(f"{product}/{mid}: длина result {len(res_text)}, нужно {lo}-{hi}")
                if not res_text.startswith(RESULT_PREFIX):
                    field_fails += 1
                    fail(f"{product}/{mid}: result не начинается с «{RESULT_PREFIX}»")
                dump_lines.append(res_text)
                bad = bad_numbers(res_text, module_json)
                if bad:
                    number_fails += len(bad)
                    fail(f"{product}/{mid}: result, числа нет в JSON модуля: {bad[:5]}")

    result["ошибок"] = total_errors

    # --- дубли и почти-дубли (нормированное сходство > 0.9, попарно по всем
    #     symptom/cause/fix, включая один модуль)
    dup_pairs = 0
    groups: dict = {}
    order: list = []
    for item in texts_for_dups:
        if not item[4]:
            continue
        if item[4] not in groups:
            groups[item[4]] = []
            order.append(item[4])
        groups[item[4]].append(item)

    # точные дубли: все пары внутри группы одинаковых нормализованных строк
    for key in order:
        g = groups[key]
        n = len(g)
        if n > 1:
            dup_pairs += n * (n - 1) // 2
            for a in range(n):
                for b in range(a + 1, n):
                    pa, ma, fa, ia = g[a][0], g[a][1], g[a][2], g[a][3]
                    pb, mb, fb, ib = g[b][0], g[b][1], g[b][2], g[b][3]
                    fail(f"дубль: {pa}/{ma} #{ia + 1} {fa} == {pb}/{mb} #{ib + 1} {fb}")

    # почти-дубли: ratio > 0.9. Отсечка по длине и по общим символам (верхняя
    # оценка ratio), затем difflib.SequenceMatcher.ratio().
    from collections import Counter
    keys = order
    nk = len(keys)
    lens = [len(k) for k in keys]
    counters = [Counter(k) for k in keys]
    for i in range(nk):
        ka = keys[i]
        la = lens[i]
        ca = counters[i]
        for j in range(i + 1, nk):
            kb = keys[j]
            lb = lens[j]
            if 2 * (la if la < lb else lb) <= 0.9 * (la + lb):
                continue
            cb = counters[j]
            small, big = (ca, cb) if len(ca) <= len(cb) else (cb, ca)
            overlap = sum(v if v < big[ch] else big[ch] for ch, v in small.items() if ch in big)
            if 2 * overlap <= 0.9 * (la + lb):
                continue
            ratio = difflib.SequenceMatcher(None, ka, kb).ratio()
            if ratio > 0.9:
                dup_pairs += 1
                pa, ma, fa, ia = groups[ka][0][0], groups[ka][0][1], groups[ka][0][2], groups[ka][0][3]
                pb, mb, fb, ib = groups[kb][0][0], groups[kb][0][1], groups[kb][0][2], groups[kb][0][3]
                fail(
                    f"почти-дубль {ratio:.2f}: {pa}/{ma} #{ia + 1} {fa} ~ "
                    f"{pb}/{mb} #{ib + 1} {fb}"
                )
    result["дублей"] = dup_pairs

    # --- гигиена: текстовый дамп и lint_file(path, "text", "ru")
    dump_path = _hygiene_path(file)
    try:
        os.makedirs(os.path.dirname(dump_path), exist_ok=True)
        with open(dump_path, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(dump_lines) + ("\n" if dump_lines else ""))
    except OSError as exc:
        result["гигиена"] = 1
        fail(f"не записан дамп гигиены {dump_path}: {exc}")
        dump_path = ""
    if dump_path:
        result["гигиена_файл"] = os.path.relpath(dump_path, ROOT)
        lint = hygiene_lint.lint_file(dump_path, "text", "ru")
        hits = int(lint.get("hits", 0))
        result["гигиена"] = hits
        for ex in lint.get("examples", [])[:10]:
            fail(f"гигиена {ex.get('rule')} стр.{ex.get('line')}: {ex.get('match')!r}")

    # --- рендер: только для канонического data/module-errors.json
    if render and _is_canonical(file):
        result["рендер_проверен"] = True
        blocks_errors._cache.clear()
        blocks_errors._mod_errors_cache = None
        for product in PRODUCTS:
            for mid in sorted(expected_ids.get(product, set())):
                try:
                    html_block = blocks_errors.block(product, mid)
                except Exception as exc:  # noqa: BLE001
                    result["рендер"] += 1
                    fail(f"рендер {product}/{mid}: исключение {exc}")
                    continue
                if not html_block:
                    result["рендер"] += 1
                    fail(f"рендер {product}/{mid}: пустой блок")
                else:
                    cnt = html_block.count(DETAILS_MARK)
                    if cnt != 3:
                        result["рендер"] += 1
                        fail(f"рендер {product}/{mid}: {cnt} вхождений {DETAILS_MARK}, нужно 3")

    result["id_ошибки"] = id_fails
    result["поля"] = field_fails
    result["чисел"] = number_fails
    result["структура"] = id_fails + field_fails
    result["провалов"] = (id_fails + field_fails + number_fails + dup_pairs
                          + result["гигиена"] + result["рендер"])
    return result


# ----------------------------------------------------------------- самопроверка

def _mutant_add_number(base: dict):
    m = copy.deepcopy(base)
    for product in PRODUCTS:
        sec = m.get(product)
        if not isinstance(sec, dict):
            continue
        for entry in sec.values():
            errs = entry.get("errors") if isinstance(entry, dict) else None
            if isinstance(errs, list) and errs and isinstance(errs[0], dict) \
                    and isinstance(errs[0].get("cause"), str):
                errs[0]["cause"] = errs[0]["cause"].rstrip() + " 9973"
                return m
    return None


def _mutant_delete_module(base: dict):
    m = copy.deepcopy(base)
    for product in PRODUCTS:
        sec = m.get(product)
        if isinstance(sec, dict) and sec:
            first = next(iter(sec))
            del sec[first]
            return m, f"{product}/{first}"
    return None, ""


def _mutant_duplicate_symptom(base: dict):
    m = copy.deepcopy(base)
    refs: list = []
    for product in PRODUCTS:
        sec = m.get(product)
        if not isinstance(sec, dict):
            continue
        for mid in sorted(sec):
            entry = sec[mid]
            errs = entry.get("errors") if isinstance(entry, dict) else None
            if isinstance(errs, list) and errs and isinstance(errs[0], dict) \
                    and isinstance(errs[0].get("symptom"), str) and errs[0]["symptom"].strip():
                refs.append((product, mid))
    if len(refs) < 2:
        return None, ""
    src_p, src_mid = refs[0]
    dst_p, dst_mid = refs[1]
    symptom = m[src_p][src_mid]["errors"][0]["symptom"]
    m[dst_p][dst_mid]["errors"][0]["symptom"] = symptom
    # тот же symptom может оказаться и длиннее/короче нормы, это не мешает поимке
    return m, f"{src_p}/{src_mid} -> {dst_p}/{dst_mid}"


def self_test(file: str, as_json: bool = False) -> int:
    if not os.path.isfile(file):
        print(f"self-test: нет файла {file}", file=sys.stderr)
        return 2
    try:
        with open(file, encoding="utf-8") as f:
            base = json.load(f)
    except (OSError, ValueError) as exc:
        print(f"self-test: файл не читается как JSON: {exc}", file=sys.stderr)
        return 2
    if not isinstance(base, dict):
        print("self-test: верхний уровень файла не объект", file=sys.stderr)
        return 2

    os.makedirs(TMP, exist_ok=True)
    plans = [
        ("число 9973 в cause", _mutant_add_number(base), ""),
        ("удалён модуль", *_mutant_delete_module(base)),
        ("symptom продублирован в другой модуль", *_mutant_duplicate_symptom(base)),
    ]

    report = []
    caught = 0
    for i, (name, data, note) in enumerate(plans, 1):
        if data is None:
            report.append({"мутант": i, "имя": name, "rc": None,
                           "пойман": False, "примечание": "мутант не построен"})
            print(f"мутант {i} ({name}): не построен")
            continue
        path = os.path.join(TMP, f"mutant_{i}.json")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        res = check(path, render=False)
        rc = 0 if res["провалов"] == 0 else 2
        ok = rc == 2
        caught += 1 if ok else 0
        report.append({
            "мутант": i, "имя": name, "файл": os.path.relpath(path, ROOT),
            "примечание": note, "rc": rc, "пойман": ok,
            "провалов": res["провалов"], "дублей": res["дублей"],
            "чисел": res["чисел"], "структура": res["структура"],
            "гигиена": res["гигиена"],
        })
        print(f"мутант {i} ({name}): rc={rc}, провалов={res['провалов']} "
              f"(структура={res['структура']}, чисел={res['чисел']}, "
              f"дублей={res['дублей']}, гигиена={res['гигиена']})"
              + (f" [{note}]" if note else ""))

    all_caught = caught == 3
    rc = 2 if all_caught else 0
    summary = {"мутантов": len(plans), "поймано": caught, "rc": rc,
               "вердикт": "все три мутанта пойманы" if all_caught
               else "хотя бы один мутант не пойман", "детали": report}
    if as_json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(f"итог самопроверки: поймано {caught} из {len(plans)}; "
              f"{summary['вердикт']}; rc={rc}")
    return rc


# ----------------------------------------------------------------- CLI

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Оракул C8: проверка data/module-errors.json (123 модуля волны C8).")
    ap.add_argument("--file", default=None,
                    help="проверять указанный файл разборов (по умолчанию data/module-errors.json); "
                         "для файла, отличного от канонического, шаг рендера пропускается")
    ap.add_argument("--json", action="store_true", dest="as_json",
                    help="итог в JSON")
    ap.add_argument("--self-test", action="store_true", dest="self_test",
                    help="прогнать три мутанта; rc=2 если все пойманы, rc=0 если нет")
    args = ap.parse_args(argv)

    target = os.path.abspath(args.file) if args.file else DEFAULT_FILE

    if args.self_test:
        return self_test(target, as_json=args.as_json)

    if not os.path.isfile(target):
        msg = (f"нет файла {target}: сначала собери data/module-errors.json "
               f"(волна C8, 123 модуля), затем повтори запуск")
        print(msg, file=sys.stderr)
        if args.as_json:
            print(json.dumps({"файл": target, "ошибка": msg, "модулей": 0,
                              "ошибок": 0, "провалов": 1}, ensure_ascii=False, indent=2))
        return 2

    res = check(target, render=True)
    rc = 0 if res["провалов"] == 0 else 2
    if args.as_json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return rc

    print(f"файл: {os.path.relpath(res['файл'], ROOT)}")
    print(f"модулей: {res['модулей']} (ожидалось {res['ожидалось']})  "
          f"ошибок: {res['ошибок']}  провалов: {res['провалов']}")
    print(f"структура: {res['структура']} (id: {res['id_ошибки']}, поля: {res['поля']})  "
          f"дублей: {res['дублей']}  чисел: {res['чисел']}  "
          f"гигиена: {res['гигиена']}  рендер: {res['рендер']}")
    if res["гигиена_файл"]:
        print(f"дамп гигиены: {res['гигиена_файл']}")
    print("рендер проверен: " + ("да" if res["рендер_проверен"] else "нет"))
    if res["провалы"]:
        print("провалы (первые 80):")
        for line in res["провалы"]:
            print(f"  {line}")
    else:
        print("OK: провалов нет")
    return rc


if __name__ == "__main__":
    sys.exit(main())
