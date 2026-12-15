"""Вывод тегов пикера из данных модулей (без домыслов).

Правило: тег опции добавляется модулю только если слово-признак найдено в поле,
которое называет возможность: outputs, facts, example.result, toolbar, subtitle,
title, purpose, use_when, inputs. Совпадение отбрасывается, если перед ним стоит
"не ", "без ", "до ", "перед ", "кроме ", "иначе " (упоминание без возможности).

Каждое добавление пишется в tools/picker_tag_provenance.json: модуль, тег, поле,
найденный фрагмент. Это делает теги проверяемыми.

Запуск:
  python tools/derive_picker_tags.py --report            # показать, что добавится
  python tools/derive_picker_tags.py --write             # записать в data/picker-*.json
  python tools/derive_picker_tags.py --self-test
"""
from __future__ import annotations

import argparse
import glob
import itertools
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
PROV = os.path.join(ROOT, "tools", "picker_tag_provenance.json")
PRODUCTS = ("kicad", "knime", "ansys")

# Тег опции -> словоформы, которыми возможность названа в данных модуля.
STEM = {
    "трассировка": ["трассиров"], "медь": ["мед[ьия]", "медн"], "схема": ["схем"],
    "netlist": ["netlist"], "3d": ["3d", "трёхмер", "трехмер"], "корпус": ["корпус"],
    "step": ["step"], "drc": ["drc"], "erc": ["erc"], "gerber": ["gerber", "гербер"],
    "сверление": ["сверл"], "производство": ["производств", "фабрик"], "python": ["python"],
    "cli": ["cli", "командн"], "автоматизация": ["автоматизац"], "выводы": ["вывод"],
    "библиотека": ["библиотек"], "библиотеки": ["библиотек"], "символ": ["символ"],
    "посадочное место": ["посадочн"], "проверка": ["проверк"], "spice": ["spice"],
    "ачх": ["ачх"], "аналог": ["аналог"], "пути": ["пут[ьи]"], "проект": ["проект"],
    "архив": ["архив"], "расчёт": ["расч"], "ширина": ["ширин"], "импеданс": ["импеданс"],
    "ci": [r"(?<![\w])ci(?![\w])"], "экспорт": ["экспорт"], "excel": ["excel", "xlsx"],
    "csv": ["csv"], "sql": ["sql"], "база данных": ["баз[аы] данных", r"(?<![\w])бд(?![\w])"],
    "текст": ["текст"], "токенизация": ["токениз"], "изображения": ["изображен", "картинк"],
    "сегментация": ["сегментац"], "поток": ["поток", "стрим"], "mqtt": ["mqtt"],
    "таблица": ["таблиц"], "справочник": ["справочник"], "workflow": ["workflow"],
    "модели": ["модел"], "кластеризация": ["кластеризац"], "кросс-валидация": ["кросс-валидац"],
    "графики": ["график", "диаграмм"], "график": ["график"], "отчёт": ["отч[её]т"],
    "box plot": ["box plot"], "пропуски": [r"пропуск(?:ов|и|ах|ам|ами|и\b)"], "фильтр": ["фильтр"],
    "отбор": ["отбор"], "заполнение": ["заполнен", "заполня", "заполнить"], "подготовка": ["подготов"], "hub": ["hub"],
    "расписание": ["расписан"], "публикация": ["публикац"], "поиск": ["поиск"],
    "эмбеддинги": ["эмбеддинг", "embedding"], "векторный поиск": ["векторн"], "llm": ["llm"],
    "ряды": ["ряд[ыо]", "временн"], "прогноз": ["прогноз"], "сглаживание": ["сглаж"],
    "скрипт": ["скрипт"], "java": [r"(?<![\w])java(?![\w])"], "узлы": ["узл"],
    "конфигурация": ["конфигурац", "настройк"], "метаузел": ["метаузл"],
    "реальное время": ["реальное время", "реальном времени", "реального времени"],
    "визуализация": ["визуализац"], "scatter": ["scatter"],
    "тесты": ["тест"], "эталон": ["эталон"], "развёртывание": ["развёрт", "разверт"],
}
# Латиница — только целым словом: «javascript» не даёт тег java.
for _t in ("python", "csv", "sql", "step", "drc", "erc", "gerber", "spice", "netlist", "hub",
           "llm", "mqtt", "scatter", "excel", "xlsx", "workflow", "3d"):
    STEM[_t] = [r"(?<![\w])" + re.escape(s) + r"(?![\w])" for s in STEM.get(_t, [_t])]
GUARD = re.compile(r"(не |без |до |перед |кроме |иначе |вместо |потом |затем |дальше |после |позже )$")
# Фразы, где слово означает другое: «трассировка лучей» — рендер, не разводка платы.
EXCEPT = {"трассировка": ["трассировк[а-я]* лучей", "режим трассировк"]}


def sentences(blob):
    return re.split(r"(?<=[.!?;:])\s+", blob)


def find_hit(blob, tag):
    """Первый допустимый фрагмент: без отрицания в том же предложении."""
    stems = STEM.get(tag, [re.escape(tag)])
    for sent in sentences(blob):
        low = sent.lower()
        if any(re.search(p, low) for p in EXCEPT.get(tag, [])):
            continue
        for st in stems:
            for mm in re.finditer(r"(?<![\w])" + st, low):
                pre = low[:mm.start()]
                post = low[mm.end():mm.end() + 25]
                if GUARD.search(pre[-25:]):
                    continue
                if re.search(r"(?:^|[^а-яё])(не|без|вместо)\s+[^.]{0,60}$", pre):
                    continue
                if re.search(r"^\s*(?:его\s+|её\s+|их\s+)?(не|нет)", post):
                    continue
                return sent[max(0, mm.start() - 30):mm.end() + 30].strip()
    return None


def module_index(product):
    idx = {}
    for path in glob.glob(os.path.join(DATA, product, "*.json")):
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        for m in d.get("modules", []):
            idx[m["id"]] = m
    return idx


def fields_of(m, fields):
    ex = m.get("example") or {}
    out = {}
    for name in fields:
        if name == "example_result":
            out[name] = [ex.get("result", "")] if ex.get("result") else []
        elif name == "toolbar":
            out[name] = [t.get("label", "") for t in m.get("toolbar", [])]
        elif name == "facts":
            out[name] = [str(f.get("value", "")) for f in m.get("facts", [])]
        elif name == "purpose_first":
            p = (m.get("purpose") or "").strip()
            out[name] = [p.split(". ")[0]] if p else []
        else:
            v = m.get(name, [])
            out[name] = v if isinstance(v, list) else [v]
    return {k: [x for x in v if x] for k, v in out.items()}


def derive(product, fields, pick=None, idx=None):
    if pick is None:
        picker_path = os.path.join(DATA, f"picker-{product}.json")
        with open(picker_path, encoding="utf-8") as f:
            pick = json.load(f)
    vocab = sorted({t for q in pick["questions"] for o in q["options"] for t in o.get("tags", [])})
    idx = idx if idx is not None else module_index(product)
    prov, added = {}, {}
    for key, rec in pick["modules"].items():
        mid = key.split("/", 1)[1]
        m = idx.get(mid)
        if not m:
            continue
        cur = set(rec.get("tags", []))
        got = dict()
        for fname, vals in fields_of(m, fields).items():
            blob = " ".join(vals).lower()
            for t in vocab:
                if t in cur or t in got:
                    continue
                hit = find_hit(blob, t)
                if hit:
                    got[t] = {"field": fname, "match": hit}
        if got:
            added[key] = sorted(got)
            prov[key] = got
    return pick, added, prov


def coverage(pick, tags_by_key):
    groups = [q["options"] for q in pick["questions"]]
    total = full = any_ = 0
    for opt in itertools.product(*groups):
        total += 1
        best = 0
        for key, tags in tags_by_key.items():
            g = sum(1 for o in opt if set(o.get("tags", [])) & tags)
            best = max(best, g)
        if best >= 1:
            any_ += 1
        if best == len(opt):
            full += 1
    return {"triples": total, "full": full, "any": any_,
            "full_pct": round(full * 100.0 / total, 1) if total else 0}


def self_test():
    m = {"id": "x", "title": "GerbView", "subtitle": "просмотр Gerber",
         "outputs": ["проверка слоёв"], "facts": [{"value": "сверление смотрится отдельно"}],
         "dont_use": [{"text": "не для трассировки", "because": "только просмотр"}],
         "example": {"result": "найден сдвиг меди"}}
    idx = {"x": m}
    pick = {"questions": [{"id": "a", "options": [{"id": "a1", "tags": ["gerber"]},
                                                  {"id": "a2", "tags": ["трассировка"]}]}],
            "modules": {"p/x": {"title": "GerbView", "tags": []}}}
    _, added, prov = derive("p", ["title", "subtitle", "outputs", "facts", "example_result"],
                            pick=pick, idx=idx)
    # порча 1: отрицание в предложении не должно давать тег
    m2 = dict(m, facts=[{"value": "это не трассировка"}], example={"result": ""})
    _, added2, _ = derive("p", ["facts", "example_result"], pick=pick, idx={"x": m2})
    # порча 2: «трассировка лучей» — не разводка
    m3 = dict(m, facts=[{"value": "растровый и трассировка лучей"}], example={"result": ""})
    _, added3, _ = derive("p", ["facts", "example_result"], pick=pick, idx={"x": m3})
    checks = {
        "тег_gerber_есть": "gerber" in added.get("p/x", []),
        "тег_трассировка_нет": "трассировка" not in added.get("p/x", []),
        "есть_обоснование": bool(prov.get("p/x", {}).get("gerber")),
        "отрицание_не_даёт_тег": "трассировка" not in added2.get("p/x", []),
        "лучи_не_дают_тег": "трассировка" not in added3.get("p/x", []),
    }
    checks["годно"] = all(checks.values())
    print(json.dumps(checks, ensure_ascii=False, indent=1))
    return 0 if checks["годно"] else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--product", action="append", default=[])
    ap.add_argument("--fields", default="title,subtitle,outputs,facts,example_result,toolbar,"
                                        "purpose,use_when,inputs")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    fields = [f.strip() for f in a.fields.split(",") if f.strip()]
    prov_all = {}
    for p in a.product or PRODUCTS:
        pick, added, prov = derive(p, fields)
        before = {k: set(v.get("tags", [])) for k, v in pick["modules"].items()}
        after = {k: before[k] | set(added.get(k, [])) for k in before}
        print(p, "до", coverage(pick, before), "после", coverage(pick, after),
              "модулей с новыми тегами", len(added))
        if a.report:
            for k in list(added)[:8]:
                print("  ", k, added[k])
        prov_all[p] = prov
        if a.write:
            for k, tags in added.items():
                cur = pick["modules"][k].setdefault("tags", [])
                for t in tags:
                    if t not in cur:
                        cur.append(t)
            with open(os.path.join(DATA, f"picker-{p}.json"), "w", encoding="utf-8") as f:
                json.dump(pick, f, ensure_ascii=False, indent=1)
    if a.write:
        old = {}
        if os.path.exists(PROV):
            with open(PROV, encoding="utf-8") as f:
                old = json.load(f)
        old.update(prov_all)
        with open(PROV, "w", encoding="utf-8") as f:
            json.dump(old, f, ensure_ascii=False, indent=1)
        print("записано:", PROV)
    return 0


if __name__ == "__main__":
    sys.exit(main())
