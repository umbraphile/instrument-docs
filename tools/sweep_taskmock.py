"""Сплошная браузерная проба блока .tm на всех 145 страницах модулей.

Прогоняет в headless Chrome:
  1. JS-ошибки страницы (window.onerror, unhandledrejection, console.error);
  2. клик по каждому шагу: активная вкладка совпадает с data-tab шага,
     у шага с control находится видимая цель [data-control];
  3. клик по первой кнопке ленты меняет строку состояния (мёртвых кнопок 0);
  4. ширина 375: document.documentElement.scrollWidth.

Запуск: python tools/sweep_taskmock.py [--limit N]
Выход: out/night1207b/f1/sweep.json
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import socket
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
OUT = os.path.join(ROOT, "out", "night1207b", "f1")
sys.path.insert(0, os.path.join(ROOT, "tools"))
from cdp_1207 import Chrome  # noqa: E402

HOOK = r"""
window.__TM_ERRORS = [];
window.addEventListener('error', function (e) {
  window.__TM_ERRORS.push('error: ' + (e.message || '') + ' @' + (e.filename || '') + ':' + (e.lineno || 0));
});
window.addEventListener('unhandledrejection', function (e) {
  window.__TM_ERRORS.push('rejection: ' + String(e.reason));
});
(function () {
  var ce = console.error;
  console.error = function () {
    window.__TM_ERRORS.push('console.error: ' + Array.prototype.map.call(arguments, String).join(' '));
    return ce.apply(console, arguments);
  };
})();
"""

PAGE_JS = r"""
(() => {
  const sec = document.querySelector('[data-tm]');
  if (!sec) return {tm: false};
  const steps = [...sec.querySelectorAll('.tm-step')];
  const tabs = [...sec.querySelectorAll('.tm-tab')];
  let tabMiss = 0, ctrlMiss = 0, ctrlChecked = 0;
  const missDetail = [];
  for (const s of steps) {
    s.click();
    const tab = s.dataset.tab;
    if (tab) {
      const act = sec.querySelector('.tm-tab.active');
      if (!act || act.dataset.tab !== tab) { tabMiss++; missDetail.push('tab:' + tab); }
    }
    if (s.dataset.control) {
      ctrlChecked++;
      const pane = sec.querySelector('.tm-pane.active');
      const needle = s.dataset.control;
      const el = pane ? [...pane.querySelectorAll('[data-control]')].find(x => x.dataset.control === needle) : null;
      if (!el) { ctrlMiss++; missDetail.push('ctrl:' + needle); }
      else if (!el.classList.contains('tm-target')) { ctrlMiss++; missDetail.push('mark:' + needle); }
    }
  }
  if (steps[0]) steps[0].click();
  const status = sec.querySelector('[data-status]');
  const before = status ? status.textContent : '';
  const cmd = sec.querySelector('.tm-cmd');
  let dead = 1;
  if (cmd) { cmd.click(); dead = (status && status.textContent !== before) ? 0 : 1; }
  const panel = sec.querySelector('.tm-panel.active');
  const graph = sec.querySelector('[data-graph]');
  let graphOk = null;
  if (graph) {
    const field = graph.dataset.markerField;
    const input = panel ? panel.querySelector('[data-field="' + field + '"]') : null;
    const line = graph.querySelector('.tm-marker line');
    if (input && line) {
      const x1 = line.getAttribute('x1');
      input.value = String(Number(input.value) + 3);
      input.dispatchEvent(new Event('input', {bubbles: true}));
      graphOk = line.getAttribute('x1') !== x1;
      input.value = String(Number(input.value) - 3);
      input.dispatchEvent(new Event('input', {bubbles: true}));
    }
  }
  const errs = window.__TM_ERRORS || [];
  const benign = errs.filter(e => e.indexOf('ResizeObserver loop') >= 0);
  const real = errs.filter(e => e.indexOf('ResizeObserver loop') < 0);
  return {tm: true, tabs: tabs.length, steps: steps.length, tabMiss, ctrlMiss, ctrlChecked,
          dead, jsErrors: real.slice(0, 5), jsCount: real.length,
          resizeWarnings: benign.length, graphOk,
          detail: missDetail.slice(0, 5)};
})()
"""

WIDTH_JS = r"""
(() => {
  const doc = document.documentElement;
  const widest = [...document.querySelectorAll('body *')].reduce((acc, el) => {
    const cs = getComputedStyle(el);
    if (cs.position === 'fixed' || cs.display === 'none') return acc;
    const r = el.getBoundingClientRect();
    return Math.max(acc, r.right);
  }, 0);
  return {scrollWidth: doc.scrollWidth, clientWidth: doc.clientWidth,
          widestRight: Math.round(widest),
          tm: !!document.querySelector('[data-tm]')};
})()
"""


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def serve(directory):
    port = free_port()
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass
    handler = functools.partial(Quiet, directory=directory)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, f"http://127.0.0.1:{port}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    pages = sorted(os.path.relpath(p, SITE).replace("\\", "/")
                   for p in __import__("glob").glob(os.path.join(SITE, "modules", "*", "*.html")))
    if args.limit:
        pages = pages[:args.limit]
    httpd, base = serve(SITE)
    chrome = Chrome(width=1280, height=900)
    rows = []
    try:
        chrome.connect("about:blank")
        chrome.send("Page.addScriptToEvaluateOnNewDocument", source=HOOK)
        for i, rel in enumerate(pages, 1):
            chrome.nav(f"{base}/{rel}", wait=0.05)
            try:
                data = chrome.eval(PAGE_JS)
            except Exception as exc:
                data = {"tm": False, "error": str(exc)}
            data["page"] = rel
            rows.append(data)
            if i % 20 == 0:
                print(f"... {i}/{len(pages)}", flush=True)
        # 375 px — только чтение ширины, без кликов
        chrome.metrics(375, 800)
        for row in rows:
            chrome.nav(f"{base}/{row['page']}", wait=0.05)
            try:
                row["w375"] = chrome.eval(WIDTH_JS)
            except Exception as exc:
                row["w375"] = {"error": str(exc)}
    finally:
        chrome.close()
        httpd.shutdown()

    bad = [r for r in rows if not r.get("tm") or r.get("tabMiss") or r.get("ctrlMiss")
           or r.get("jsCount") or r.get("dead") or
           (r.get("w375") or {}).get("scrollWidth", 9999) > 375]
    summary = {
        "pages": len(rows),
        "ok": len(rows) - len(bad),
        "bad": [r["page"] for r in bad],
        "steps_clicked": sum(r.get("steps", 0) for r in rows),
        "steps_with_control": sum(r.get("ctrlChecked", 0) for r in rows),
        "tab_misses": sum(r.get("tabMiss", 0) for r in rows),
        "control_misses": sum(r.get("ctrlMiss", 0) for r in rows),
        "js_errors": sum(r.get("jsCount", 0) for r in rows),
        "resize_warnings_benign": sum(r.get("resizeWarnings", 0) for r in rows),
        "dead_buttons": sum(1 for r in rows if r.get("dead")),
        "max_scroll_375": max(((r.get("w375") or {}).get("scrollWidth", 0) for r in rows), default=0),
        "graphs": sum(1 for r in rows if r.get("graphOk")),
        "graph_fail": sum(1 for r in rows if r.get("graphOk") is False),
    }
    with open(os.path.join(OUT, "sweep.json"), "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "pages": rows}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False))
    for r in bad[:10]:
        print("BAD", r["page"], {k: r.get(k) for k in
                                 ("tabMiss", "ctrlMiss", "jsCount", "dead", "detail", "error")},
              (r.get("w375") or {}).get("scrollWidth"))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
