"""Оракул данных и блока «Связки инструментов» (data/transfers.json, blocks_transfers).

Проверяет:
  1) схему JSON: 5–6 цепочек, поля, типы, длины, уникальность id;
  2) модули: product из {kicad, ansys, knime}, id существует в data/<product>/*.json,
     why непустой, нет повтора (product, id) внутри цепочки;
  3) факты: каждый числовой токен из текстов цепочки буквально встречается в сыром JSON
     перечисленных модулей (modules[] плюс systems[] для ansys/systems.json);
  4) format встречается без учёта регистра в сыром JSON перечисленных модулей;
  5) нет дублей шагов (внутри и между цепочками), pitfalls, title цепочек;
  6) рендер blocks_transfers.transfers_body(html.escape, data_dir=...): число карточек
     tr-mod, секций tr-chain, href карточек, ровно один <style>, нет сырого <script;
  7) гигиена: тексты цепочек и note прогоняются через tools/hygiene_lint.py --mode text,
     требуется hits == 0.

CLI:
  python3 tools/check_transfers.py [--json] [--data-dir DIR]
  python3 tools/check_transfers.py [--data-dir DIR] --self-test

Коды возврата:
  обычный прогон: 0 — провалов нет; 1 — есть провалы или нет transfers.json;
  --self-test:    2 — чистый вход без провалов и оба мутанта пойманы; 1 — иначе.

--data-dir задаёт каталог, в котором лежит transfers.json (по умолчанию ROOT/data);
модули атласа всегда ищутся в ROOT/data/<product>/*.json.
"""
from __future__ import annotations

import argparse
import glob
import html
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.join(ROOT, "tools"))

PRODUCTS = ("kicad", "ansys", "knime")
PRODUCT_SET = set(PRODUCTS)
FROM_TO = {"KiCad", "ANSYS", "KNIME"}
ID_RE = re.compile(r"^[a-z0-9-]+$")
NUM_RE = re.compile(r"\d+(?:[.,]\d+)?")
CHAIN_KEYS = ("id", "title", "from", "to", "task", "steps", "modules", "pitfalls", "format")
MAX_LINE = 300

_ATLAS_CACHE: dict[str, dict] = {}


def _load_atlas(module_root=None) -> dict:
    """Индекс product -> id -> [объекты модуля]. Ключ modules[], затем systems[]."""
    root = module_root or DATA
    if root in _ATLAS_CACHE:
        return _ATLAS_CACHE[root]
    atlas: dict[str, dict] = {}
    for product in PRODUCTS:
        table: dict[str, list] = {}
        # сначала modules[] (приоритетный источник сырого JSON), потом systems[]
        for key in ("modules", "systems"):
            for path in sorted(glob.glob(os.path.join(root, product, "*.json"))):
                try:
                    with open(path, encoding="utf-8") as f:
                        doc = json.load(f)
                except (OSError, ValueError):
                    continue
                items = doc.get(key) if isinstance(doc, dict) else None
                if not isinstance(items, list):
                    continue
                for mod in items:
                    if not isinstance(mod, dict):
                        continue
                    if key == "systems":
                        mid = mod.get("id") or mod.get("module")
                    else:
                        mid = mod.get("id")
                    if not isinstance(mid, str) or not mid:
                        continue
                    bucket = table.setdefault(mid, [])
                    if mod not in bucket:
                        bucket.append(mod)
        atlas[product] = table
    _ATLAS_CACHE[root] = atlas
    return atlas


def _raw_modules(atlas: dict, modules) -> str:
    """Сырой JSON перечисленных модулей цепочки, склеенный разделителем."""
    parts = []
    for m in modules:
        if not isinstance(m, dict):
            continue
        product = m.get("product")
        mid = m.get("id")
        if product not in PRODUCT_SET or not isinstance(mid, str):
            continue
        for mod in atlas.get(product, {}).get(mid, []):
            parts.append(json.dumps(mod, ensure_ascii=False))
    return "\n".join(parts)


def _join_texts(doc) -> str:
    """Все текстовые строки данных через перевод строки для hygiene_lint."""
    lines = []
    if not isinstance(doc, dict):
        return ""
    note = doc.get("note")
    if isinstance(note, str):
        lines.append(note)
    chains = doc.get("transfers")
    if not isinstance(chains, list):
        return "\n".join(lines)
    for ch in chains:
        if not isinstance(ch, dict):
            continue
        for key in ("title", "task", "format"):
            v = ch.get(key)
            if isinstance(v, str):
                lines.append(v)
        for key in ("steps", "pitfalls"):
            v = ch.get(key)
            if isinstance(v, list):
                lines.extend(x for x in v if isinstance(x, str))
        mods = ch.get("modules")
        if isinstance(mods, list):
            for m in mods:
                if isinstance(m, dict) and isinstance(m.get("why"), str):
                    lines.append(m["why"])
    return "\n".join(lines)


def _hygiene(doc):
    """Возвращает (ok, hits, by_rule, текст ошибки)."""
    lint = os.path.join(ROOT, "tools", "hygiene_lint.py")
    if not os.path.isfile(lint):
        return False, None, {}, "гигиена: нет tools/hygiene_lint.py"
    base = os.environ.get("LOCALAPPDATA")
    tmpdir = os.path.join(base, "Temp") if base else tempfile.gettempdir()
    if not os.path.isdir(tmpdir):
        tmpdir = tempfile.gettempdir()
    text = _join_texts(doc)
    path = None
    try:
        fd, path = tempfile.mkstemp(prefix="transfers_hyg_", suffix=".txt", dir=tmpdir)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
        proc = subprocess.run(
            [sys.executable, lint, "--mode", "text", path, "--json"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, None, {}, "гигиена: ошибка запуска %s" % exc
    finally:
        if path:
            try:
                os.remove(path)
            except OSError:
                pass
    out = proc.stdout or ""
    i = out.find("{")
    if i < 0:
        return False, None, {}, "гигиена: нет JSON в выводе (rc=%s)" % proc.returncode
    try:
        data = json.loads(out[i:])
    except ValueError as exc:
        return False, None, {}, "гигиена: JSON не разбирается: %s" % exc
    hits = data.get("hits")
    by_rule = data.get("by_rule") or {}
    if not isinstance(hits, int):
        return False, None, by_rule, "гигиена: в JSON нет hits"
    return hits == 0, hits, by_rule, None


def _check_html(block_html, chains, fails, ok):
    """Проверки рендера блока. chains — список dict-цепочек данных."""
    ok(isinstance(block_html, str) and block_html.strip() != "", "блок: пустой HTML")
    if not isinstance(block_html, str):
        return
    expected = []
    for ch in chains:
        if not isinstance(ch, dict):
            continue
        for m in ch.get("modules") or []:
            if isinstance(m, dict):
                expected.append((m.get("product"), m.get("id")))
    total_mod = len(expected)

    ok(block_html.count('class="tr-mod"') == total_mod,
       "блок: карточек tr-mod %d, ожидалось %d" % (block_html.count('class="tr-mod"'), total_mod))

    sec_re = re.compile(r'<section\b[^>]*class="tr-chain"[^>]*id="tr-[^"]*"')
    ok(len(sec_re.findall(block_html)) == len(chains),
       "блок: секций tr-chain %d, ожидалось %d" % (len(sec_re.findall(block_html)), len(chains)))

    ok(block_html.count("<style") == 1, "блок: <style> встречается %d раз, ожидалось 1"
       % block_html.count("<style"))
    ok("<script" not in block_html.lower(), "блок: сырой <script в HTML")

    # карточки модулей: атрибуты data-product, data-module, href
    cards_re = re.compile(r'<[a-zA-Z][^>]*class="tr-mod"[^>]*>', re.S)
    tag_re = re.compile(r'([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*"([^"]*)"')
    got = []
    for m in cards_re.finditer(block_html):
        tag = m.group(0)
        attrs = {k.lower(): v for k, v in tag_re.findall(tag)}
        rest = block_html[m.end():m.end() + 500]
        product = attrs.get("data-product")
        module = attrs.get("data-module")
        href = attrs.get("href")
        if href is None and "href" in rest:
            hm = re.search(r'href="([^"]*)"', rest)
            if hm:
                href = hm.group(1)
        got.append((product, module))
        want = "modules/%s/%s.html" % (product, module)
        ok(href == want, "блок: карточка %s/%s ведёт на %r, ожидалось %r"
           % (product, module, href, want))
    ok(sorted(map(str, got)) == sorted(map(str, expected)),
       "блок: карточки %s не совпадают с модулями данных %s" % (got, expected))
    ok(block_html.count("data-product=") == total_mod,
       "блок: вхождений data-product= %d, ожидалось %d"
       % (block_html.count("data-product="), total_mod))
    ok(block_html.count("data-module=") == total_mod,
       "блок: вхождений data-module= %d, ожидалось %d"
       % (block_html.count("data-module="), total_mod))


def check(doc, data_dir=None, module_root=None, with_block=True, block_html=None):
    """Проверяет документ transfers.json. Возвращает (провалы, проверок).

    data_dir — каталог с transfers.json для рендера blocks_transfers.transfers_body
    (если with_block и block_html не передан). module_root — где искать модули атласа,
    по умолчанию ROOT/data.
    """
    fails: list[str] = []
    checks = 0

    def ok(cond, msg):
        nonlocal checks
        checks += 1
        if not cond:
            fails.append(msg)

    atlas = _load_atlas(module_root)

    ok(isinstance(doc, dict), "верхний уровень не объект")
    if not isinstance(doc, dict):
        return fails, checks

    note = doc.get("note")
    ok(isinstance(note, str) and note.strip() != "", "note отсутствует или пустой")

    chains = doc.get("transfers")
    ok(isinstance(chains, list), "нет списка transfers")
    if not isinstance(chains, list):
        return fails, checks
    ok(5 <= len(chains) <= 6, "цепочек %d, ожидалось 5–6" % len(chains))

    seen_ids: set[str] = set()
    seen_titles: set[str] = set()
    seen_steps: dict[str, str] = {}
    seen_pitfalls: dict[str, str] = {}

    for idx, ch in enumerate(chains):
        tag = "цепочка #%d" % (idx + 1)
        ok(isinstance(ch, dict), "%s: не объект" % tag)
        if not isinstance(ch, dict):
            continue
        cid = ch.get("id")
        if isinstance(cid, str) and cid:
            tag = "цепочка %s" % cid
        for key in CHAIN_KEYS:
            ok(key in ch, "%s: нет ключа %s" % (tag, key))

        ok(isinstance(cid, str) and bool(cid.strip()), "%s: пустой id" % tag)
        if isinstance(cid, str) and cid:
            ok(bool(ID_RE.match(cid)), "%s: id не латиница-дефис" % tag)
            ok(cid not in seen_ids, "%s: повтор id" % tag)
            seen_ids.add(cid)

        title = ch.get("title")
        ok(isinstance(title, str) and title.strip() != "", "%s: пустой title" % tag)
        if isinstance(title, str) and title.strip():
            ok(len(title) <= MAX_LINE, "%s: title длиннее %d" % (tag, MAX_LINE))
            ok(title not in seen_titles, "%s: повтор title" % tag)
            seen_titles.add(title)

        src, dst = ch.get("from"), ch.get("to")
        ok(src in FROM_TO, "%s: from %r не из %s" % (tag, src, sorted(FROM_TO)))
        ok(dst in FROM_TO, "%s: to %r не из %s" % (tag, dst, sorted(FROM_TO)))
        ok(src != dst, "%s: from совпадает с to (%r)" % (tag, src))

        task = ch.get("task")
        ok(isinstance(task, str) and task.strip() != "", "%s: пустой task" % tag)
        if isinstance(task, str):
            ok(len(task) <= MAX_LINE, "%s: task длиннее %d" % (tag, MAX_LINE))

        fmt = ch.get("format")
        ok(isinstance(fmt, str) and fmt.strip() != "", "%s: пустой format" % tag)
        if isinstance(fmt, str):
            ok(len(fmt) <= MAX_LINE, "%s: format длиннее %d" % (tag, MAX_LINE))

        steps = ch.get("steps")
        ok(isinstance(steps, list), "%s: steps не список" % tag)
        if isinstance(steps, list):
            ok(3 <= len(steps) <= 6, "%s: шагов %d, ожидалось 3–6" % (tag, len(steps)))
            for si, s in enumerate(steps, 1):
                ok(isinstance(s, str) and s.strip() != "", "%s: шаг %d пустой" % (tag, si))
                if not isinstance(s, str) or not s.strip():
                    continue
                ok(len(s) <= MAX_LINE, "%s: шаг %d длиннее %d" % (tag, si, MAX_LINE))
                if s in seen_steps and seen_steps[s] != tag:
                    ok(False, "%s: шаг %d повторяет шаг из %s" % (tag, si, seen_steps[s]))
                elif s in seen_steps:
                    ok(False, "%s: шаг %d повторяется внутри цепочки" % (tag, si))
                else:
                    seen_steps[s] = tag

        pitfalls = ch.get("pitfalls")
        ok(isinstance(pitfalls, list), "%s: pitfalls не список" % tag)
        if isinstance(pitfalls, list):
            ok(2 <= len(pitfalls) <= 4, "%s: pitfalls %d, ожидалось 2–4" % (tag, len(pitfalls)))
            for pi, p in enumerate(pitfalls, 1):
                ok(isinstance(p, str) and p.strip() != "", "%s: pitfall %d пустой" % (tag, pi))
                if not isinstance(p, str) or not p.strip():
                    continue
                ok(len(p) <= MAX_LINE, "%s: pitfall %d длиннее %d" % (tag, pi, MAX_LINE))
                if p in seen_pitfalls and seen_pitfalls[p] != tag:
                    ok(False, "%s: pitfall %d повторяет пункт из %s" % (tag, pi, seen_pitfalls[p]))
                elif p in seen_pitfalls:
                    ok(False, "%s: pitfall %d повторяется внутри цепочки" % (tag, pi))
                else:
                    seen_pitfalls[p] = tag

        modules = ch.get("modules")
        ok(isinstance(modules, list), "%s: modules не список" % tag)
        if not isinstance(modules, list):
            continue
        ok(2 <= len(modules) <= 4, "%s: модулей %d, ожидалось 2–4" % (tag, len(modules)))
        seen_pairs: set[tuple] = set()
        for mi, m in enumerate(modules, 1):
            ok(isinstance(m, dict), "%s: модуль %d не объект" % (tag, mi))
            if not isinstance(m, dict):
                continue
            product = m.get("product")
            mid = m.get("id")
            why = m.get("why")
            ok(product in PRODUCT_SET, "%s: модуль %d product %r не из %s"
               % (tag, mi, product, list(PRODUCTS)))
            ok(isinstance(mid, str) and bool(mid.strip()), "%s: модуль %d без id" % (tag, mi))
            if isinstance(mid, str) and mid and product in PRODUCT_SET:
                ok(mid in atlas.get(product, {}), "%s: модуль %s/%s не найден в data/%s/*.json"
                   % (tag, product, mid, product))
                pair = (product, mid)
                ok(pair not in seen_pairs, "%s: повтор модуля %s/%s" % (tag, product, mid))
                seen_pairs.add(pair)
            ok(isinstance(why, str) and why.strip() != "", "%s: модуль %d пустой why" % (tag, mi))
            if isinstance(why, str) and why.strip():
                ok(len(why) <= MAX_LINE, "%s: why модуля %d длиннее %d" % (tag, mi, MAX_LINE))

        # факты и формат — по сырому JSON перечисленных модулей
        raw = _raw_modules(atlas, modules)
        texts = []
        for v in (title, task, fmt):
            if isinstance(v, str):
                texts.append(v)
        for lst in (steps, pitfalls):
            if isinstance(lst, list):
                texts.extend(x for x in lst if isinstance(x, str))
        for m in modules:
            if isinstance(m, dict) and isinstance(m.get("why"), str):
                texts.append(m["why"])
        missing = []
        for text in texts:
            for tok in NUM_RE.findall(text):
                if tok not in raw and tok not in missing:
                    missing.append(tok)
        ok(not missing, "%s: числа %s не найдены в JSON модулей цепочки"
           % (tag, ", ".join(missing)))
        if isinstance(fmt, str) and fmt.strip():
            ok(fmt.lower() in raw.lower(),
               "%s: формат %r не встречается в JSON модулей цепочки" % (tag, fmt))

    if with_block or block_html is not None:
        if block_html is None:
            try:
                from blocks_transfers import transfers_body
            except Exception as exc:  # noqa: BLE001
                ok(False, "блок: не импортируется blocks_transfers.transfers_body: %s" % exc)
                block_html = None
            else:
                try:
                    block_html = transfers_body(html.escape, data_dir=data_dir)
                except Exception as exc:  # noqa: BLE001
                    ok(False, "блок: transfers_body упал: %s" % exc)
                    block_html = None
        if block_html is not None:
            _check_html(block_html, chains, fails, ok)

    hy_ok, hits, by_rule, err = _hygiene(doc)
    if err:
        ok(False, err)
    else:
        detail = ""
        if hits:
            detail = ": " + ", ".join("%s=%s" % (k, v) for k, v in sorted(by_rule.items()))
        ok(hy_ok, "гигиена: срабатываний %s%s" % (hits, detail))

    return fails, checks


def _stats(doc) -> dict:
    chains = doc.get("transfers") if isinstance(doc, dict) else None
    chains = chains if isinstance(chains, list) else []
    modules = steps = pitfalls = 0
    for ch in chains:
        if not isinstance(ch, dict):
            continue
        mods = ch.get("modules")
        modules += len(mods) if isinstance(mods, list) else 0
        st = ch.get("steps")
        steps += len(st) if isinstance(st, list) else 0
        pf = ch.get("pitfalls")
        pitfalls += len(pf) if isinstance(pf, list) else 0
    return {"цепочек": len(chains), "модулей": modules, "шагов": steps, "пунктов": pitfalls}


def run(doc, data_dir=None, module_root=None, with_block=True):
    fails, checks = check(doc, data_dir=data_dir, module_root=module_root, with_block=with_block)
    summary = _stats(doc)
    summary["проверок"] = checks
    summary["провалов"] = len(fails)
    summary["ошибки"] = fails[:20]
    return summary


def _load(data_dir):
    path = os.path.join(data_dir or DATA, "transfers.json")
    if not os.path.isfile(path):
        return None, "нет файла transfers.json в %s" % (data_dir or DATA)
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f), None
    except (OSError, ValueError) as exc:
        return None, "transfers.json не читается: %s" % exc


def _empty_summary(fail):
    return {"цепочек": 0, "модулей": 0, "шагов": 0, "пунктов": 0,
            "проверок": 1, "провалов": 1, "ошибки": [fail]}


def self_test(data_dir=None):
    doc, err = _load(data_dir)
    if doc is None:
        out = {"чистый": _empty_summary(err), "мутант_id": None, "мутант_число": None,
               "мутант_пойман": False}
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 1
    clean = run(doc, data_dir=data_dir, with_block=True)

    mum = json.loads(json.dumps(doc))
    done = False
    if isinstance(mum.get("transfers"), list):
        for ch in mum["transfers"]:
            if not isinstance(ch, dict):
                continue
            for m in ch.get("modules") or []:
                if isinstance(m, dict) and m.get("id"):
                    m["id"] = "no-such-module"
                    done = True
                    break
            if done:
                break
    bad_id = run(mum, with_block=False)

    mnum = json.loads(json.dumps(doc))
    done = False
    if isinstance(mnum.get("transfers"), list):
        for ch in mnum["transfers"]:
            if not isinstance(ch, dict):
                continue
            steps = ch.get("steps")
            if isinstance(steps, list) and steps:
                steps[0] = (steps[0] if isinstance(steps[0], str) else "") + " 9973"
                done = True
                break
    bad_num = run(mnum, with_block=False)

    caught = (clean["провалов"] == 0 and bad_id["провалов"] > 0 and bad_num["провалов"] > 0)
    out = {
        "чистый": clean,
        "мутант_id": bad_id,
        "мутант_число": bad_num,
        "мутант_пойман": caught,
        "строка": "мутант пойман" if caught else "мутант не пойман",
    }
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if clean["провалов"] != 0:
        return 1
    return 2 if caught else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--data-dir", default=None)
    a = ap.parse_args()
    data_dir = os.path.abspath(a.data_dir) if a.data_dir else DATA
    if a.self_test:
        return self_test(data_dir)
    doc, err = _load(data_dir)
    if doc is None:
        summary = _empty_summary(err)
    else:
        summary = run(doc, data_dir=data_dir, with_block=True)
    print(json.dumps(summary, ensure_ascii=False, indent=1 if a.json else None))
    return 0 if summary["провалов"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
