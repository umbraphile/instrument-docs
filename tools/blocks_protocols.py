"""Страница «Протоколы испытаний: что это и как читать».

Данные — data/protocols.json:
  {"title": "...", "lead": "...", "sections": [
     {"kind": "prose",  "title": "...", "paras": ["..."]},
     {"kind": "table",  "title": "...", "head": ["..."], "rows": [["..."], ...]},
     {"kind": "cards",  "title": "...", "items": [{"title": "...", "text": "..."}]},
     {"kind": "steps",  "title": "...", "items": ["..."]},
     {"kind": "list",   "title": "...", "items": ["..."], "tone": "ok|bad"},
     {"kind": "checklist", "title": "...", "note": "...", "items": ["..."]},
     {"kind": "modules",   "title": "...", "note": "...", "head": ["..."],
      "rows": [{"req": "...", "task": "...", "ids": ["modal", "..."]}]},
     {"kind": "template",  "title": "...", "note": "...", "head": ["..."],
      "rows": [["Поле", "Что записать"], ...]},
     {"kind": "research",  "title": "...", "note": "...",
      "items": [{"path": "docs/...", "what": "..."}]}]}

Интерактив (чек-лист и копирование шаблона) живёт на самой странице: скрипты
встроены в блоки, чтобы не трогать общие assets/app.js. Состояние чек-листа
хранится в localStorage по ключу PAGE_CHECKS.

Страница ставится рядом с practice.html и toolbox.html: свой файл site/protocols.html,
тёмная тема наследуется из assets/app.css (классы .card, .table-wrap, .steps, .clean).
"""
import glob
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

PAGE_CHECKS = "atlas-protocol-check"


def load_protocols(path=None):
    """Читает data/protocols.json; на битом файле возвращает None, а не падает."""
    path = path or os.path.join(DATA, "protocols.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(doc, dict) or not doc.get("sections"):
        return None
    return doc


def stats(doc):
    """Счётчики для подписи под заголовком: секции, таблицы, строки таблиц."""
    secs = doc.get("sections") or []
    tables = [s for s in secs if s.get("kind") == "table"]
    rows = sum(len(s.get("rows") or []) for s in tables)
    return {"sections": len(secs), "tables": len(tables), "rows": rows}


def module_titles():
    """id модуля -> заголовок страницы. Читается из data/<product>/*.json."""
    titles = {}
    for path in glob.glob(os.path.join(DATA, "*", "*.json")):
        if os.path.basename(path) == "systems.json":
            continue
        try:
            with open(path, encoding="utf-8") as f:
                doc = json.load(f)
        except (OSError, ValueError):
            continue
        for m in doc.get("modules", []) if isinstance(doc, dict) else []:
            if isinstance(m, dict) and m.get("id") and m.get("title"):
                titles[m["id"]] = m["title"]
    return titles


def _prose(sec, esc, ctx):
    note = sec.get("note")
    paras = "".join(f"<p>{esc(p)}</p>" for p in sec.get("paras", []))
    return (f'<p class="small muted">{esc(note)}</p>' if note else "") + paras


def _list(sec, esc, ctx):
    tone = sec.get("tone", "")
    cls = f"clean {tone}".strip()
    items = "".join(f"<li>{esc(x)}</li>" for x in sec.get("items", []))
    return f'<ul class="{cls}">{items}</ul>'


def _steps(sec, esc, ctx):
    items = "".join(f"<li>{esc(x)}</li>" for x in sec.get("items", []))
    return f'<ol class="steps">{items}</ol>'


def _table(sec, esc, ctx):
    cols = "".join(f"<th>{esc(h)}</th>" for h in sec.get("head", []))
    body = "".join(
        "<tr>" + "".join(f"<td>{esc(c)}</td>" for c in row) + "</tr>"
        for row in sec.get("rows", []))
    return (f'<div class="table-wrap"><table><thead><tr>{cols}</tr></thead>'
            f"<tbody>{body}</tbody></table></div>")


def _cards(sec, esc, ctx):
    items = "".join(
        f'<div class="card pad-sm"><div class="card-title">{esc(i.get("title", ""))}</div>'
        f'<div class="card-sub">{esc(i.get("text", ""))}</div></div>'
        for i in sec.get("items", []))
    return f'<div class="grid cols-3">{items}</div>'


_CHECK_JS = """<script>
(function () {
  var KEY = '""" + PAGE_CHECKS + """';
  var TOTAL = {TOTAL};
  var boxes = Array.prototype.slice.call(
    document.querySelectorAll('#pcheck-list input[type=checkbox]'));
  var out = document.getElementById('pcheck-count');
  function read() {
    try { return JSON.parse(localStorage.getItem(KEY) || '{}') || {}; }
    catch (e) { return {}; }
  }
  function write(m) {
    try { localStorage.setItem(KEY, JSON.stringify(m)); } catch (e) {}
  }
  function count() {
    var n = 0;
    boxes.forEach(function (b) { if (b.checked) n++; });
    out.textContent = 'отмечено ' + n + ' из ' + TOTAL;
  }
  var state = read();
  boxes.forEach(function (b) {
    if (state[b.getAttribute('data-k')]) b.checked = true;
    b.addEventListener('change', function () {
      var m = read();
      m[b.getAttribute('data-k')] = b.checked;
      write(m);
      count();
    });
  });
  var reset = document.getElementById('pcheck-reset');
  if (reset) reset.addEventListener('click', function () {
    boxes.forEach(function (b) { b.checked = false; });
    write({});
    count();
  });
  count();
})();
</script>"""


def _checklist(sec, esc, ctx):
    items = sec.get("items") or []
    rows = "".join(
        f'<label class="pcheck-item"><input type="checkbox" data-k="{i}">'
        f"<span>{esc(x)}</span></label>"
        for i, x in enumerate(items))
    note = f'<p class="small muted">{esc(sec["note"])}</p>' if sec.get("note") else ""
    body = (f'<div class="pcheck" id="pcheck-list">'
            f'<div class="pcheck-items">{rows}</div>'
            f'<div class="pcheck-bar"><span id="pcheck-count" class="small">'
            f"отмечено 0 из {len(items)}</span>"
            f'<button type="button" class="pcheck-reset" id="pcheck-reset">Сбросить отметки</button>'
            f"</div></div>")
    return note + body + _CHECK_JS.replace("{TOTAL}", str(len(items)))


_COPY_JS = """<script>
(function () {
  var ta = document.getElementById('ptpl-text');
  var btn = document.getElementById('ptpl-copy');
  var st = document.getElementById('ptpl-status');
  function done(ok) {
    st.textContent = ok ? 'скопировано' : 'текст выделен: нажмите Ctrl+C';
  }
  function fallback() {
    ta.focus();
    ta.select();
    try { done(document.execCommand('copy')); }
    catch (e) { done(false); }
  }
  btn.addEventListener('click', function () {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(ta.value).then(function () { done(true); },
                                                  function () { fallback(); });
    } else {
      fallback();
    }
  });
})();
</script>"""


def _modules(sec, esc, ctx):
    titles = (ctx or {}).get("titles") or {}
    base = (ctx or {}).get("base", "")
    cols = "".join(f"<th>{esc(h)}</th>" for h in sec.get("head", []))
    body = ""
    for r in sec.get("rows", []):
        links = " ".join(
            f'<a class="badge" href="{base}modules/ansys/{esc(mid)}.html">'
            f"{esc(titles.get(mid, mid))}</a>"
            for mid in r.get("ids", []))
        body += (f"<tr><td><b>{esc(r.get('req', ''))}</b></td>"
                 f"<td>{esc(r.get('task', ''))}</td>"
                 f'<td><div class="chips" style="margin:0">{links}</div></td></tr>')
    note = f'<p class="small muted">{esc(sec["note"])}</p>' if sec.get("note") else ""
    return (note + f'<div class="table-wrap"><table><thead><tr>{cols}</tr></thead>'
            f"<tbody>{body}</tbody></table></div>")


def _template(sec, esc, ctx):
    cols = "".join(f"<th>{esc(h)}</th>" for h in sec.get("head", []))
    rows_data = sec.get("rows", [])
    body = "".join(
        "<tr>" + "".join(f"<td>{esc(c)}</td>" for c in row) + "</tr>"
        for row in rows_data)
    lines = ["Поле\tЗначение"] + [f"{row[0]}\t" for row in rows_data if row]
    text = esc("\n".join(lines))
    note = f'<p class="small muted">{esc(sec["note"])}</p>' if sec.get("note") else ""
    return (note
            + f'<div class="table-wrap"><table><thead><tr>{cols}</tr></thead>'
            f"<tbody>{body}</tbody></table></div>"
            + '<div class="ptpl-wrap"><div class="small muted" style="margin:12px 0 6px">'
              "Заготовка для вставки</div>"
            + f'<textarea id="ptpl-text" class="ptpl" readonly spellcheck="false" '
              f'aria-label="Заготовка протокола для вставки" '
              f'rows="{len(lines) + 1}">{text}</textarea>'
            + '<div class="pcheck-bar"><button type="button" class="pcheck-reset" '
              'id="ptpl-copy">Копировать шаблон</button>'
              '<span id="ptpl-status" class="small muted"></span></div></div>'
            + _COPY_JS)


def _research(sec, esc, ctx):
    items = "".join(
        f'<li><code>{esc(i.get("path", ""))}</code> — {esc(i.get("what", ""))}</li>'
        for i in sec.get("items", []))
    note = f'<p class="small muted">{esc(sec["note"])}</p>' if sec.get("note") else ""
    return note + f'<ul class="clean">{items}</ul>'


_RENDER = {
    "prose": _prose,
    "list": _list,
    "steps": _steps,
    "table": _table,
    "cards": _cards,
    "checklist": _checklist,
    "modules": _modules,
    "template": _template,
    "research": _research,
}


def section_html(sec, esc, ctx=None):
    """Одна секция: заголовок плюс тело выбранного вида."""
    if not isinstance(sec, dict):
        return ""
    kind = sec.get("kind", "prose")
    render = _RENDER.get(kind)
    if render is None:
        return ""
    title = sec.get("title", "")
    head = f"<h2>{esc(title)}</h2>" if title else ""
    return f'<section class="proto-sec" data-kind="{esc(kind)}">{head}{render(sec, esc, ctx)}</section>'


_CSS = ("<style>"
        ".proto-sec td,.proto-sec th{overflow-wrap:break-word;word-break:normal}"
        ".proto-sec th:first-child,.proto-sec td:first-child{min-width:150px}"
        ".proto-sec td:first-child{font-weight:600}"
        ".proto-sec{margin:26px 0}"
        ".pcheck-items{display:grid;gap:4px}"
        ".pcheck-item{display:flex;gap:10px;align-items:flex-start;padding:9px 12px;"
        "border:1px solid var(--line);border-radius:8px;background:var(--panel);cursor:pointer}"
        ".pcheck-item input{margin:3px 0 0;width:16px;height:16px;accent-color:var(--accent);flex:0 0 auto}"
        ".pcheck-item:has(input:checked){border-color:var(--accent);background:var(--accent-soft)}"
        ".pcheck-bar{display:flex;gap:12px;align-items:center;margin-top:10px;flex-wrap:wrap}"
        ".pcheck-reset{cursor:pointer;padding:7px 12px;border-radius:8px;border:1px solid var(--line);"
        "background:var(--panel);color:var(--text);font:inherit}"
        ".pcheck-reset:hover{border-color:var(--accent);color:var(--accent)}"
        ".ptpl{width:100%;box-sizing:border-box;padding:10px 12px;border-radius:8px;"
        "border:1px solid var(--line);background:var(--bg-soft);color:var(--text);"
        "font-family:var(--mono);font-size:13px;line-height:1.7;resize:vertical}"
        "</style>")


def protocols_page(base, esc, head, topbar, search_overlay, finish):
    """Собирает site/protocols.html. Пустая строка, если данных нет."""
    doc = load_protocols()
    if not doc:
        return ""
    s = stats(doc)
    ctx = {"titles": module_titles(), "base": base}
    body = "".join(section_html(sec, esc, ctx) for sec in doc.get("sections", []))
    lead = f'<p class="lead">{esc(doc["lead"])}</p>' if doc.get("lead") else ""
    page = f"""{head(doc.get("title", "Протоколы испытаний") + " — Атлас", base, _CSS)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), ("Протоколы испытаний", "")], base)}
<div class="layout" style="grid-template-columns:1fr">
<main style="max-width:1100px;margin:0 auto">
 <h1>{esc(doc.get("title", "Протоколы испытаний"))}</h1>
 {lead}
 <p class="small muted">{s["sections"]} разделов, {s["tables"]} таблицы, {s["rows"]} строк
 в таблицах. Числа режимов даны как типовые промышленные уровни; там, где числа нет
 в наших выписках, так и написано — «по ТЗ».</p>
 {body}
</main>
</div>
<script src="{base}assets/search.js"></script>
<script src="{base}assets/app.js"></script>
</body></html>"""
    return finish(page)
