#!/usr/bin/env python3
"""Линтер артефактов генерации. Меряет текст на признаки машинного письма.

Режимы: loc (значения HJSON), comments (комментарии/docstring кода), text (строки).
Правила с ID; вывод — обычная таблица или --json для машинной приёмки.

Примеры:
  python hygiene_lint.py loc localization/en
  python hygiene_lint.py text docs/*.md --json
  python hygiene_lint.py comments core --lang ru
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
from dataclasses import dataclass, field

# ---------------------------------------------------------------- правила

@dataclass
class Hit:
    rule: str
    severity: int
    line: int
    text: str
    match: str


@dataclass
class Rule:
    rid: str
    name: str
    severity: int
    ru: list[str]
    en: list[str]
    note: str = ""
    flags: int = re.IGNORECASE
    # Где правило имеет смысл. None — во всех режимах. Продуктовая строка и
    # документация различаются: в доке «в коде», «эндпоинт», «я правил» — норма.
    modes: tuple[str, ...] | None = None
    # Фоновое наблюдение (severity 0): считается отдельно, в плотность и гейт не идёт.
    background: bool = False


RULES: list[Rule] = [
    Rule("R01", "антропоморфизм", 3,
         [r"\bя\b", r"\bмой\b", r"\bмоя\b", r"\bжду\b", r"\bпомогаю\b",
          r"\bпереподключаюсь\b", r"\bрисую\b", r"\bотправляю\b", r"\bне могу\b"],
         [r"\bI\s+(?:am|’m|'m)\b", r"\bI\s+(?:don’t|don't|do not|will not|won’t|won't)\b",
          r"\bmy\b", r"\bI’m waiting\b", r"\bI\s+draw\b", r"\bI'm\b"],
         "программа говорит о себе как о человеке",
         modes=("loc", "comments")),
    Rule("R02", "утечка реализации", 2,
         [r"по протоколу", r"как указано в протоколе", r"в коде\b", r"как было в коде",
          r"эндпоинт", r"вернул(?:а|о)? .{0,20}поля", r"поле ответа", r"сигнатур[аы] gltf"],
         [r"as specified by", r"per the protocol", r"in the code\b", r"event flow",
          r"response field", r"signature\)", r"the server returned"],
         "внутренности системы на месте смысла",
         modes=("loc",)),
    Rule("R03", "оправдание в скобках", 3,
         [r"\((?:так как|потому что|чтобы|на случай|поэтому|именно|что значит|это когда)",
          r"\((?:сборка|перевод|запрос|сервер|модель)[^)]{0,60}(?:пойдёт|идёт|делает)"],
         [r"\((?:so that|because|since|in order to|which means|this means)",
          r"\((?:the assembly|the build|the request|the server)"],
         "пояснение причины, которое читателю не нужно"),
    Rule("R04", "лишняя инструкция", 2,
         [r"(?:нажмите|щёлкните|выберите|откройте).{0,60}(?:и|затем|потом)\s+(?:щёлкните|выберите|откройте|нажмите)",
          r"для этого (?:нужно|следует)", r"обратите внимание"],
         [r"(?:click|press|select|open).{0,60}(?:and then|then)\s+(?:click|press|select|open)",
          r"in order to .{0,40}(?:click|press|select)", r"note that"],
         "пересказ очевидного порядка действий"),
    Rule("R05", "канцелярит-обещание", 2,
         [r"\bпозволяет\s+(?:быстро|легко|просто|удобно|эффективно|надёжно|надежно|значительно|без труда)",
          r"\bявля(?:ется|ются)\s+(?:важн|ключев|основн|необходим|краеугольн)\w*",
          r"\bосуществляет", r"\bпредставляет собой\b", r"\bфункционал\b"],
         [r"\ballows you to\b", r"\benables you to\b", r"\bprovides the ability\b",
          r"\bfacilitates\b", r"\bleverages\b", r"\bseamless", r"\brobust\b", r"\bpowerful\b"],
         "глагол-обёртка с оценкой вместо действия"),
    Rule("R06", "заполнитель и хедж", 2,
         [r"важно отметить", r"стоит отметить", r"следует отметить", r"по сути",
          r"\bфактически\b", r"на самом деле", r"как бы\b", r"\bчестно\b",
          r"по большому счёту", r"\bпросто\b"],
         [r"\bplease note\b", r"\bit is important to note\b", r"\bnote that\b",
          r"\bbasically\b", r"\bactually\b", r"\bsimply\b", r"\bjust\b",
          r"\bat the end of the day\b", r"\bin order to\b"],
         "слова, которыми текст уговаривает читателя"),
    Rule("R07", "сравнение-отрицание", 2,
         [r"не просто .{1,40},? а\b", r"это не .{1,30}, это\b", r"не только .{1,30}, но и\b"],
         [r"not just .{1,40}, but\b", r"it'?s not (?:just )?.{1,30}, it'?s\b",
          r"not only .{1,30} but also\b"],
         "риторическая конструкция ради нажима"),
    Rule("R08", "риторический зачин", 1,
         [r"^\s*(?:итак|давайте разберёмся|давайте посмотрим|в этом разделе|здесь мы)\b"],
         [r"^\s*(?:so,|let'?s|here'?s what|welcome)\b"],
         "объявление вместо сообщения"),
    Rule("R09", "плотность тире", 2,
         [r"—.*—", r"—[^—]{0,25}—"],
         [r"—.*—", r"—[^—]{0,25}—"],
         "два тире в одной фразе: письмо «через вставки»"),
    Rule("R10", "эмодзи и markdown", 3,
         [r"[\U0001F300-\U0001FAFF\u2700-\u27BF]", r"✅|⚠️|🚀|💡"],
         [r"[\U0001F300-\U0001FAFF\u2700-\u27BF]", r"✅|⚠️|🚀|💡"],
         "разметка чата в готовом продукте",
         modes=("loc",)),
    Rule("R11", "многословие", 2, [], [], "строка длиннее порога режима"),
    Rule("R12", "повтор смысла", 3, [], [], "соседние фрагменты говорят одно и то же"),
    Rule("R13", "третье-перечисление", 0, [], [], "перечисление ровно из трёх (фон, не сигнал)",
         background=True),
    Rule("R14", "хвостовое отрицание", 2,
         [r",\s*без \w+[.!?]$", r",\s*никаких \w+[.!?]$"],
         [r",\s*no \w+[.!?]$", r",\s*not a single \w+[.!?]$"],
         "обрубок-лозунг в конце фразы"),    Rule("R15", "заглушка вместо ответа", 2,
         [r"причина не названа", r"^данных нет[.!?]?$", r"неизвестно[.!?]?$", r"нет объяснения"],
         [r"no explanation", r"the reason was not given", r"reason unknown"],
         "пустое место завёрнуто в фразу"),
    Rule("R17", "антитеза", 3,
         [],
         [r",\s*not\s+(?:a|an|the|by|from|for)\b", r"not\s+[^,.]{2,40},\s*but\s+"],
         "«X, не Y» и «не X, а Y»: нажим вместо утверждения"),
    Rule("R18", "самооценка", 3,
         [r"\bчестно\b", r"\bаккуратно\b", r"\bвнимательно\b", r"\bстрого говоря\b",
          r"\bпо-настоящему\b", r"\bкак следует\b"],
         [r"\bhonestly\b", r"\bcarefully\b", r"\bproperly\b", r"\btruly\b"],
         "наречие оценивает работу вместо факта"),
    Rule("R19", "тире-связка", 0,
         [r"[А-Яа-яЁё0-9]{2,}\s—\s(?:по|для|через|из|от|под|над)\b"],
         [r"\w+\s—\s(?:is|are|the|a|an)\b"],
         "лозунг с тире вместо фразы (фон: эллипсис в русском неотличим от лозунга)",
         background=True),
    Rule("R20", "мета-комментарий", 2,
         [r"—\s*по фактам\b", r"\bпо фактам, а не по отчёт"],
         [r"\bdeliverable\b", r"\bacceptance\b.{0,20}\bby facts\b"],
         "отчёт о собственном процессе вместо результата"),
    Rule("R16", "вежливость-обёртка", 2,
         [r"\bпожалуйста\b", r"\bспасибо\b", r"\bудачи\b", r"!$"],
         [r"\bplease\b", r"\bthank you\b", r"\bhope this helps\b", r"!$"],
         "служебная любезность в продукте"),
]

SEV_NAMES = {1: "низкий", 2: "средний", 3: "высокий"}

LONG_VALUE = {"loc": 110, "comments": 150, "text": 400}


# ---------------------------------------------------------------- извлечение

def iter_units(path: str, mode: str, lang: str):
    """Отдаёт (номер строки, текст) для проверки."""
    try:
        raw = io.open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return
    lines = raw.splitlines()

    if mode == "auto":
        ext = os.path.splitext(path)[1].lower()
        if ext in (".hjson", ".yaml", ".yml", ".json"):
            mode = "loc"
        elif ext in (".py", ".js", ".ts", ".cs", ".kt", ".java", ".lua"):
            mode = "comments"
        else:
            mode = "text"

    if mode == "loc":
        key_re = re.compile(r'^\s*([A-Za-z0-9_.\-]+)\s*:\s*"(.*)"\s*$')
        for i, line in enumerate(lines, 1):
            m = key_re.match(line)
            if m:
                yield i, f"{m.group(1)}={m.group(2)}", m.group(2)
        return

    if mode == "comments":
        in_doc = False
        for i, line in enumerate(lines, 1):
            s = line.strip()
            if s.startswith("#") or s.startswith("//") or s.startswith("/*") or s.startswith("*"):
                body = s.lstrip("#/*").strip()
                if body:
                    yield i, body, body
            elif s.count('"""') == 1:
                in_doc = not in_doc
                body = s.strip('"').strip()
                if body:
                    yield i, body, body
            elif in_doc:
                if s:
                    yield i, s, s
        return

    in_fence = False
    for i, line in enumerate(lines, 1):
        s = line.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not s:
            continue
        yield i, s, s


# ---------------------------------------------------------------- проверка

CYR = re.compile(r"[А-Яа-яЁё]")
WORD = re.compile(r"[А-Яа-яЁёA-Za-z]{3,}")


def norm_words(text: str) -> set[str]:
    stop = {"для", "при", "что", "как", "это", "все", "или", "чем", "так", "его", "она",
            "они", "если", "только", "уже", "ещё", "еще", "быть", "было", "есть",
            "the", "and", "for", "that", "this", "with", "not", "are", "was", "you"}
    return {w.lower() for w in WORD.findall(text) if w.lower() not in stop}


QUOTE_PATTERNS = [
    r"`[^`]*`",
    r"«[^»]*»",
    r"„[^“]*“",
    r"“[^”]*”",
    r'"[^"\n]{0,120}"',
]


def check_unit(unit: str, target: str, lang: str, mode: str = "text") -> list[Hit]:
    hits: list[Hit] = []
    if mode == "text":
        # примеры в кавычках и цитаты — материал разбора, не текст продукта
        for pat in QUOTE_PATTERNS:
            target = re.sub(pat, " ", target)
        if unit.lstrip().startswith(">"):
            return hits
    for rule in RULES:
        if rule.rid in ("R09", "R11", "R12", "R13"):
            continue
        if rule.modes is not None and mode != "auto" and mode not in rule.modes:
            continue
        # таблица и заголовок не несут продуктового текста: «данных нет» в ячейке
        # и пояснение в скобках у заголовка — норма
        if rule.rid in ("R03", "R15") and unit.lstrip().startswith(("|", "#")):
            continue
        # риторика русского письма: в английском те же знаки — норма
        if lang != "ru" and rule.rid in ("R17", "R19"):
            continue
        pats = rule.ru if lang == "ru" else rule.en
        for pat in pats:
            for m in re.finditer(pat, target, rule.flags | re.MULTILINE):
                hits.append(Hit(rule.rid, rule.severity, 0, target[:200], m.group(0)))
                break
    # R17 в тексте: антитеза в самом заголовке или в жирном лид-ине пункта.
    # В теле пункта русское «X, не Y» часто несёт точный контраст
    # («на аккаунт, не на ключ»), и регуляркой нажим от факта не отличить.
    if mode == "text":
        head = unit
        if not head.lstrip().startswith("#"):
            m_head = re.match(r"^\s*(?:-\s+|\d+\.\s+)?\*\*(.+?)\*\*", unit)
            head = m_head.group(1) if m_head else ""
        if head and re.search(r",\s*(?:а\s+)?не\s+\w", head) and not re.search(r",\s*не\s+\S+\s+ли\b", head):
            hits.append(Hit("R17", 2, 0, unit[:200], "антитеза в заголовке"))
    # R08: вопрос вместо сообщения — только в продуктовой строке
    if mode == "loc" and unit.rstrip().endswith("?"):
        hits.append(Hit("R08", 1, 0, unit[:200], "вопрос"))
    # R09: вставка внутри фразы. Параллельные пары «термин — значение» и таблицы не считаются:
    # вставка короткая и не содержит перечисления внутри.
    if not unit.lstrip().startswith("|"):
        for m in re.finditer(r"—([^—]{1,25})—", unit):
            middle = m.group(1)
            if any(ch in middle for ch in ",;:()"):
                continue
            if not re.search(r"\w", middle):
                continue
            hits.append(Hit("R09", 1, 0, unit[:200], m.group(0)))
            break
    # R13: ровно три однородных члена (фон, не сигнал)
    if len(re.findall(r",", unit)) >= 2 and re.search(r",\s*[^,]{1,25},?\s*и\s", unit):
        hits.append(Hit("R13", 0, 0, unit[:200], "a, b, и c"))
    return hits


def lint_file(path: str, mode: str, lang: str) -> dict:
    hits: list[Hit] = []
    chars = 0
    prev_text = ""
    prev_key = ""
    prev_words: set[str] = set()

    for lineno, unit, value in iter_units(path, mode, lang):
        chars += len(value)
        target_lang = lang
        if lang == "auto":
            target_lang = "ru" if CYR.search(value) else "en"

        for h in check_unit(value, value, target_lang, mode):
            h.line = lineno
            hits.append(h)

        limit = LONG_VALUE.get(mode, 400)
        if mode == "text" and path.lower().endswith(".md"):
            # в доке длина строки — вёрстка; многословие видно по числу фраз
            sentences = len(re.findall(r"[.!?…](?:\s|$)", value))
            if sentences > 6 or len(value) > 900:
                hits.append(Hit("R11", 2, lineno, value[:200],
                                f"{sentences} фраз, {len(value)} симв."))
        elif len(value) > limit:
            sev = 3 if len(value) > limit * 1.6 else 2
            hits.append(Hit("R11", sev, lineno, value[:200], f"{len(value)} симв."))

        # R12: соседние строки повторяют смысл
        w = norm_words(value)
        extends = prev_text.startswith(value[:40]) or value.startswith(prev_text[:40])
        in_table = unit.lstrip().startswith("|")
        if (not in_table and prev_words and len(w) >= 8 and len(prev_words) >= 8
                and not extends):
            j = len(w & prev_words) / len(w | prev_words)
            if j > 0.72:
                hits.append(Hit("R12", 3, lineno, value[:200],
                                f"совпадение {int(j * 100)}% с предыдущим"))
        prev_words, prev_text, prev_key = w, value, unit

    by_rule: dict[str, int] = {}
    info_by_rule: dict[str, int] = {}
    signal = [h for h in hits if h.severity > 0]
    for h in hits:
        bucket = by_rule if h.severity > 0 else info_by_rule
        bucket[h.rule] = bucket.get(h.rule, 0) + 1
    return {
        "path": path,
        "chars": chars,
        "hits": len(signal),
        "info": len(hits) - len(signal),
        "density": round(len(signal) / max(chars, 1) * 1000, 2),
        "severity": sum(h.severity for h in signal),
        "by_rule": by_rule,
        "info_by_rule": info_by_rule,
        "examples": [{"rule": h.rule, "line": h.line, "match": h.match, "text": h.text}
                     for h in signal[:12]],
    }


def collect(paths: list[str], mode: str, lang: str) -> list[str]:
    files: list[str] = []
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, names in os.walk(p):
                dirs[:] = [d for d in dirs if d not in
                           (".git", "node_modules", ".venv", ".venv-web", "__pycache__", "out")]
                for n in names:
                    if n.lower().endswith((".hjson", ".md", ".txt", ".py", ".js", ".json")):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p):
            files.append(p)
    return files


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--mode", default="auto", choices=["auto", "loc", "comments", "text"])
    ap.add_argument("--lang", default="auto", choices=["auto", "ru", "en"])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--fail-over", type=float, default=None,
                    help="вернуть код 1, если плотность выше порога (гейт)")
    args = ap.parse_args()

    files = collect(args.paths, args.mode, args.lang)
    if not files:
        print("нет файлов для проверки", file=sys.stderr)
        return 2

    results = [lint_file(f, args.mode, args.lang) for f in files]
    results.sort(key=lambda r: r["density"], reverse=True)

    total_chars = sum(r["chars"] for r in results)
    total_hits = sum(r["hits"] for r in results)
    total_info = sum(r.get("info", 0) for r in results)
    by_rule: dict[str, int] = {}
    for r in results:
        for k, v in r["by_rule"].items():
            by_rule[k] = by_rule.get(k, 0) + v

    summary = {
        "files": len(results),
        "chars": total_chars,
        "hits": total_hits,
        "info": total_info,
        "density_per_1k": round(total_hits / max(total_chars, 1) * 1000, 2),
        "by_rule": dict(sorted(by_rule.items(), key=lambda kv: -kv[1])),
        "worst": results[:args.top],
    }

    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(f"файлов: {len(results)}  символов: {total_chars}  срабатываний: {total_hits}"
              f"  плотность: {summary['density_per_1k']} на 1000 символов")
        print("\nпо правилам:")
        names = {r.rid: (r.name, r.severity) for r in RULES}
        for rid, cnt in summary["by_rule"].items():
            name, sev = names.get(rid, ("?", 0))
            print(f"  {rid} {name:<32} {cnt:>5}  ({SEV_NAMES.get(sev, '?')})")
        print("\nхудшие файлы:")
        for r in results[:args.top]:
            print(f"  {r['density']:>7.2f}  {r['hits']:>4}  {r['path']}")
        if results:
            w = results[0]
            print(f"\nпримеры из {w['path']}:")
            for e in w["examples"]:
                print(f"  {e['rule']} стр.{e['line']}: {e['match']!r} | {e['text'][:110]}")

    if args.fail_over is not None and summary["density_per_1k"] > args.fail_over:
        print(f"\nГЕЙТ: плотность {summary['density_per_1k']} > {args.fail_over}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
