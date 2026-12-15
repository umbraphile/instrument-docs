"""C7: браузерная проба страницы «Конспект по закладкам» (conspect.html).

Проверки по контракту W3 п.4:
  (1) чистый профиль -> /conspect.html: пустая заготовка («Пока нет закладок»,
      ссылка на index.html внутри #conspect-out), 0 ошибок JS;
  (2) закладки модулей static-structural (ansys) и eeschema (kicad) -> /conspect.html:
      2 секции .cp-mod, счётчик «В конспекте 2», в первой секции непустое
      «Назначение», «Когда нельзя», ссылка на модуль с href, отвечающим 200;
      заголовки секций совпадают с ATLAS_DATA[key].t / marks[key].title;
      скачивание HTML (Blob) — <!DOCTYPE html>, оба названия, нет внешних
      http-ссылок, download === 'atlas-konspekt.html'; печать вызывает window.print;
  (3) со страницы модуля ссылка [data-tk-conspect] ведёт на /conspect.html (200),
      доп. — с products/ansys.html и index.html;
  (4) суммарно 0 ошибок JS.

Если страницы нет (код не 200 или сеть недоступна) — Chrome не запускается,
возврат rc=2 и JSON {"вердикт":"страницы нет","код":2,"url":...}.

  "<venv>/Scripts/python.exe" tools/probe_conspect.py --base http://127.0.0.1:8099 --out out/n1412/C7
"""
from __future__ import annotations

import argparse
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.request

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
from cdp_1207 import Chrome  # noqa: E402

ERROR_HOOK = """
window.__errs = [];
window.addEventListener("error", function (e) {
  window.__errs.push("error: " + (e.message || String(e.error)));
});
window.addEventListener("unhandledrejection", function (e) {
  window.__errs.push("rejection: " + String(e.reason));
});
(function () {
  var orig = console.error;
  console.error = function () {
    window.__errs.push("console: " + Array.prototype.map.call(arguments, String).join(" "));
    return orig.apply(console, arguments);
  };
})();
"""

EMPTY_JS = r"""(() => {
  const out = document.getElementById('conspect-out');
  const text = out ? (out.textContent || '') : '';
  const links = out ? Array.from(out.querySelectorAll('a[href]')).map(a => a.getAttribute('href') || '') : [];
  return {
    found: !!out,
    text: text.trim(),
    empty_phrase: text.indexOf('Пока нет закладок') >= 0,
    links: links,
    link_index: links.some(h => h.split('?')[0].endsWith('index.html'))
  };
})()"""

CONSPECT_JS = r"""(async () => {
  const out = document.getElementById('conspect-out');
  const outText = out ? (out.textContent || '') : '';

  function findCounter() {
    const cands = [];
    document.querySelectorAll('body *').forEach(el => {
      const t = (el.textContent || '');
      if (t.indexOf('В конспекте') >= 0 && t.length < 200) {
        const hasChild = Array.from(el.children).some(c => (c.textContent || '').indexOf('В конспекте') >= 0);
        if (!hasChild) cands.push({
          text: t.trim(),
          id: el.id || '',
          cls: (typeof el.className === 'string' ? el.className : '')
        });
      }
    });
    if (cands.length) {
      cands.sort((a, b) => a.text.length - b.text.length);
      return Object.assign({found: true}, cands[0]);
    }
    return {found: false, text: '', id: '', cls: ''};
  }

  function textAfterLabel(text, label, stops) {
    const i = text.indexOf(label);
    if (i < 0) return '';
    let rest = text.slice(i + label.length).replace(/^[\s:—\-]+/, '');
    let cut = rest.length;
    for (const s of stops) {
      const j = rest.indexOf(s);
      if (j >= 0 && j < cut) cut = j;
    }
    return rest.slice(0, cut).trim();
  }

  const hrefRe = /modules\/([^\/]+)\/([^\/?#]+)\.html/;
  let marks = {};
  try {
    const st = JSON.parse(localStorage.getItem('atlas-tracker-v1') || 'null');
    if (st && st.marks && typeof st.marks === 'object') marks = st.marks;
  } catch (e) { marks = {}; }
  const atlas = (window.ATLAS_DATA && typeof window.ATLAS_DATA === 'object') ? window.ATLAS_DATA : {};

  function extract() {
    const secs = Array.from(document.querySelectorAll('.cp-mod'));
    const items = secs.map(sec => {
      const id = sec.getAttribute('id') || '';
      const h2 = sec.querySelector('h2');
      const heading = h2 ? (h2.textContent || '').trim() : '';
      const h2a = h2 ? h2.querySelector('a') : null;
      const headingLink = h2a ? (h2a.textContent || '').trim() : '';
      const hrefs = Array.from(sec.querySelectorAll('a[href]')).map(a => a.getAttribute('href') || '');
      let modHref = '';
      for (const h of hrefs) {
        if (hrefRe.test(h)) { modHref = h; break; }
      }
      if (!modHref && hrefs.length) modHref = hrefs[0];
      let key = null;
      const m = modHref ? modHref.match(hrefRe) : null;
      if (m) key = m[1] + '/' + m[2];
      else if (id.indexOf('cp-') === 0) {
        const rest = id.slice(3);
        const k = rest.indexOf('-');
        if (k > 0) key = rest.slice(0, k) + '/' + rest.slice(k + 1);
      }
      /* Ключ ATLAS_DATA — id модуля без префикса продукта, закладки — "product/id". */
      const atlasId = key ? key.slice(key.indexOf('/') + 1) : '';
      const atlasEntry = (atlasId && atlas[atlasId]) ? atlas[atlasId] : (key && atlas[key]) ? atlas[key] : null;
      const markEntry = (key && marks[key]) ? marks[key] : null;
      const text = (sec.textContent || '');
      return {
        id: id,
        key: key,
        heading: heading,
        headingLink: headingLink,
        modHref: modHref,
        hrefs: hrefs,
        text: text,
        atlasTitle: atlasEntry ? (atlasEntry.t || null) : null,
        markTitle: markEntry ? (markEntry.title || null) : null,
        hasAtlas: !!atlasEntry
      };
    });
    return {
      count: secs.length,
      items: items,
      counter: findCounter(),
      outText: outText,
      outFound: !!out,
      marksKeys: Object.keys(marks)
    };
  }

  let snap = extract();
  for (let i = 0; i < 30 && snap.count < 2; i++) {
    await new Promise(r => setTimeout(r, 100));
    snap = extract();
  }

  const first = snap.items[0] || null;
  const firstText = first ? first.text : '';
  const stops = ['Когда брать', 'Когда нельзя', 'Ограничения', 'Пример'];
  const purposeText = first ? textAfterLabel(firstText, 'Назначение', stops) : '';
  const firstHrefs = first ? first.hrefs : [];
  const moduleHref = firstHrefs.find(h => (h || '').split('?')[0].endsWith('modules/ansys/static-structural.html')) || '';
  let moduleStatus = 0;
  if (moduleHref) {
    try { const r = await fetch(moduleHref, {method: 'HEAD'}); moduleStatus = r.status; } catch (e) { moduleStatus = 0; }
    if (moduleStatus !== 200) {
      try { const g = await fetch(moduleHref, {method: 'GET'}); moduleStatus = g.status; } catch (e) { moduleStatus = 0; }
    }
  }

  return {
    count: snap.count,
    items: snap.items.map(it => ({
      id: it.id, key: it.key, heading: it.heading, headingLink: it.headingLink,
      modHref: it.modHref, hrefs: it.hrefs, atlasTitle: it.atlasTitle,
      markTitle: it.markTitle, hasAtlas: it.hasAtlas
    })),
    counter: snap.counter,
    outText: snap.outText,
    outFound: snap.outFound,
    marksKeys: snap.marksKeys,
    firstText: firstText,
    purposeText: purposeText,
    hasKogdaNelzya: firstText.indexOf('Когда нельзя') >= 0,
    moduleHref: moduleHref,
    moduleStatus: moduleStatus
  };
})()"""

DOWNLOAD_JS = r"""(async () => {
  window.__cpBlob = null;
  window.__cpDownload = null;
  const origCreate = URL.createObjectURL;
  URL.createObjectURL = function (blob) {
    window.__cpBlob = blob;
    return origCreate.call(URL, blob);
  };
  const origClick = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function () {
    window.__cpDownload = this.getAttribute('download');
  };
  const btn = document.getElementById('conspect-download');
  if (btn) btn.click();
  URL.createObjectURL = origCreate;
  HTMLAnchorElement.prototype.click = origClick;
  let text = '';
  if (window.__cpBlob && typeof window.__cpBlob.text === 'function') {
    text = await window.__cpBlob.text();
  }
  return {
    exists: !!btn,
    size: window.__cpBlob ? window.__cpBlob.size : -1,
    download: window.__cpDownload,
    text: text
  };
})()"""

PRINT_JS = r"""(() => {
  window.__printed = 0;
  window.print = function () { window.__printed = (window.__printed || 0) + 1; };
  const btn = document.getElementById('conspect-print');
  if (btn) btn.click();
  return { exists: !!btn, printed: window.__printed };
})()"""

TK_CONSPECT_JS = r"""(async () => {
  const a = document.querySelector('[data-tk-conspect]');
  if (!a) return { exists: false, href: null, abs: null, status: 0, page: location.href };
  const href = a.getAttribute('href') || '';
  let abs = null;
  try { abs = new URL(href, location.href).href; } catch (e) { abs = null; }
  let status = 0;
  if (abs) {
    try { const r = await fetch(abs, {method: 'HEAD'}); status = r.status; } catch (e) { status = 0; }
    if (status !== 200) {
      try { const g = await fetch(abs, {method: 'GET'}); status = g.status; } catch (e) { status = 0; }
    }
  }
  return { exists: true, href: href, abs: abs, status: status, page: location.href };
})()"""


def _write(out_dir: str, doc: dict) -> None:
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "conspect.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)


def _get_code(url: str) -> int:
    """Код HTTP без исключений: сеть/таймаут/HTTP-ошибка -> 0."""
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            return int(getattr(r, "status", r.getcode()) or 0)
    except urllib.error.HTTPError as e:
        try:
            return int(e.code)
        except Exception:
            return 0
    except (urllib.error.URLError, socket.timeout, TimeoutError, OSError, ValueError):
        return 0


CHECK_NAMES = [
    "пустой_конспект_заготовка",
    "пустой_конспект_ссылка_index",
    "пустой_конспект_0_ошибок",
    "секций_cp_mod_2",
    "счётчик_в_конспекте_2",
    "первая_секция_назначение",
    "первая_секция_когда_нельзя",
    "первая_секция_ссылка_модуль_200",
    "заголовки_секций_совпадают",
    "скачивание_doctype",
    "скачивание_названия_модулей",
    "скачивание_нет_внешних_ссылок",
    "скачивание_имя_файла",
    "печать_вызвана",
    "конспект_ссылка_с_модуля",
    "доп_конспект_ссылка_с_продукта",
    "доп_конспект_ссылка_с_главной",
    "ноль_ошибок_js",
]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/n1412/C7")
    a = ap.parse_args()

    base = a.base.rstrip("/")
    conspect_url = base + "/conspect.html"
    out_dir = a.out if os.path.isabs(a.out) else os.path.join(ROOT, a.out)

    code = _get_code(conspect_url)
    if code != 200:
        doc = {"вердикт": "страницы нет", "код": 2, "url": conspect_url}
        _write(out_dir, doc)
        print(json.dumps(doc, ensure_ascii=False))
        return 2

    checks = {name: False for name in CHECK_NAMES}
    ошибки_js: list[str] = []
    факты: dict = {}

    ch = Chrome()

    def ev(expr, default=None):
        try:
            return ch.eval(expr)
        except Exception as exc:  # noqa: BLE001
            ошибки_js.append("eval: " + str(exc).split("\n")[0])
            return default

    def collect_errors(page: str) -> int:
        got = ev("Array.isArray(window.__errs) ? window.__errs.slice() : []", [])
        n = 0
        if isinstance(got, list):
            for item in got:
                ошибки_js.append("%s: %s" % (page, item))
                n += 1
            if got:
                ev("window.__errs.length = 0; 1")
        return n

    try:
        ch.connect("about:blank")
        ch.send("Page.addScriptToEvaluateOnNewDocument", source=ERROR_HOOK)

        # (1) Чистый профиль -> /conspect.html
        ch.nav(conspect_url, wait=0.8)
        empty = ev(EMPTY_JS, {}) or {}
        факты["пустой_конспект"] = empty
        empty_errs = collect_errors("conspect.html (пусто)")
        checks["пустой_конспект_заготовка"] = bool(empty.get("empty_phrase"))
        checks["пустой_конспект_ссылка_index"] = bool(empty.get("link_index"))
        checks["пустой_конспект_0_ошибок"] = empty_errs == 0

        module_url = base + "/modules/ansys/static-structural.html"
        kicad_url = base + "/modules/kicad/eeschema.html"

        # (2) Ставим закладки на двух модулях.
        ch.nav(module_url, wait=0.6)
        mark1 = ev("""(() => {
          const b = document.querySelector('[data-tk-mark]');
          if (!b) return false;
          b.click();
          return true;
        })()""", False)
        collect_errors("modules/ansys/static-structural.html")

        ch.nav(kicad_url, wait=0.6)
        mark2 = ev("""(() => {
          const b = document.querySelector('[data-tk-mark]');
          if (!b) return false;
          b.click();
          return true;
        })()""", False)
        collect_errors("modules/kicad/eeschema.html")
        факты["клик_закладки"] = {"ansys": bool(mark1), "kicad": bool(mark2)}

        ch.nav(conspect_url, wait=0.8)
        data = ev(CONSPECT_JS, {}) or {}
        collect_errors("conspect.html (2 закладки)")

        items = data.get("items") or []
        факты["секций_cp_mod"] = int(data.get("count", 0) or 0)
        факты["заголовки_секций"] = [
            {"id": it.get("id"), "key": it.get("key"),
             "заголовок": it.get("heading"),
             "заголовок_ссылки": it.get("headingLink"),
             "atlas_t": it.get("atlasTitle"), "mark_title": it.get("markTitle"),
             "href": it.get("modHref")}
            for it in items
        ]
        факты["счётчик"] = data.get("counter") or {}
        факты["назначение_первой"] = str(data.get("purposeText", ""))[:200]
        факты["ссылка_модуля_первой"] = {
            "href": data.get("moduleHref"),
            "status": data.get("moduleStatus"),
        }

        checks["секций_cp_mod_2"] = int(data.get("count", 0) or 0) == 2

        counter = data.get("counter") or {}
        counter_text = str(counter.get("text", "") or "")
        if not counter.get("found"):
            out_text = str(data.get("outText", "") or "")
            checks["счётчик_в_конспекте_2"] = (
                "В конспекте" in out_text and re.search(r"(?<!\d)2(?!\d)", out_text) is not None)
        else:
            checks["счётчик_в_конспекте_2"] = (
                "В конспекте" in counter_text and re.search(r"(?<!\d)2(?!\d)", counter_text) is not None)

        purpose_text = str(data.get("purposeText", "") or "")
        checks["первая_секция_назначение"] = len(purpose_text) > 0
        checks["первая_секция_когда_нельзя"] = bool(data.get("hasKogdaNelzya"))
        checks["первая_секция_ссылка_модуль_200"] = (
            str(data.get("moduleHref", "") or "").split("?")[0].endswith(
                "modules/ansys/static-structural.html")
            and int(data.get("moduleStatus", 0) or 0) == 200)

        # Заголовки секций: равны ATLAS_DATA[key].t или marks[key].title.
        headers_ok = len(items) == 2
        headers_detail = []
        for it in items:
            heading = (it.get("heading") or "").strip()
            heading_link = (it.get("headingLink") or "").strip()
            atlas_t = (it.get("atlasTitle") or "").strip()
            mark_t = (it.get("markTitle") or "").strip()
            cands = [x for x in (atlas_t, mark_t) if x]
            ok = bool(heading) and any(heading == c or heading_link == c for c in cands)
            headers_detail.append({
                "key": it.get("key"), "заголовок": heading,
                "atlas_t": atlas_t, "mark_title": mark_t, "ok": ok
            })
            if not ok:
                headers_ok = False
        факты["проверка_заголовков"] = headers_detail
        checks["заголовки_секций_совпадают"] = headers_ok

        # Скачивание HTML.
        dl = ev(DOWNLOAD_JS, {}) or {}
        html_text = str(dl.get("text", "") or "")
        disk_text = html_text.replace('xmlns="http://www.w3.org/1999/xhtml"', "")
        disk_text = disk_text.replace("xmlns='http://www.w3.org/1999/xhtml'", "")
        ext_matches = re.findall(r"https?://[^\s\"'<>]+", disk_text)
        факты["скачивание"] = {
            "exists": bool(dl.get("exists")),
            "size": dl.get("size"),
            "download": dl.get("download"),
            "doctype": bool(re.search(r"<!doctype\s+html>", html_text, re.I)),
            "есть_static_structural": "Static Structural" in html_text,
            "есть_eeschema": "Eeschema" in html_text,
            "внешние_ссылки": ext_matches[:5],
            "внешних_ссылок": len(ext_matches),
        }
        checks["скачивание_doctype"] = bool(re.search(r"<!doctype\s+html>", html_text, re.I))
        checks["скачивание_названия_модулей"] = (
            "Static Structural" in html_text and "Eeschema" in html_text)
        checks["скачивание_нет_внешних_ссылок"] = len(ext_matches) == 0
        checks["скачивание_имя_файла"] = dl.get("download") == "atlas-konspekt.html"

        # Печать.
        pr = ev(PRINT_JS, {}) or {}
        факты["печать"] = pr
        checks["печать_вызвана"] = bool(pr.get("exists")) and int(pr.get("printed", 0) or 0) == 1
        collect_errors("conspect.html (скачивание/печать)")

        # (3) Ссылка [data-tk-conspect] со страницы модуля и доп. страниц.
        def check_tk_link(url: str, page_label: str):
            ch.nav(url, wait=0.6)
            info = ev(TK_CONSPECT_JS, {}) or {}
            collect_errors(page_label)
            abs_url = str(info.get("abs") or "").split("?")[0]
            ok = (bool(info.get("exists")) and abs_url.endswith("/conspect.html")
                  and int(info.get("status", 0) or 0) == 200)
            return info, ok

        mod_info, mod_ok = check_tk_link(module_url, "modules/ansys/static-structural.html")
        факты["ссылка_конспекта_с_модуля"] = mod_info
        checks["конспект_ссылка_с_модуля"] = mod_ok

        prod_info, prod_ok = check_tk_link(base + "/products/ansys.html", "products/ansys.html")
        факты["ссылка_конспекта_с_продукта"] = prod_info
        checks["доп_конспект_ссылка_с_продукта"] = prod_ok

        idx_info, idx_ok = check_tk_link(base + "/index.html", "index.html")
        факты["ссылка_конспекта_с_главной"] = idx_info
        checks["доп_конспект_ссылка_с_главной"] = idx_ok

    except Exception as exc:  # noqa: BLE001
        ошибки_js.append("проба: " + str(exc).split("\n")[0])
    finally:
        try:
            ch.close()
        except Exception:  # noqa: BLE001
            pass

    checks["ноль_ошибок_js"] = len(ошибки_js) == 0

    failed = [name for name in CHECK_NAMES if not checks.get(name)]
    ok = len(failed) == 0 and len(ошибки_js) == 0
    rc = 0 if ok else 1
    verdict = "passed" if ok else "failed"
    summary = {
        "вердикт": verdict,
        "вердикт_машина": verdict,
        "проверок": len(CHECK_NAMES),
        "пройдено": len(CHECK_NAMES) - len(failed),
        "провалились": failed,
        "rc": rc,
    }
    out = {
        "summary": summary,
        "проверки": [{"имя": name, "ok": bool(checks.get(name))} for name in CHECK_NAMES],
        "факты": факты,
        "ошибки_js": ошибки_js,
    }
    _write(out_dir, out)
    print(json.dumps(summary, ensure_ascii=False))
    return rc


if __name__ == "__main__":
    sys.exit(main())
