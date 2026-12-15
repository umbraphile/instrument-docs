"""Страница-каталог иконок: сетка плиток, фильтр, группы и диалог 128x128.

Генерируется build_site.py; здесь — сбор списка и разметка.
Стили страницы живут в собственном <style> (app.css только даёт переменные).
"""
import os
import re


def esc(s):
    import html
    return html.escape(str(s), quote=True)


def basename(name):
    return os.path.basename(str(name).replace("\\", "/"))


# Хвост размера: 16x16, 128x32, _12x12 и т.п.
_SIZE_TAIL = re.compile(r"[_\-\s]?\d{1,4}x\d{1,4}$", re.I)
# Суффикс одного размера через подчёркивание: add_board_48.
_SIZE_SUFFIX = re.compile(r"[_\-\s](?:16|24|32|48|64)$")


def label(name):
    """Читаемая подпись: без папки, размера и служебных префиксов.

    'icepak/ansys_mesh16x16.gif' -> 'mesh'
    Путь к файлу и полное имя остаются в разметке (data-full, data-n).
    """
    stem = os.path.splitext(basename(name))[0]
    stem = re.sub(r"^(?:ansys|icon)_", "", stem, flags=re.I)
    # Размер в середине имени: icon_cs_mesh_48x48_3 -> cs_mesh_3.
    stem = re.sub(r"[_\-\s]\d{1,4}x\d{1,4}(?=[_\-\s]|$)", "", stem, flags=re.I)
    stem = _SIZE_TAIL.sub("", stem)
    stem = _SIZE_SUFFIX.sub("", stem)
    stem = stem.replace("_", " ")
    stem = re.sub(r"\s+", " ", stem).strip()
    return stem or os.path.splitext(basename(name))[0]


def collect(product, icon_root):
    files = []
    root = os.path.join(icon_root, product)
    for dirpath, _dirs, names in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root).replace("\\", "/")
        for n in names:
            if not n.lower().endswith((".png", ".bmp", ".gif", ".svg")):
                continue
            if product == "kicad" and ("_dark_" in n or not n.endswith("_48.png")):
                continue
            if product == "ansys" and re.search(r"_(16|24|32|64)x\1", n):
                continue
            if product == "ansys" and ("dark" in rel_dir or "_dark_" in n):
                continue
            if product == "knime" and n.endswith(".svg"):
                pass
            rel = n if rel_dir == "." else f"{rel_dir}/{n}"
            files.append(rel)
    if product == "knime":
        files = [f for f in files if f.endswith((".png", ".svg"))]
    return sorted(files, key=lambda x: x.lower())


# Папки установки -> человекочитаемое имя группы.
_FOLDER_TITLES = {
    "icepak": "Icepak",
    "mechapdl": "Mechanical APDL",
    "fluent": "Fluent",
}
# Префикс имени файла -> группа (только ANSYS, где имена осмысленные).
_PREFIX_TITLES = {
    "icon": "icon — панели Mechanical",
    "cad": "cad — CAD-интерфейсы",
    "mechanical": "mechanical — прочее",
}
_OTHER_TITLE = "прочее"


def group_of(rel, product):
    """Ключ и человекочитаемое имя группы для файла."""
    if "/" in rel:
        folder = rel.split("/")[0].lower()
        return "dir:" + folder, _FOLDER_TITLES.get(folder, folder.capitalize())
    if product == "ansys" and "_" in basename(rel):
        pref = basename(rel).split("_")[0].lower()
        return "pref:" + pref, _PREFIX_TITLES.get(pref, pref + " — прочее")
    return "other", _OTHER_TITLE


def where_in_program(rel):
    """Строка «где в программе» — по фактическому пути установки."""
    folder = rel.split("/")[0].lower() if "/" in rel else ""
    low = basename(rel).lower()
    if folder == "icepak":
        return "Icepak: окно программы, панели и меню"
    if folder == "mechapdl":
        return "Mechanical APDL: меню и панели"
    if folder == "fluent":
        return "Fluent"
    if low.startswith("cad_"):
        return "Workbench: интерфейсы CAD"
    if low.startswith("icon_"):
        return "Workbench/Mechanical: панель инструментов"
    return "Workbench: каталог иконок установки"


_STYLE = """
.icon-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(84px,1fr));gap:6px;margin-top:10px}
.ic{margin:0;padding:8px 5px 6px;background:var(--panel,#161b24);border:1px solid var(--line-soft,#2a3140);border-radius:8px;text-align:center;cursor:pointer;content-visibility:auto;contain-intrinsic-size:74px}
.ic:hover,.ic:focus-visible{border-color:var(--accent,#59a5ff);outline:none}
.ic:focus-visible{box-shadow:0 0 0 2px rgba(89,165,255,.55)}
.ic img{width:28px;height:28px;object-fit:contain;margin:0 auto 4px;image-rendering:auto;display:block}
.ic figcaption{font-size:10px;color:var(--dim,#98a2b3);word-break:normal;overflow-wrap:anywhere;line-height:1.2;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:2.4em}
.ic-chips{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 4px}
.ic-chip{font:inherit;font-size:12px;line-height:1;padding:7px 10px;border-radius:999px;border:1px solid var(--line,#333b4a);background:var(--panel,#161b24);color:var(--text,#e6e9ef);cursor:pointer}
.ic-chip:hover{border-color:var(--accent,#59a5ff)}
.ic-chip[aria-pressed="true"]{background:var(--accent,#59a5ff);border-color:var(--accent,#59a5ff);color:#07101c}
.ic-chip-n{opacity:.65;margin-left:4px;font-variant-numeric:tabular-nums}
.ic-more{display:block;margin:14px auto 26px;font:inherit;font-size:13px;padding:9px 18px;border-radius:9px;border:1px solid var(--line,#333b4a);background:var(--panel2,#1d2430);color:var(--text,#e6e9ef);cursor:pointer}
.ic-more:hover{border-color:var(--accent,#59a5ff)}
.ic-more[hidden]{display:none}
dialog#ic-dialog{padding:0;border:1px solid var(--line,#333b4a);border-radius:14px;background:var(--panel,#161b24);color:var(--text,#e6e9ef);max-width:min(420px,92vw);width:420px}
dialog#ic-dialog::backdrop{background:rgba(4,7,12,.68)}
dialog#ic-dialog.ic-fallback{display:block;position:fixed;top:50%;left:50%;transform:translate(-50%,-50%);z-index:1000;box-shadow:0 24px 60px rgba(0,0,0,.6)}
.ic-dlg-card{display:flex;flex-direction:column;gap:8px;padding:18px}
.ic-dlg-img{width:128px;height:128px;display:flex;align-items:center;justify-content:center;margin:0 auto 2px;background:#0d1117;border:1px solid var(--line-soft,#2a3140);border-radius:10px;overflow:hidden}
.ic-dlg-img img{width:128px;height:128px;object-fit:contain;image-rendering:pixelated;display:block}
.ic-dlg-card h2{font-size:16px;margin:0;text-align:center;line-height:1.3}
.ic-dlg-row{margin:0;font-size:13px;line-height:1.4;color:var(--text,#e6e9ef)}
.ic-dlg-k{display:block;font-size:10.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--dim,#98a2b3);margin-bottom:2px}
.ic-dlg-file code{font-size:12px;word-break:break-all}
.ic-dlg-close{font:inherit;font-size:13px;padding:9px 12px;border-radius:8px;border:1px solid var(--line,#333b4a);background:var(--panel2,#1d2430);color:var(--text,#e6e9ef);cursor:pointer;margin-top:4px}
.ic-dlg-close:hover{border-color:var(--accent,#59a5ff)}
@media (max-width:640px){.icon-grid{grid-template-columns:repeat(auto-fill,minmax(80px,1fr))}}
"""

_SCRIPT = """
(function () {
  var grid = document.getElementById('icon-grid');
  if (!grid) return;
  var box = document.getElementById('ic-search');
  var cnt = document.getElementById('ic-count');
  var more = document.getElementById('ic-more');
  var dlg = document.getElementById('ic-dialog');
  var dImg = document.getElementById('ic-dialog-img');
  var dName = document.getElementById('ic-dialog-name');
  var dWhere = document.getElementById('ic-dialog-where');
  var dFile = document.getElementById('ic-dialog-file');
  var closeBtn = document.getElementById('ic-dialog-close');
  var dataEl = document.getElementById('ic-data');
  var recs = [];
  try { recs = JSON.parse(dataEl.textContent) || []; } catch (e) { recs = []; }
  var chips = Array.prototype.slice.call(document.querySelectorAll('.ic-chip'));
  var activeGroup = 'all';
  var lastFig = null;
  var BATCH = 240;
  var shown = BATCH;

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  }

  function figure(r) {
    /* r = [src, подпись, где, файл, группа] */
    var n = (r[3] + ' ' + r[1]).toLowerCase();
    return '<figure class="ic" data-n="' + esc(n) + '" data-g="' + esc(r[4]) + '" ' +
      'data-full="' + esc(r[3]) + '" data-cap="' + esc(r[1]) + '" data-src="' + esc(r[0]) + '" ' +
      'data-where="' + esc(r[2]) + '" tabindex="0" role="button" ' +
      'aria-label="' + esc(r[1]) + ' — открыть крупно" ' +
      'title="' + esc(r[3]) + ' — ' + esc(r[1]) + '">' +
      '<img src="' + esc(r[0]) + '" width="32" height="32" loading="lazy" decoding="async" alt="">' +
      '<figcaption>' + esc(r[1]) + '</figcaption></figure>';
  }

  function filtered() {
    var q = box ? box.value.toLowerCase().trim() : '';
    return recs.filter(function (r) {
      if (activeGroup !== 'all' && r[4] !== activeGroup) return false;
      if (!q) return true;
      return (r[3] + ' ' + r[1]).toLowerCase().indexOf(q) >= 0;
    });
  }

  function apply(reset) {
    var list = filtered();
    var slice = list.slice(0, shown);
    var html = slice.map(figure).join('');
    if (reset) grid.innerHTML = html;
    else grid.insertAdjacentHTML('beforeend', html);
    if (cnt) cnt.textContent = 'Показано ' + slice.length + ' из ' + list.length +
      (list.length !== recs.length ? ' · всего ' + recs.length : '');
    if (more) {
      more.hidden = slice.length >= list.length;
      more.textContent = 'Показать ещё ' + Math.min(BATCH, list.length - slice.length);
    }
  }

  function reset() { shown = BATCH; apply(true); }

  /* Один обработчик на сетку: плитки пересоздаются, отдельные слушатели
     на каждой висели бы на мусоре. */
  grid.addEventListener('click', function (ev) {
    var fig = ev.target.closest ? ev.target.closest('figure.ic') : null;
    if (fig) openCard(fig);
  });
  grid.addEventListener('keydown', function (ev) {
    if (ev.key !== 'Enter' && ev.key !== ' ' && ev.key !== 'Spacebar') return;
    var fig = ev.target.closest ? ev.target.closest('figure.ic') : null;
    if (!fig) return;
    ev.preventDefault();
    openCard(fig);
  });

  function focusBack() {
    if (lastFig && lastFig.isConnected && typeof lastFig.focus === 'function') {
      try { lastFig.focus(); } catch (e) {}
    }
  }

  function openCard(fig) {
    if (!fig) return;
    lastFig = fig;
    if (dImg) dImg.setAttribute('src', fig.getAttribute('data-src') || '');
    if (dName) dName.textContent = fig.getAttribute('data-cap') || '';
    if (dWhere) dWhere.textContent = fig.getAttribute('data-where') || '';
    if (dFile) dFile.textContent = fig.getAttribute('data-full') || '';
    if (!dlg) return;
    try {
      if (typeof dlg.showModal === 'function') dlg.showModal();
      else {
        dlg.setAttribute('class', 'ic-fallback');
        dlg.setAttribute('open', '');
      }
    } catch (e) {
      try {
        dlg.setAttribute('class', 'ic-fallback');
        dlg.setAttribute('open', '');
      } catch (e2) {}
    }
  }

  function closeCard() {
    if (!dlg) return;
    try {
      if (typeof dlg.close === 'function' && dlg.open) dlg.close();
      else dlg.removeAttribute('open');
    } catch (e) {
      try { dlg.removeAttribute('open'); } catch (e2) {}
    }
    focusBack();
  }

  if (closeBtn) closeBtn.addEventListener('click', closeCard);
  if (dlg) {
    dlg.addEventListener('click', function (ev) {
      if (ev.target === dlg) closeCard();
    });
    dlg.addEventListener('close', focusBack);
  }
  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape' && dlg && dlg.hasAttribute('open')) closeCard();
  });

  if (box) box.addEventListener('input', reset);

  chips.forEach(function (chip) {
    chip.addEventListener('click', function () {
      activeGroup = chip.getAttribute('data-g') || 'all';
      chips.forEach(function (c) {
        c.setAttribute('aria-pressed', c === chip ? 'true' : 'false');
      });
      reset();
    });
  });

  if (more) more.addEventListener('click', function () {
    shown += BATCH;
    apply(false);
  });
})();
"""


def _figure(rec):
    """Плитка по записи [src, подпись, где, файл, группа]. Тот же вид даёт JS."""
    src, cap, where, full, key = rec
    n = (full + " " + cap).lower()
    return (
        f'<figure class="ic" data-n="{esc(n)}" data-g="{esc(key)}" '
        f'data-full="{esc(full)}" data-cap="{esc(cap)}" data-src="{esc(src)}" '
        f'data-where="{esc(where)}" tabindex="0" role="button" '
        f'aria-label="{esc(cap)} — открыть крупно" '
        f'title="{esc(full)} — {esc(cap)}">'
        f'<img src="{esc(src)}" width="32" height="32" loading="lazy" decoding="async" alt="">'
        f'<figcaption>{esc(cap)}</figcaption></figure>'
    )


def page(product, title, files, base, labels=None):
    labels = labels or {}
    import json

    def ru(name):
        base_name = basename(name)
        if base_name in labels:
            return labels[base_name]
        alt = re.sub(r"_\d+x\d+", "_48x48", base_name)
        return labels.get(alt)

    # Группы: путь установки или префикс имени.
    grouped = {}
    for f in files:
        key, gtitle = group_of(f, product)
        entry = grouped.setdefault(key, {"title": gtitle, "n": 0})
        entry["n"] += 1

    order = sorted(grouped.items(), key=lambda kv: (-kv[1]["n"], kv[1]["title"].lower()))

    # 2156 плиток в разметке давали 1,3 МБ и 20 тыс. пикселей прокрутки.
    # В HTML — первые BATCH, остальные дорисовывает скрипт из компактного JSON.
    records = []
    for f in files:
        key, _gtitle = group_of(f, product)
        full = f"{product}/{f}"
        records.append([f"{base}assets/icons/{full}", ru(f) or label(f),
                        where_in_program(f), f, key])
    batch = 240
    items = "".join(_figure(r) for r in records[:batch])
    payload = json.dumps(records, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    chip_html = ""
    if len(grouped) > 1:
        chips = [f'<button type="button" class="ic-chip" data-g="all" aria-pressed="true">'
                 f'все<span class="ic-chip-n">{len(files)}</span></button>']
        for key, info in order:
            chips.append(
                f'<button type="button" class="ic-chip" data-g="{esc(key)}" aria-pressed="false">'
                f'{esc(info["title"])}<span class="ic-chip-n">{info["n"]}</span></button>'
            )
        chip_html = ('<div class="ic-chips" role="group" aria-label="Группы иконок">'
                     + "".join(chips) + "</div>")

    total = len(files)
    return f"""<!doctype html>
<html lang="ru" data-theme="dark">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Иконки {esc(title)}</title>
<meta name="description" content="Каталог иконок {esc(title)} из установленной версии: читаемое имя и место в программе. {total} иконок в атласе инструментов.">
<link rel="stylesheet" href="{base}assets/app.css">
<link rel="icon" href="{base}assets/favicon.svg" type="image/svg+xml">
<meta name="theme-color" content="#12151c">
<meta property="og:title" content="Иконки {esc(title)}">
<meta property="og:description" content="Каталог иконок {esc(title)} из установленной версии: читаемое имя и место в программе. {total} иконок в атласе инструментов.">
<style>{_STYLE}</style></head>
<body data-base="{base}">
<header class="topbar">
 <a class="brand" href="{base}index.html"><span class="brand-mark"></span>Атлас инструментов</a>
 <nav class="crumbs"><a href="{base}index.html">Атлас</a> / <a href="{base}products/{product}.html">{esc(title)}</a> / <span>Иконки</span></nav>
 <div class="top-actions"><span class="badge">{total} шт.</span></div>
</header>
<main style="max-width:1200px">
 <h1>Иконки {esc(title)}</h1>
 <p class="muted">Извлечены из установленной программы. Подпись — читаемое имя команды; нажмите на плитку, чтобы увидеть иконку 128×128, место в программе и исходный файл.</p>
 <input id="ic-search" type="search" placeholder="Фильтр: mesh, track, csv..." style="width:100%;padding:10px 12px;border-radius:8px;border:1px solid var(--line);background:var(--panel);color:var(--text);font:inherit;margin:12px 0 6px">
 <div class="small muted" id="ic-count">Показано {min(batch, total)} из {total}</div>
 {chip_html}
 <div class="icon-grid" id="icon-grid">{items}</div>
 <button type="button" class="ic-more" id="ic-more"{' hidden' if total <= batch else ''}>Показать ещё {batch}</button>
</main>
<dialog id="ic-dialog" aria-labelledby="ic-dialog-name">
 <div class="ic-dlg-card">
  <div class="ic-dlg-img"><img id="ic-dialog-img" loading="lazy" src="data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7" width="128" height="128" alt=""></div>
  <h2 id="ic-dialog-name"></h2>
  <p class="ic-dlg-row"><span class="ic-dlg-k">Где в программе</span><span id="ic-dialog-where"></span></p>
  <p class="ic-dlg-row"><span class="ic-dlg-k">Исходный файл</span><code id="ic-dialog-file"></code></p>
  <button type="button" class="ic-dlg-close" id="ic-dialog-close">Закрыть</button>
 </div>
</dialog>
<script type="application/json" id="ic-data">{payload}</script>
<script>{_SCRIPT}</script>
</body></html>"""
