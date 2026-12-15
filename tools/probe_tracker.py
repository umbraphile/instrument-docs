"""C3: браузерная проба трекера изучения и закладок (localStorage).

Проверяет на живом Chrome (CDP, headless, свой профиль):
  * страница модуля: клик «Изучено» ставит aria-pressed="true", после
    перезагрузки состояние сохраняется;
  * страница продукта: [data-tk-count] содержит «1 из 80», .tk-fill шире нуля;
  * главная: [data-tk-progress="all"] показывает «1 из 145»;
  * закладка модуля появляется ссылкой в [data-tk-marks] на главной;
  * экспорт отдаёт Blob и ссылку atlas-progress.json;
  * импорт JSON сливает отметки и пишет «Импортировано: N отметок»;
  * сброс через window.confirm() => true чистит счётчики и хранилище;
  * ошибок JS на страницах нет.

До интеграции блоков трекера на страницах проба возвращает rc=2
и вердикт «нет элементов трекера». Иначе rc=0 при успехе, rc=1 при провале.

  "<venv>/Scripts/python.exe" tools/probe_tracker.py --base http://127.0.0.1:8099 \
      --out out/n1412/tracker
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

ERROR_HOOK = """
window.__tkErrors = [];
window.addEventListener("error", function (e) {
  window.__tkErrors.push("error: " + (e.message || String(e.error)));
});
window.addEventListener("unhandledrejection", function (e) {
  window.__tkErrors.push("rejection: " + String(e.reason));
});
(function () {
  var orig = console.error;
  console.error = function () {
    window.__tkErrors.push("console: " + Array.prototype.map.call(arguments, String).join(" "));
    return orig.apply(console, arguments);
  };
})();
"""

PRESENCE_JS = """(() => ({
  bar: !!document.querySelector('.tk-bar, [data-tk-module]'),
  done: !!document.querySelector('[data-tk-done]'),
  mark: !!document.querySelector('[data-tk-mark]'),
  progress: !!document.querySelector('[data-tk-progress]'),
  marks: !!document.querySelector('[data-tk-marks]'),
  script: !!document.querySelector('script[src*="tracker.js"]')
}))()"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/n1412/tracker")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    base = args.base.rstrip("/")
    module_url = base + "/modules/ansys/static-structural.html"
    product_url = base + "/products/ansys.html"
    index_url = base + "/index.html"

    ch = Chrome()
    res = {"проверки": {}, "ошибки_js": []}
    checks = res["проверки"]

    def ev(expr, default=None):
        try:
            return ch.eval(expr)
        except Exception as exc:  # noqa: BLE001
            res["ошибки_js"].append("eval: " + str(exc).split("\n")[0])
            return default

    def collect_errors(page):
        got = ev("Array.isArray(window.__tkErrors) ? window.__tkErrors : []", [])
        if isinstance(got, list):
            for item in got:
                res["ошибки_js"].append("%s: %s" % (page, item))

    try:
        ch.connect(index_url)
        ch.send("Page.addScriptToEvaluateOnNewDocument", source=ERROR_HOOK)

        # Наличие элементов трекера. До интеграции — rc=2.
        ch.nav(module_url, wait=0.5)
        module_presence = ev(PRESENCE_JS, {}) or {}
        res["элементы_модуля"] = module_presence
        if not (module_presence.get("bar") and module_presence.get("done")
                and module_presence.get("mark")):
            ch.nav(product_url, wait=0.4)
            product_presence = ev(PRESENCE_JS, {}) or {}
            ch.nav(index_url, wait=0.4)
            index_presence = ev(PRESENCE_JS, {}) or {}
            res["элементы_продукта"] = product_presence
            res["элементы_главной"] = index_presence
            summary = {"вердикт": "нет элементов трекера",
                       "вердикт_машина": "no_tracker", "rc": 2}
            payload = {"summary": summary, "res": res}
            with open(os.path.join(args.out, "probe.json"), "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=1)
            print(json.dumps(payload, ensure_ascii=False, indent=1))
            return 2

        # 1. Модуль: старт, клик «Изучено», сохранение после перезагрузки.
        ch.nav(module_url, wait=0.6)
        checks["aria_pressed_до_клика_false"] = (
            ev("document.querySelector('[data-tk-done]').getAttribute('aria-pressed')") == "false")
        ev("document.querySelector('[data-tk-done]').click()")
        checks["aria_pressed_после_клика_true"] = (
            ev("document.querySelector('[data-tk-done]').getAttribute('aria-pressed')") == "true")
        stored = ev("""(() => {
          try {
            const s = JSON.parse(localStorage.getItem('atlas-tracker-v1') || 'null');
            if (!s || !s.done) return null;
            return { key: Object.keys(s.done)[0] || null,
                     entry: s.done['ansys/static-structural'] || null };
          } catch (e) { return null; }
        })()""") or {}
        checks["запись_с_t_и_title"] = (
            stored.get("key") == "ansys/static-structural"
            and isinstance(stored.get("entry"), dict)
            and isinstance(stored.get("entry", {}).get("t"), (int, float))
            and bool(stored.get("entry", {}).get("title")))
        collect_errors("modules/ansys/static-structural.html")

        ch.nav(module_url, wait=0.6)
        checks["после_перезагрузки_true"] = (
            ev("document.querySelector('[data-tk-done]').getAttribute('aria-pressed')") == "true")
        collect_errors("modules/ansys/static-structural.html (reload)")

        # 2. Страница продукта: «1 из 80» и ширина полосы.
        ch.nav(product_url, wait=0.6)
        prod_count = ev("(document.querySelector('[data-tk-count]') || {}).textContent || ''") or ""
        prod_width = ev("""(() => {
          const f = document.querySelector('.tk-fill');
          if (!f) return -1;
          const style = parseFloat(f.style.width || '0');
          const rect = f.getBoundingClientRect().width;
          return Math.max(style, rect);
        })()""") or 0
        res["продукт_ansys"] = {"текст": prod_count, "ширина_tk_fill": prod_width}
        checks["продукт_1_из_80"] = "1 из 80" in prod_count
        checks["продукт_полоса_больше_0"] = isinstance(prod_width, (int, float)) and prod_width > 0
        collect_errors("products/ansys.html")

        # 3. Главная: общий итог «1 из 145».
        ch.nav(index_url, wait=0.6)
        all_text = ev("""(() => {
          const p = document.querySelector('[data-tk-progress="all"]');
          const c = p ? p.querySelector('[data-tk-count]') : null;
          return c ? c.textContent : '';
        })()""") or ""
        res["главная_итог"] = all_text
        checks["главная_1_из_145"] = "1 из 145" in all_text
        collect_errors("index.html")

        # 4. Закладка модуля и ссылка на главной.
        ch.nav(module_url, wait=0.5)
        ev("document.querySelector('[data-tk-mark]').click()")
        checks["закладка_aria_true"] = (
            ev("document.querySelector('[data-tk-mark]').getAttribute('aria-pressed')") == "true")
        ch.nav(index_url, wait=0.6)
        marks = ev("""(() => {
          const box = document.querySelector('[data-tk-marks]');
          if (!box) return { links: [], texts: [] };
          const as = Array.from(box.querySelectorAll('a'));
          return { links: as.map(a => a.getAttribute('href')),
                   texts: as.map(a => a.textContent) };
        })()""") or {"links": [], "texts": []}
        res["закладки_главная"] = marks
        checks["закладка_ссылка_на_модуль"] = any(
            (link or "").endswith("modules/ansys/static-structural.html")
            for link in marks.get("links", []))
        checks["закладка_текст_не_пуст"] = any(
            bool((text or "").strip()) for text in marks.get("texts", []))
        collect_errors("index.html (marks)")

        # 5. Экспорт: Blob и ссылка atlas-progress.json.
        export_info = ev("""(() => {
          window.__tkBlob = null;
          window.__tkDownload = null;
          const origCreate = URL.createObjectURL;
          URL.createObjectURL = function (blob) {
            window.__tkBlob = blob;
            return origCreate.call(URL, blob);
          };
          const origClick = HTMLAnchorElement.prototype.click;
          HTMLAnchorElement.prototype.click = function () {
            window.__tkDownload = this.getAttribute('download');
          };
          document.querySelector('[data-tk-export]').click();
          URL.createObjectURL = origCreate;
          HTMLAnchorElement.prototype.click = origClick;
          return { size: window.__tkBlob ? window.__tkBlob.size : -1,
                   download: window.__tkDownload };
        })()""") or {}
        res["экспорт"] = export_info
        checks["экспорт_blob_не_пуст"] = isinstance(export_info.get("size"), (int, float)) and export_info.get("size", 0) > 0
        checks["экспорт_имя_файла"] = export_info.get("download") == "atlas-progress.json"

        # 6. Импорт: слияние по ключам и сообщение.
        import_result = ev("""(async () => {
          const input = document.querySelector('[data-tk-file]');
          if (!input) return { ok: false, reason: 'нет поля файла' };
          const payload = { done: { 'kicad/pcbnew': { t: 1, title: 'PCBnew' } }, marks: {} };
          const file = new File([JSON.stringify(payload)], 'import.json', { type: 'application/json' });
          const dt = new DataTransfer();
          dt.items.add(file);
          input.files = dt.files;
          input.dispatchEvent(new Event('change', { bubbles: true }));
          for (let i = 0; i < 40; i++) {
            await new Promise(r => setTimeout(r, 50));
            const msg = (document.querySelector('[data-tk-msg]') || {}).textContent || '';
            if (msg.indexOf('Импортировано') === 0) {
              const all = document.querySelector('[data-tk-progress="all"] [data-tk-count]');
              return { ok: true, message: msg, all: all ? all.textContent : '' };
            }
          }
          return { ok: false, message: (document.querySelector('[data-tk-msg]') || {}).textContent || '' };
        })()""") or {}
        res["импорт"] = import_result
        checks["импорт_сообщение"] = import_result.get("message") == "Импортировано: 1 отметок"
        checks["импорт_слияние_2_из_145"] = "2 из 145" in (import_result.get("all") or "")

        # 7. Сброс через confirm и нулевые счётчики.
        ev("window.confirm = function () { return true; }")
        ev("document.querySelector('[data-tk-reset]').click()")
        after_reset = ev("""(() => ({
          all: (document.querySelector('[data-tk-progress="all"] [data-tk-count]') || {}).textContent || '',
          stored: localStorage.getItem('atlas-tracker-v1'),
          marksLinks: document.querySelectorAll('[data-tk-marks] a').length
        }))()""") or {}
        res["после_сброса"] = after_reset
        checks["сброс_итог_0_из_145"] = "0 из 145" in (after_reset.get("all") or "")
        checks["сброс_ключ_удалён"] = after_reset.get("stored") is None
        checks["сброс_закладки_пусты"] = after_reset.get("marksLinks") == 0
        collect_errors("index.html (reset)")

        ch.nav(product_url, wait=0.5)
        prod_after = ev("(document.querySelector('[data-tk-count]') || {}).textContent || ''") or ""
        res["продукт_после_сброса"] = prod_after
        checks["сброс_продукт_0_из_80"] = "0 из 80" in prod_after
        ch.nav(module_url, wait=0.5)
        checks["сброс_кнопки_false"] = ev("""(() => {
          const d = document.querySelector('[data-tk-done]');
          const m = document.querySelector('[data-tk-mark]');
          if (!d || !m) return false;
          return d.getAttribute('aria-pressed') === 'false'
            && m.getAttribute('aria-pressed') === 'false';
        })()""") is True
        collect_errors("modules/ansys/static-structural.html (after reset)")

    except Exception as exc:  # noqa: BLE001
        res["ошибки_js"].append("проба: " + str(exc).split("\n")[0])
    finally:
        try:
            ch.close()
        except Exception:  # noqa: BLE001
            pass

    ok = bool(checks) and all(bool(v) for v in checks.values()) and not res["ошибки_js"]
    res["числа"] = {
        "проверок": len(checks),
        "пройдено": sum(1 for v in checks.values() if v),
        "ошибок_js": len(res["ошибки_js"]),
    }
    summary = {"вердикт": "passed" if ok else "failed", "вердикт_машина": "passed" if ok else "failed",
               "rc": 0 if ok else 1, **res["числа"]}
    payload = {"summary": summary, "res": res}
    with open(os.path.join(args.out, "probe.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    print(json.dumps(payload, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
