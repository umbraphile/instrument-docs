"""Страница Toolbox: состав Workbench как в установке, по группам.

Страница рабочая, а не справочная: поиск по названию/описанию с подсветкой,
чипы групп, сортировка по названию (состояние в localStorage), копирование
ссылки кнопкой (clipboard + фолбэк) и якоря на разделы.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SITE = os.path.join(ROOT, "site")

# Порядок групп атласа ANSYS — тот же, что в build_site.GROUP_ORDER["ansys"].
ANSYS_GROUP_ORDER = ["platform", "structure", "coupled", "dynamics", "thermal",
                     "fluids", "turbo", "em", "optics"]


def _slug(title):
    return title.lower().replace(" ", "-")


def ansys_modules():
    """Все страницы ANSYS из data/ansys/*.json: id, название, группа, подзаголовок, иконка."""
    folder = os.path.join(DATA, "ansys")
    order = {g: i for i, g in enumerate(ANSYS_GROUP_ORDER)}
    rows = []
    if not os.path.isdir(folder):
        return rows
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            doc = json.load(f)
        group = doc.get("group", "")
        group_title = doc.get("group_title") or group
        for m in doc.get("modules", []):
            rows.append({
                "id": m["id"],
                "title": m.get("title", m["id"]),
                "subtitle": m.get("subtitle", ""),
                "icon": m.get("icon", ""),
                "group": group,
                "group_title": group_title,
                "order": order.get(group, 99),
            })
    rows.sort(key=lambda r: (r["order"], r["title"].lower()))
    return rows


def page_refs(systems):
    """id страниц атласа, на которые ссылаются записи toolbox.json."""
    ids = set()
    for s in systems:
        page = s.get("page") or ""
        if page.startswith("modules/ansys/") and page.endswith(".html"):
            ids.add(page[len("modules/ansys/"):-len(".html")])
    return ids


def tbx_row(s, kind, group_key, anchor, base, esc, icon_img, icons_ok):
    """Одна строка каталога: данные для поиска/сортировки живут в data-атрибутах."""
    page = s.get("page") or ""
    has = bool(page) and os.path.exists(os.path.join(SITE, page))
    icon_ref = s.get("icon") or ""
    icon = (icon_img(icon_ref, 22, base) if icon_ref and icons_ok(icon_ref)
            else '<span class="tbx-ic-empty"></span>')
    title = esc(s.get("title", ""))
    if has:
        name_html = f'<a class="tbx-name" href="{base}{esc(page)}">{title}</a>'
        href = f"{base}{esc(page)}"
    else:
        name_html = f'<span class="tbx-name">{title}</span>'
        href = f"#{anchor}"
    ru = s.get("ru") or ("компонент Workbench" if kind == "extra" else "")
    inst = s.get("install_id") or ""
    sub_bits = []
    if ru:
        sub_bits.append(esc(ru))
    if inst:
        sub_bits.append(f'<span class="mono">{esc(inst)}</span>')
    sub = " · ".join(sub_bits)
    note = s.get("note") or ""
    note_html = f'<div class="small muted tbx-note">{esc(note)}</div>' if note else ""
    if kind == "outside":
        st_in = '<span class="tbx-st off">вне Toolbox —</span>'
    else:
        st_in = '<span class="tbx-st ok">в Toolbox ✓</span>'
    st_page = ('<span class="tbx-st ok">есть страница ✓</span>' if has
               else '<span class="tbx-st off">есть страница —</span>')
    search = " ".join([s.get("title", ""), ru, inst, note,
                       s.get("source", "")]).lower()
    return (f'<tr class="tbx-row" data-kind="{esc(kind)}" data-group="{esc(group_key)}" '
            f'data-title="{title}" data-sort="{esc(str(s.get("title", "")).lower())}" '
            f'data-search="{esc(search)}">'
            f'<td class="tbx-ic">{icon}</td>'
            f'<td><div class="tbx-t">{name_html}</div>'
            f'<div class="small muted">{sub}</div>{note_html}</td>'
            f'<td class="tbx-status">{st_in}{st_page}</td>'
            f'<td class="tbx-act"><button type="button" class="tbx-copy" data-href="{esc(href)}" '
            f'title="Скопировать ссылку"><span class="tbx-copy-label">копировать</span></button></td>'
            f'</tr>')


CSS = """<style>
.tbx-bar{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);
 padding:12px 14px;display:flex;flex-direction:column;gap:10px;margin:18px 0 6px}
.tbx-row1{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
#tbx-q{flex:1 1 280px;min-width:200px;padding:8px 11px;border-radius:8px;border:1px solid var(--line);
 background:var(--bg);color:var(--text);font:14px var(--sans)}
#tbx-q:focus{outline:none;border-color:var(--accent)}
.tbx-count{font-size:12px;color:var(--muted);white-space:nowrap;font-variant-numeric:tabular-nums}
.tbx-btn{font:12px var(--sans);padding:6px 11px;border-radius:8px;cursor:pointer;
 border:1px solid var(--line);background:var(--panel);color:var(--text);white-space:nowrap}
.tbx-btn:hover{border-color:var(--accent);color:var(--accent)}
.tbx-btn[aria-pressed="true"]{border-color:var(--accent);background:var(--accent-soft)}
.chip{font-family:var(--sans)}
.tbx-anchors{font-size:12px;color:var(--muted);margin:8px 0 0;display:flex;gap:14px;flex-wrap:wrap}
.tbx-anchors a{color:var(--muted)}
.tbx-anchors a:hover{color:var(--accent)}
.tbx-group,#outside-toolbox,#coverage{scroll-margin-top:76px}
.tbx-group.is-empty{display:none}
tr.tbx-row.is-hidden{display:none}
.tbx-ic{width:34px}
.tbx-ic-empty{display:inline-block;width:22px;height:22px;border-radius:5px;
 background:var(--panel-2);border:1px solid var(--line)}
.tbx-t{font-weight:600}
.tbx-note{max-width:52ch}
.tbx-status{white-space:nowrap}
.tbx-status .tbx-st{display:block;font-size:11.5px;line-height:1.7}
.tbx-st.ok{color:var(--ok)}
.tbx-st.off{color:var(--dim)}
.tbx-act{text-align:right}
.tbx-copy{font:11.5px var(--sans);padding:4px 9px;border-radius:7px;cursor:pointer;
 border:1px solid var(--line);background:var(--panel-2);color:var(--muted);white-space:nowrap}
.tbx-copy:hover{color:var(--accent);border-color:var(--accent)}
.tbx-copy.done{color:var(--ok);border-color:var(--ok)}
.tbx-copy.fail{color:var(--warn);border-color:var(--warn)}
.tbx-manual{display:block;margin-top:6px;width:100%;max-width:260px;margin-left:auto;
 font:11px var(--mono);padding:3px 6px;border-radius:6px;border:1px solid var(--accent);
 background:var(--bg);color:var(--text)}
mark{background:color-mix(in srgb,var(--accent) 38%,transparent);color:var(--text);
 border-radius:3px;padding:0 1px}
#tbx-empty{padding:18px;border:1px dashed var(--line);border-radius:var(--radius);
 color:var(--muted);font-size:13px;margin:14px 0}
@media (max-width:720px){.tbx-status{display:none}}
</style>"""

JS = """<script>
(function () {
  var q = document.getElementById('tbx-q');
  if (!q) return;
  var countEl = document.getElementById('tbx-count');
  var outCountEl = document.getElementById('tbx-out-count');
  var sortBtn = document.getElementById('tbx-sort');
  var chipBox = document.getElementById('tbx-chips');
  var emptyEl = document.getElementById('tbx-empty');
  var allRows = [].slice.call(document.querySelectorAll('tr.tbx-row'));
  var sysRows = allRows.filter(function (r) { return r.getAttribute('data-kind') !== 'outside'; });
  var outRows = allRows.filter(function (r) { return r.getAttribute('data-kind') === 'outside'; });
  var sections = [].slice.call(document.querySelectorAll('section.tbx-group'));
  var state = { group: 'all', sort: 'asc' };

  function readSort() {
    try {
      var v = localStorage.getItem('toolbox.sort');
      if (v === 'asc' || v === 'desc') return v;
    } catch (e) {}
    return 'asc';
  }
  function saveSort(v) { try { localStorage.setItem('toolbox.sort', v); } catch (e) {} }

  function escHtml(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function highlight(el, needle) {
    var raw = el.getAttribute('data-raw');
    if (raw === null) { raw = el.textContent; el.setAttribute('data-raw', raw); }
    if (!needle) {
      if (el.innerHTML !== escHtml(raw)) el.textContent = raw;
      return;
    }
    var low = raw.toLowerCase(), i = low.indexOf(needle), out = '', pos = 0;
    if (i < 0) { el.textContent = raw; return; }
    while (i >= 0) {
      out += escHtml(raw.slice(pos, i)) + '<mark>' + escHtml(raw.slice(i, i + needle.length)) + '</mark>';
      pos = i + needle.length;
      i = low.indexOf(needle, pos);
    }
    out += escHtml(raw.slice(pos));
    el.innerHTML = out;
  }

  function inScope(r) {
    var kind = r.getAttribute('data-kind');
    if (state.group === 'all') return true;
    if (state.group === 'outside') return kind === 'outside';
    if (state.group === 'workbench') return kind === 'extra';
    return kind === 'system' && r.getAttribute('data-group') === state.group;
  }

  function apply() {
    var needle = (q.value || '').trim().toLowerCase();
    var shown = 0, shownOut = 0;
    allRows.forEach(function (r) {
      var hit = !needle || (r.getAttribute('data-search') || '').indexOf(needle) >= 0;
      var vis = hit && inScope(r);
      r.classList.toggle('is-hidden', !vis);
      if (vis) {
        if (r.getAttribute('data-kind') === 'outside') shownOut++;
        else shown++;
      }
      var nameEl = r.querySelector('.tbx-name');
      if (nameEl) highlight(nameEl, vis ? needle : '');
    });
    if (countEl) countEl.textContent = 'найдено ' + shown + ' из ' + sysRows.length;
    if (outCountEl) outCountEl.textContent = 'найдено ' + shownOut + ' из ' + outRows.length;
    sections.forEach(function (sec) {
      var vis = 0;
      [].slice.call(sec.querySelectorAll('tr.tbx-row')).forEach(function (r) {
        if (!r.classList.contains('is-hidden')) vis++;
      });
      sec.classList.toggle('is-empty', vis === 0);
      var gc = sec.querySelector('.tbx-gcount');
      if (gc) gc.textContent = vis;
    });
    if (emptyEl) emptyEl.hidden = (shown + shownOut) > 0;
  }

  function sortRows() {
    var dir = state.sort === 'asc' ? 1 : -1;
    [].slice.call(document.querySelectorAll('table.tbx-table tbody')).forEach(function (tb) {
      var rs = [].slice.call(tb.querySelectorAll('tr.tbx-row'));
      rs.sort(function (a, b) {
        var x = a.getAttribute('data-sort') || '', y = b.getAttribute('data-sort') || '';
        return x.localeCompare(y, 'ru') * dir;
      });
      rs.forEach(function (r) { tb.appendChild(r); });
    });
    if (sortBtn) {
      sortBtn.setAttribute('aria-pressed', state.sort === 'desc' ? 'true' : 'false');
      sortBtn.textContent = 'Сортировка: ' + (state.sort === 'asc' ? 'А → Я ↑' : 'Я → А ↓');
    }
  }

  function legacyCopy(text) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.top = '-1000px';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    try { ta.setSelectionRange(0, ta.value.length); } catch (e) {}
    var ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    document.body.removeChild(ta);
    return ok;
  }

  function copyText(text) {
    return new Promise(function (resolve) {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { resolve(true); },
          function () { resolve(legacyCopy(text)); });
      } else {
        resolve(legacyCopy(text));
      }
    });
  }

  // Последний фолбэк: браузер запретил и clipboard, и execCommand —
  // показываем ссылку в поле с выделением, её копируют вручную (Ctrl+C).
  function manualCopy(url, btn) {
    var cell = btn.parentNode;
    var old = cell.querySelector('.tbx-manual');
    if (old) old.remove();
    var inp = document.createElement('input');
    inp.type = 'text';
    inp.className = 'tbx-manual';
    inp.value = url;
    inp.readOnly = true;
    inp.setAttribute('aria-label', 'Ссылка для ручного копирования');
    cell.appendChild(inp);
    inp.focus();
    try { inp.select(); } catch (e) {}
    return inp;
  }

  q.addEventListener('input', apply);
  q.addEventListener('search', apply);
  q.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { q.value = ''; apply(); }
  });

  if (chipBox) {
    chipBox.addEventListener('click', function (e) {
      var b = e.target && e.target.closest ? e.target.closest('.chip') : null;
      if (!b || !chipBox.contains(b)) return;
      state.group = b.getAttribute('data-group') || 'all';
      [].slice.call(chipBox.querySelectorAll('.chip')).forEach(function (c) {
        c.classList.toggle('on', c === b);
      });
      apply();
    });
  }

  if (sortBtn) {
    sortBtn.addEventListener('click', function () {
      state.sort = state.sort === 'asc' ? 'desc' : 'asc';
      saveSort(state.sort);
      sortRows();
    });
  }

  document.addEventListener('click', function (e) {
    var btn = e.target && e.target.closest ? e.target.closest('.tbx-copy') : null;
    if (!btn) return;
    var raw = btn.getAttribute('data-href') || '#analysis-systems';
    var url;
    try { url = new URL(raw, location.href).href; } catch (err) { url = raw; }
    var label = btn.querySelector('.tbx-copy-label');
    function say(t) { if (label) label.textContent = t; }
    btn.classList.remove('done');
    copyText(url).then(function (ok) {
      if (ok) {
        btn.classList.add('done');
        var stale = btn.parentNode.querySelector('.tbx-manual');
        if (stale) stale.remove();
        say('скопировано ✓');
        setTimeout(function () { say('копировать'); btn.classList.remove('done'); }, 1700);
      } else {
        say('Ctrl+C');
        btn.classList.add('fail');
        manualCopy(url, btn);
        setTimeout(function () { btn.classList.remove('fail'); }, 1700);
      }
    });
  });

  state.sort = readSort();
  sortRows();
  apply();
})();
</script>"""


def outside_block(doc, base, esc, icon_img, icons_ok):
    """Раздел «Вне Toolbox» и блок покрытия. Возвращает (html, метрики)."""
    modules = ansys_modules()
    systems = list(doc.get("systems", [])) + list(doc.get("extra_systems", []))
    in_toolbox = page_refs(systems)
    outside = [r for r in modules if r["id"] not in in_toolbox]
    total = len(modules)
    n_in = sum(1 for r in modules if r["id"] in in_toolbox)
    n_out = len(outside)

    rows = []
    for r in outside:
        page = f"modules/ansys/{r['id']}.html"
        s = {"title": r["title"], "icon": r["icon"], "page": page,
             "ru": "", "install_id": r["id"], "note": r["subtitle"],
             "source": r["group_title"]}
        rows.append(tbx_row(s, "outside", "outside", "outside-toolbox",
                            base, esc, icon_img, icons_ok))

    with_page = sum(1 for s in systems
                    if s.get("page") and os.path.exists(os.path.join(SITE, s["page"])))
    n_sys = len(systems)
    share = round(100 * n_in / total) if total else 0
    share_sys = round(100 * with_page / n_sys) if n_sys else 0
    n_extra = len(doc.get("extra_systems", []))

    html = f"""
<section class="tbx-group" data-group="outside" id="outside-toolbox">
 <h2>Вне Toolbox: отдельные продукты установки <span class="muted small">(<span class="tbx-gcount">{n_out}</span>)</span></h2>
 <p class="muted small">Эти продукты ставятся тем же инсталлятором ANSYS и имеют страницу в атласе,
 но плиткой в Toolbox Workbench не появляются: отдельного шаблона системы в Project Schematic у них нет.
 Список сверен с <span class="mono">data/ansys/*.json</span> минус страницы, на которые ссылается
 <span class="mono">data/toolbox.json</span> (поле <span class="mono">pages_without_system</span>).</p>
 <p class="small mono">страниц ANSYS всего: {total} · в Toolbox: {n_in} · вне Toolbox: {n_out} ·
  <span class="tbx-count" id="tbx-out-count">найдено {n_out} из {n_out}</span></p>
 <div class="table-wrap"><table class="tbx-table">
  <thead><tr><th scope="col" style="width:40px"><span class="visually-hidden">Иконка</span></th><th>Продукт</th><th>Статус</th><th>Ссылка</th></tr></thead>
  <tbody>
{chr(10).join(rows)}
  </tbody></table></div>
</section>

 <h2 id="coverage">Покрытие</h2>
 <div class="table-wrap"><table>
  <thead><tr><th>Что считаем</th><th>Число</th><th>Как считали</th></tr></thead>
  <tbody>
   <tr><td>Страниц ANSYS в атласе</td><td><b>{total}</b></td><td class="small muted">все модули из <span class="mono">data/ansys/*.json</span></td></tr>
   <tr><td>Из них в составе Toolbox</td><td><b>{n_in}</b> <span class="muted small">({share} %)</span></td><td class="small muted">на страницу ссылается хотя бы одна система из <span class="mono">data/toolbox.json</span></td></tr>
   <tr><td>Вне Toolbox</td><td><b>{n_out}</b></td><td class="small muted">отдельные продукты установки, раздел выше</td></tr>
   <tr><td>Систем установки в toolbox.json</td><td><b>{n_sys}</b></td><td class="small muted">{len(doc.get("systems", []))} систем + {n_extra} компонентов</td></tr>
   <tr><td>Систем установки со страницей</td><td><b>{with_page}</b> <span class="muted small">({share_sys} %)</span></td><td class="small muted">файл страницы собран в <span class="mono">site/</span></td></tr>
   <tr><td>Систем установки без страницы</td><td><b>{n_sys - with_page}</b></td><td class="small muted">пробелы покрытия, если появятся</td></tr>
  </tbody></table></div>
"""
    metrics = {"страниц_всего": total, "в_toolbox": n_in, "вне_toolbox": n_out,
               "систем": n_sys, "систем_со_страницей": with_page}
    return html, metrics


def toolbox_page(base, esc, icon_img, icons_ok, head, topbar, search_overlay, finish):
    path = os.path.join(DATA, "toolbox.json")
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    systems = doc.get("systems", [])
    extra = doc.get("extra_systems", [])
    groups = []
    for g in doc.get("groups", []):
        title = g["title"] if isinstance(g, dict) else g
        note = g.get("note", "") if isinstance(g, dict) else ""
        gid = g.get("id", "") if isinstance(g, dict) else ""
        groups.append({"title": title, "note": note,
                       "id": gid or _slug(title).split("-")[0]})

    sections = []
    total_pages = 0
    counts = {}
    for g in groups:
        slug = _slug(g["title"])
        rows = []
        for s in systems:
            if s.get("group") != g["title"]:
                continue
            if s.get("page") and os.path.exists(os.path.join(SITE, s["page"])):
                total_pages += 1
            rows.append(tbx_row(s, "system", g["id"], slug, base, esc, icon_img, icons_ok))
        counts[g["id"]] = len(rows)
        sections.append(f'<section class="tbx-group" data-group="{esc(g["id"])}" id="{esc(slug)}">'
                        f'<h2>{esc(g["title"])} <span class="muted small">('
                        f'<span class="tbx-gcount">{len(rows)}</span>)</span></h2>'
                        f'<p class="muted small">{esc(g["note"])}</p>'
                        f'<div class="table-wrap"><table class="tbx-table"><thead><tr>'
                        f'<th scope="col" style="width:40px"><span class="visually-hidden">Иконка</span></th><th>Система</th><th>Статус</th>'
                        f'<th>Ссылка</th></tr></thead>'
                        f'<tbody>{"".join(rows)}</tbody></table></div></section>')

    extra_rows = []
    for s in extra:
        if s.get("page") and os.path.exists(os.path.join(SITE, s["page"])):
            total_pages += 1
        extra_rows.append(tbx_row(s, "extra", "workbench", "workbench-components",
                                  base, esc, icon_img, icons_ok))
    counts["workbench"] = len(extra_rows)
    if extra_rows:
        sections.append(
            f'<section class="tbx-group" data-group="workbench" id="workbench-components">'
            f'<h2>Компоненты Workbench <span class="muted small">('
            f'<span class="tbx-gcount">{len(extra_rows)}</span>)</span></h2>'
            f'<p class="muted small">Компоненты, которые ставятся вместе с Workbench, но не входят '
            f'в манифесты шаблонов систем: отдельного шаблона в Toolbox у них нет, '
            f'хотя в Project Schematic они используются.</p>'
            f'<div class="table-wrap"><table class="tbx-table"><thead><tr>'
            f'<th scope="col" style="width:40px"><span class="visually-hidden">Иконка</span></th><th>Система</th><th>Статус</th>'
            f'<th>Ссылка</th></tr></thead>'
            f'<tbody>{"".join(extra_rows)}</tbody></table></div></section>')

    notes = "".join(f"<li>{esc(n)}</li>" for n in doc.get("notes", []))
    outside_html, metrics = outside_block(doc, base, esc, icon_img, icons_ok)
    n_total = len(systems) + len(extra)

    chips = [("all", f"Все ({n_total + metrics['вне_toolbox']})", True)]
    for g in groups:
        short = g["title"].replace(" Systems", "")
        chips.append((g["id"], f'{esc(short)} ({counts.get(g["id"], 0)})', False))
    chips.append(("workbench", f"Компоненты Workbench ({counts.get('workbench', 0)})", False))
    chips.append(("outside", f"Вне Toolbox ({metrics['вне_toolbox']})", False))
    chips_html = "".join(
        f'<button type="button" class="chip{" on" if on else ""}" data-group="{esc(gid)}">{label}</button>'
        for gid, label, on in chips)

    anchors = "".join(
        f'<a href="#{esc(_slug(g["title"]))}">{esc(g["title"])}</a>' for g in groups)
    anchors += '<a href="#workbench-components">Компоненты Workbench</a>'
    anchors += '<a href="#outside-toolbox">Вне Toolbox</a>'
    anchors += '<a href="#coverage">Покрытие</a>'

    page = f"""{head("Toolbox Workbench 2024 R1 — Атлас", base)}
{search_overlay(base)}
{topbar([("Атлас", "index.html"), ("Toolbox Workbench", "")], base)}
{CSS}
<div class="layout" style="grid-template-columns:1fr">
<main style="max-width:1100px;margin:0 auto">
 <h1>Toolbox Workbench 2024 R1</h1>
 <p class="lead">Состав собран из установки <span class="mono">{esc(doc.get("source", {}).get("ansys_root", ""))}</span>:
 манифесты шаблонов систем в <span class="mono">Addins/*/&#42;Templates.xml</span>, глобальные шаблоны сборок
 <span class="mono">Framework/bin/Win64/GlobalTemplates.xml</span>, языковые пакеты аддинов.
 Систем в списке {len(systems)}, компонентов Workbench {len(extra)}, со страницей в атласе {total_pages}.
 Продукты, которых нет в Toolbox, — <a href="#outside-toolbox">отдельным разделом ниже</a>.</p>
 <nav class="tbx-anchors" aria-label="Разделы страницы"><span>Разделы:</span>{anchors}</nav>
 <div class="tbx-bar">
  <div class="tbx-row1">
   <input id="tbx-q" type="search" placeholder="Поиск: название, описание, install id — «fluent», «сетка»" autocomplete="off" aria-label="Поиск по системам Toolbox">
   <span class="tbx-count" id="tbx-count">найдено {n_total} из {n_total}</span>
   <button type="button" class="tbx-btn" id="tbx-sort" aria-pressed="false">Сортировка: А → Я ↑</button>
  </div>
  <div class="chips" id="tbx-chips">{chips_html}</div>
 </div>
 <p id="tbx-empty" hidden>Ничего не найдено. Очистите поиск или выберите другой чип группы.</p>
 {''.join(sections)}
{outside_html}
 <h2>Что учтено и что нет</h2>
 <ul class="clean">{notes}</ul>
</main>
</div>
<script src="{base}assets/search.js"></script>
<script src="{base}assets/app.js"></script>
{JS}
</body></html>"""
    return finish(page)
