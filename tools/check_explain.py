#!/usr/bin/env python3
"""Оракул волны C4: блоки «Простыми словами» для 23 модулей ANSYS.

Читает data/explain/ansys-missing.json и исходные модули data/ansys/*.json.
Проверки:
  * ровно 23 id из списка волны, типы полей, непустые строки;
  * длины: plain 120..600, analogy 20..220, steps 5..9 по 15..300 знаков,
    watch 3..5, mistake 15..400;
  * нет точных дублей plain, analogy и steps между блоками;
  * каждое число из текстов блока встречается в JSON исходного модуля
    (годы 20xx и номера после знака № не считаются);
  * текстовый дамп блока даёт 0 срабатываний hygiene_lint.py --mode text.

Запуск:
  python3 tools/check_explain.py
  python3 tools/check_explain.py --json
  python3 tools/check_explain.py --self-test   (мутант ловится, rc=2)

Коды возврата: 0 — чисто; 2 — есть провалы; self-test: 2 — мутант пойман.
"""
from __future__ import annotations

import argparse
import copy
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPLAIN = os.path.join(ROOT, "data", "explain", "ansys-missing.json")
ANSYS_DIR = os.path.join(ROOT, "data", "ansys")
LINT = os.path.join(ROOT, "tools", "hygiene_lint.py")

IDS = [
    "coupled-field", "custom-systems", "acoustics-systems", "aqwa-diffraction",
    "aqwa-response", "magnetostatic", "optimization", "structural-optimization",
    "fluent-meshing", "polyflow-blow", "injection-molding", "external-data",
    "external-model", "material-designer", "turbomachinery", "throughflow",
    "bladegen", "turbo-setup", "performance-map", "vista-tf", "vista-cpd",
    "vista-rtd", "vista-suite",
]

LIMITS = {
    "plain": (120, 600),
    "analogy": (20, 220),
    "mistake": (15, 400),
}
STEP_COUNT = (5, 9)
STEP_LEN = (15, 300)
WATCH_COUNT = (3, 5)

NUM_RE = re.compile(r"\d+(?:[.,]\d+)*")
YEAR_RE = re.compile(r"^(?:19|20)\d{2}$")


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_modules():
    """id модуля -> JSON модуля одной строкой (источник фактов)."""
    mods = {}
    for path in sorted(glob.glob(os.path.join(ANSYS_DIR, "*.json"))):
        try:
            doc = load_json(path)
        except Exception:
            continue
        for m in doc.get("modules") or []:
            if isinstance(m, dict) and m.get("id"):
                mods[m["id"]] = json.dumps(m, ensure_ascii=False)
    return mods


def numeric_tokens(text):
    """Числовые токены текста без годов 20xx и номеров после «№»."""
    out = []
    for m in NUM_RE.finditer(text):
        tok = m.group(0)
        if YEAR_RE.match(tok):
            continue
        start = m.start()
        before = text[max(0, start - 2):start]
        if "№" in before:
            continue
        out.append(tok)
    return out


def number_in_source(tok, src):
    """Токен встречается в JSON модуля: как есть, с точкой или с запятой."""
    variants = {tok, tok.replace(",", "."), tok.replace(".", ",")}
    return any(v in src for v in variants)


def text_fields(block):
    yield "plain", block.get("plain", "")
    yield "analogy", block.get("analogy", "")
    for i, s in enumerate(block.get("steps") or []):
        yield f"steps[{i}]", s
    for i, s in enumerate(block.get("watch") or []):
        yield f"watch[{i}]", s
    yield "mistake", block.get("mistake", "")


def lint_lines(text):
    """Разбить текст на строки для text-режима линтера: по фразам, не длиннее 400."""
    lines = []
    for piece in re.split(r"(?<=[.!?])\s+", text.strip()):
        piece = piece.strip()
        if not piece:
            continue
        if len(piece) <= 400:
            lines.append(piece)
            continue
        cur = ""
        for word in piece.split(" "):
            if cur and len(cur) + 1 + len(word) > 300:
                lines.append(cur)
                cur = word
            else:
                cur = f"{cur} {word}".strip()
        if cur:
            lines.append(cur)
    return lines


def run_lint(doc):
    lines = []
    for mid in IDS:
        b = (doc.get("blocks") or {}).get(mid)
        if not isinstance(b, dict):
            continue
        for _, text in text_fields(b):
            if isinstance(text, str) and text.strip():
                lines.extend(lint_lines(text))
    fd, path = tempfile.mkstemp(prefix="explain_dump_", suffix=".txt")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        proc = subprocess.run(
            [sys.executable, LINT, path, "--mode", "text", "--json"],
            capture_output=True, text=True, encoding="utf-8", timeout=120,
        )
        if proc.returncode != 0:
            return None, f"hygiene_lint вернул {proc.returncode}: {proc.stderr.strip()[:200]}"
        data = json.loads(proc.stdout)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    return data, None


def check(doc, modules, with_lint=True):
    fails = []
    blocks = doc.get("blocks")
    if doc.get("product") != "ansys":
        fails.append("product должен быть 'ansys'")
    if not isinstance(blocks, dict):
        return {"блоков": 0, "шагов": 0, "провалов": 1, "провалы": ["blocks не объект"]}

    got = set(blocks)
    want = set(IDS)
    for mid in sorted(want - got):
        fails.append(f"нет блока {mid}")
    for mid in sorted(got - want):
        fails.append(f"лишний блок {mid}")

    total_steps = 0
    seen_plain = {}
    seen_analogy = {}
    seen_steps = {}

    for mid in IDS:
        b = blocks.get(mid)
        if not isinstance(b, dict):
            continue
        for field, lo, hi in (("plain", *LIMITS["plain"]),
                              ("analogy", *LIMITS["analogy"]),
                              ("mistake", *LIMITS["mistake"])):
            val = b.get(field)
            if not isinstance(val, str) or not val.strip():
                fails.append(f"{mid}: поле {field} пустое или не строка")
                continue
            n = len(val)
            if not (lo <= n <= hi):
                fails.append(f"{mid}: {field} длина {n}, нужно {lo}..{hi}")

        steps = b.get("steps")
        if not isinstance(steps, list) or not all(isinstance(s, str) and s.strip() for s in steps):
            fails.append(f"{mid}: steps не список непустых строк")
        else:
            total_steps += len(steps)
            if not (STEP_COUNT[0] <= len(steps) <= STEP_COUNT[1]):
                fails.append(f"{mid}: steps {len(steps)} шт, нужно {STEP_COUNT[0]}..{STEP_COUNT[1]}")
            for i, s in enumerate(steps):
                if not (STEP_LEN[0] <= len(s) <= STEP_LEN[1]):
                    fails.append(f"{mid}: steps[{i}] длина {len(s)}, нужно {STEP_LEN[0]}..{STEP_LEN[1]}")

        watch = b.get("watch")
        if not isinstance(watch, list) or not all(isinstance(s, str) and s.strip() for s in watch):
            fails.append(f"{mid}: watch не список непустых строк")
        elif not (WATCH_COUNT[0] <= len(watch) <= WATCH_COUNT[1]):
            fails.append(f"{mid}: watch {len(watch)} шт, нужно {WATCH_COUNT[0]}..{WATCH_COUNT[1]}")

        # дубли между блоками
        plain = b.get("plain")
        if isinstance(plain, str) and plain.strip():
            if plain in seen_plain:
                fails.append(f"{mid}: plain совпадает с {seen_plain[plain]}")
            seen_plain[plain] = mid
        analogy = b.get("analogy")
        if isinstance(analogy, str) and analogy.strip():
            if analogy in seen_analogy:
                fails.append(f"{mid}: analogy совпадает с {seen_analogy[analogy]}")
            seen_analogy[analogy] = mid
        if isinstance(steps, list):
            key = tuple(steps)
            if key in seen_steps:
                fails.append(f"{mid}: steps совпадают с {seen_steps[key]}")
            seen_steps[key] = mid

        # числа из текста против исходного модуля
        src = modules.get(mid)
        if src is None:
            fails.append(f"{mid}: модуль не найден в data/ansys/*.json")
            continue
        for field, text in text_fields(b):
            if not isinstance(text, str):
                continue
            for tok in numeric_tokens(text):
                if not number_in_source(tok, src):
                    fails.append(f"{mid}: число {tok} из {field} отсутствует в исходном модуле")

    lint_hits = 0
    lint_info = 0
    lint_examples = []
    if with_lint:
        data, err = run_lint(doc)
        if err:
            fails.append(f"линтер: {err}")
        else:
            lint_hits = data.get("hits", 0)
            lint_info = data.get("info", 0)
            if lint_hits:
                for r in (data.get("worst") or [])[:3]:
                    for e in (r.get("examples") or [])[:5]:
                        lint_examples.append(f"{e.get('rule')}: {e.get('match')!r}")
                fails.append(f"hygiene_lint --mode text: срабатываний {lint_hits}")

    return {
        "блоков": len(got & want),
        "шагов": total_steps,
        "провалов": len(fails),
        "провалы": fails[:40],
        "фоновых_линтера": lint_info,
        "примеры_линтера": lint_examples[:10],
    }


def self_test():
    doc = load_json(EXPLAIN)
    modules = load_modules()
    clean = check(doc, modules, with_lint=False)

    # Мутант 1: в первый блок добавить число 9973.
    mutant_num = copy.deepcopy(doc)
    first = IDS[0]
    mutant_num["blocks"][first]["plain"] += " Выброс 9973."
    bad_num = check(mutant_num, modules, with_lint=False)
    caught_num = any(("9973" in f and first in f) for f in bad_num["провалы"])

    # Мутант 2: убрать один блок.
    mutant_miss = copy.deepcopy(doc)
    removed = IDS[-1]
    mutant_miss["blocks"].pop(removed, None)
    bad_miss = check(mutant_miss, modules, with_lint=False)
    caught_miss = any((f"нет блока {removed}" in f) for f in bad_miss["провалы"])

    caught = bool(clean["провалов"] == 0 and caught_num and caught_miss)
    out = {
        "чистый": {"блоков": clean["блоков"], "шагов": clean["шагов"],
                   "провалов": clean["провалов"]},
        "мутант_число": {"провалов": bad_num["провалов"], "пойман": caught_num,
                         "пример": [f for f in bad_num["провалы"] if "9973" in f][:1]},
        "мутант_нет_блока": {"провалов": bad_miss["провалов"], "пойман": caught_miss,
                             "пример": [f for f in bad_miss["провалы"] if removed in f][:1]},
        "мутант_пойман": caught,
        "rc_мутанта": 2 if caught else 1,
    }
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
    doc = load_json(EXPLAIN)
    summary = check(doc, load_modules())
    if a.json:
        print(json.dumps(summary, ensure_ascii=False, indent=1))
    else:
        tail = "" if summary["провалов"] == 0 else " " + "; ".join(summary["провалы"][:5])
        print(json.dumps({"блоков": summary["блоков"], "шагов": summary["шагов"],
                          "провалов": summary["провалов"]}, ensure_ascii=False) + tail)
    return 0 if summary["провалов"] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
