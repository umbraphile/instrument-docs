"""C6: браузерная проба страницы «Связки инструментов» (transfers.html).

Проверки:
  1. страница_есть — GET /transfers.html вернул 200 и страница открылась;
  2. цепочек_не_меньше_5 — section.tr-chain >= 5;
  3. ссылок_модулей_не_меньше_1 — уникальных ссылок на modules/ >= 1;
  4. все_ссылки_200 — каждая ссылка отвечает 200 (HEAD, при неудаче GET);
  5. ноль_ошибок_js — window.__errs пуст;
  6. h1_связки_инструментов — h1 содержит «связки инструментов».

Если страницы нет (код не 200 или сеть недоступна) — Chrome не запускается,
возврат rc=2 и JSON {"вердикт":"страницы нет","код":2,"url":...} без трассировки.

  "<venv>/Scripts/python.exe" tools/probe_transfers.py --base http://127.0.0.1:8099 --out out/n1412/C6
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.request

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
from cdp_1207 import Chrome  # noqa: E402

JS = r"""(() => {
  const h1el = document.querySelector('h1');
  const h1 = h1el ? h1el.innerText.trim() : '';
  const chains = document.querySelectorAll('section.tr-chain').length;
  const modCards = document.querySelectorAll('a.tr-mod').length;
  const set = new Set();
  document.querySelectorAll('a.tr-mod').forEach(a => { const h = a.getAttribute('href'); if (h) set.add(h); });
  document.querySelectorAll('a[href*="modules/"]').forEach(a => { const h = a.getAttribute('href'); if (h) set.add(h); });
  const hrefs = Array.from(set);
  return (async () => {
    const res = [];
    for (const href of hrefs) {
      let status = 0;
      try {
        const r = await fetch(href, {method: 'HEAD'});
        status = r.status;
      } catch (e) { status = 0; }
      if (status !== 200) {
        try {
          const g = await fetch(href, {method: 'GET'});
          status = g.status;
        } catch (e) { status = 0; }
      }
      res.push({href: href, status: status, ok: status === 200});
    }
    const styles = document.querySelectorAll('style').length;
    return {
      h1: h1, chains: chains, modCards: modCards, links: hrefs.length,
      style: styles > 0, styles: styles,
      errs: (window.__errs || []).length,
      fetch: res
    };
  })();
})()"""


def _write(out_dir: str, doc: dict) -> None:
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "transfers.json"), "w", encoding="utf-8") as f:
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


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/n1412/C6")
    a = ap.parse_args()

    base = a.base.rstrip("/")
    url = base + "/transfers.html"
    out_dir = a.out if os.path.isabs(a.out) else os.path.join(ROOT, a.out)

    code = _get_code(url)
    if code != 200:
        doc = {"вердикт": "страницы нет", "код": 2, "url": url}
        _write(out_dir, doc)
        print(json.dumps(doc, ensure_ascii=False))
        return 2

    ch = Chrome()
    try:
        ch.connect(url)
        ch.eval(
            "window.__errs = []; "
            "window.addEventListener('error', e => window.__errs.push(String(e.message || e))); "
            "window.addEventListener('unhandledrejection', e => window.__errs.push(String(e.reason))); 1"
        )
        time.sleep(0.6)
        data = ch.eval(JS) or {}
    finally:
        ch.close()

    h1 = str(data.get("h1", ""))
    chains = int(data.get("chains", 0) or 0)
    links = int(data.get("links", 0) or 0)
    fetch = data.get("fetch") or []
    bad = [x for x in fetch if not x.get("ok")]
    errs = int(data.get("errs", 0) or 0)
    style = bool(data.get("style"))

    checks = [
        ("страница_есть", True),
        ("цепочек_не_меньше_5", chains >= 5),
        ("ссылок_модулей_не_меньше_1", links >= 1),
        ("все_ссылки_200", len(fetch) == links and len(bad) == 0),
        ("ноль_ошибок_js", errs == 0),
        ("h1_связки_инструментов", "связки инструментов" in h1.lower()),
    ]
    failed = [c for c, ok in checks if not ok]
    verdict = "passed" if not failed else "failed"
    out = {
        "summary": {
            "вердикт": verdict, "проверок": len(checks), "провалов": len(failed),
            "провалились": failed, "h1": h1, "цепочек": chains,
            "ссылок": links, "битых": len(bad), "ошибок_js": errs,
        },
        "проверки": [{"имя": c, "ok": ok} for c, ok in checks],
        "факты": {
            "h1": h1, "цепочек": chains, "ссылок": links, "битых": len(bad),
            "ошибок_js": errs, "style": style,
            "карточек_tr_mod": int(data.get("modCards", 0) or 0),
            "styles": int(data.get("styles", 0) or 0),
            "ссылки": fetch,
        },
    }
    _write(out_dir, out)
    print(json.dumps(out["summary"], ensure_ascii=False))
    return 0 if verdict == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
