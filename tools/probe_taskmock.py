"""Приёмка блока «Решение задачи в окне программы» (.tm) через CDP.

Проверяется на пяти страницах модулей:
  1a. число вкладок .tm-tab равно числу вкладок приложения (data/ribbon/<product>.json,
      приложение модуля — из out/night1207b/r2/COVERAGE.json);
  1b. у шага с непустым data-control в активной .tm-pane есть видимый [data-control];
  1c. после клика по шагу текст активной .tm-tab равен data-tab шага;
  1d. JS-ошибок страницы (Runtime.exceptionThrown + console.error) ноль;
  1e. при ширине 375 document.documentElement.scrollWidth <= 375.
  2.  интерактив на static-structural: Number of Steps ожидается 1 (2 — не то),
      Step End Time = 10 сдвигает маркер «конец расчёта» на графике;
  3.  5 случайных кнопок ленты .tm-cmd на странице меняют [data-status] (мёртвых 0);
  4.  мутант: вставленный шаг с data-control="NoSuchButton" не ломает блок;
  5.  клавиатура: ArrowRight/ArrowLeft листают шаг, Escape снимает подсветку.

Запуск из корня проекта:
  python tools/probe_taskmock.py
  python tools/probe_taskmock.py --sample      # отладка на out/night1207b/f1/sample-*.html

Пишет out/night1207b/f1/probe.json (в --sample — probe-sample.json).
Код выхода: 0 — всё прошло, 1 — есть провалы, 2 — сайт ещё не собран.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
F1 = os.path.join(ROOT, "out", "night1207b", "f1")
COVERAGE = os.path.join(ROOT, "out", "night1207b", "r2", "COVERAGE.json")
RIBBON_DIR = os.path.join(ROOT, "data", "ribbon")

PAGES = [
    ("ansys", "static-structural"),
    ("ansys", "transient-structural"),
    ("ansys", "modal"),
    ("kicad", "pcbnew"),
    ("knime", "workflow-editor"),
]

INTERACTIVE_PAGE = ("ansys", "static-structural")

# ------------------------------------------------------------------ страницы


def page_rel(product: str, module_id: str) -> str:
    return f"modules/{product}/{module_id}.html"


def sample_rel(product: str, module_id: str) -> str:
    return f"sample-{product}-{module_id}.html"


def coverage_map() -> dict:
    try:
        with open(COVERAGE, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    out = {}
    for m in data.get("modules") or []:
        out[(m.get("product"), m.get("id"))] = m
    return out


def expected_tabs(product: str, module_id: str, cov: dict) -> int | None:
    mod = cov.get((product, module_id)) or {}
    app = mod.get("app")
    if not app:
        return None
    try:
        with open(os.path.join(RIBBON_DIR, f"{product}.json"), encoding="utf-8") as f:
            ribbon = json.load(f)
    except (OSError, ValueError):
        return None
    app_data = (ribbon.get("apps") or {}).get(app) or {}
    tabs = app_data.get("tabs") or []
    return len(tabs)


# ------------------------------------------------------------------ сервер


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):  # без шума в выводе
        pass

    def handle_error(self, request, client_address):
        # Chrome рвёт соединения при навигации — это не ошибка пробы
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


def start_server(directory: str):
    handler = partial(_QuietHandler, directory=directory)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    srv.daemon_threads = True
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, srv.server_address[1]


# ------------------------------------------------------------------ CDP-события


class EventTap:
    """Прокси websocket: запоминает события CDP, которые send() иначе выбрасывает."""

    def __init__(self, ws, sink: list):
        self._ws = ws
        self._sink = sink

    def __getattr__(self, name):
        return getattr(self._ws, name)

    async def recv(self):
        raw = await self._ws.recv()
        try:
            msg = json.loads(raw)
        except ValueError:
            return raw
        if msg.get("method") in ("Runtime.exceptionThrown", "Runtime.consoleAPICalled"):
            self._sink.append(msg)
        return raw


def event_text(msg: dict) -> str | None:
    """Текст ошибки из события CDP или None, если событие не ошибка."""
    method = msg.get("method")
    params = msg.get("params") or {}
    if method == "Runtime.exceptionThrown":
        d = params.get("exceptionDetails") or {}
        exc = d.get("exception") or {}
        text = exc.get("description") or d.get("text") or "exception"
        url = d.get("url") or ""
        line = d.get("lineNumber")
        tail = f" ({url}:{line})" if url else ""
        return (str(text).split("\n")[0] + tail).strip()
    if method == "Runtime.consoleAPICalled":
        if params.get("type") != "error":
            return None
        parts = []
        for a in params.get("args") or []:
            parts.append(str(a.get("value", a.get("description", a.get("type", "?")))))
        return "console.error: " + " ".join(parts)[:300]
    return None


# ------------------------------------------------------------------ JS-помощники

JS_STEPS = r"""
(() => Array.from(document.querySelectorAll('.tm-step')).map((el, i) => ({
  i, step: el.dataset.step || '', tab: el.dataset.tab || '',
  control: el.dataset.control || '', field: el.dataset.field || ''
})))()
"""

JS_CLICK_STEP = r"""
((idx) => {
  const el = document.querySelectorAll('.tm-step')[idx];
  if (!el) return false;
  el.click();
  return true;
})(%d)
"""

JS_ACTIVE_TAB = r"""
(() => {
  const t = document.querySelector('.tm-tab.active') ||
            document.querySelector('.tm-tab[aria-selected="true"]') ||
            document.querySelector('.tm-tab[aria-current="true"]');
  if (!t) return '';
  return t.dataset.tab || (t.textContent || '').trim();
})()
"""

JS_CONTROL_STATE = r"""
((value) => {
  const tabEl = document.querySelector('.tm-tab.active') ||
                document.querySelector('.tm-tab[aria-selected="true"]');
  const activeName = tabEl ? (tabEl.dataset.tab || (tabEl.textContent || '').trim()) : '';
  // порядок: сначала панель активной вкладки, потом прочие видимые, потом остальные
  const panes = Array.from(document.querySelectorAll('.tm-pane'));
  panes.sort((a, b) => ((b.dataset.pane === activeName) ? 1 : 0) -
                       ((a.dataset.pane === activeName) ? 1 : 0));
  const find = (pane) => {
    try {
      const hit = pane.querySelector('[data-control="' + CSS.escape(value) + '"]');
      if (hit) return hit;
    } catch (e) { /* CSS.escape может быть недоступен */ }
    for (const c of pane.querySelectorAll('[data-control]')) {
      if (c.getAttribute('data-control') === value) return c;
    }
    return null;
  };
  let pane = null, el = null;
  for (const p of panes) {
    if (p.hidden) continue;
    const hit = find(p);
    if (hit && hit.getClientRects().length > 0) { pane = p; el = hit; break; }
    if (hit && !pane) { pane = p; el = hit; }
  }
  if (!pane) return {pane: false, found: false, visible: false, targets: 0,
                     allTargets: 0, tab: ''};
  const visible = !!el && el.getClientRects().length > 0;
  let targets = 0, allTargets = 0;
  for (const p of panes) {
    for (const c of p.querySelectorAll('.tm-target')) {
      allTargets++;
      if (c.getAttribute('data-control') === value) targets++;
    }
  }
  return {pane: true, found: !!el, visible, targets, allTargets,
          tab: pane.getAttribute('data-pane') || ''};
})(%s)
"""

JS_TARGETS_ALL = r"document.querySelectorAll('.tm-target').length"

JS_STATUS = r"""
(() => { const s = document.querySelector('[data-status]');
  return s ? (s.textContent || '').trim() : null; })()
"""

JS_TAB_CLICK_COUNT = r"document.querySelectorAll('.tm-tab').length"

JS_CUR_STEP = r"""
(() => {
  const n = document.querySelector('[data-cur-n]');
  if (n) { const v = parseInt((n.textContent || '').trim(), 10); if (!isNaN(v)) return v; }
  const a = document.querySelector('.tm-step[aria-current="true"]') ||
            document.querySelector('.tm-step.active');
  if (a) { const v = parseInt(a.dataset.step || '', 10); if (!isNaN(v)) return v; }
  return null;
})()
"""


def js_str(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


# ------------------------------------------------------------------ шаги пробы


def drain_errors(ch, sink, start: int, wait: float = 0.15) -> list[str]:
    """Досчитать события, пришедшие после последнего send()."""
    time.sleep(wait)
    try:
        ch.eval("1")
    except Exception:
        pass
    msgs = []
    for msg in sink[start:]:
        text = event_text(msg)
        if text:
            msgs.append(text)
    return msgs


def check_steps(ch, steps: list) -> dict:
    stats = {"steps": len(steps), "steps_with_control": 0, "control_misses": [],
             "steps_with_tab": 0, "tab_misses": [], "target_misses": [],
             "control_checked": 0, "tab_checked": 0}
    for st in steps:
        clicked = ch.eval(JS_CLICK_STEP % st["i"])
        time.sleep(0.08)
        if not clicked:
            stats["tab_misses"].append({"step": st["step"], "why": "no element"})
            continue
        tab_now = ch.eval(JS_ACTIVE_TAB)
        if st["tab"]:
            stats["steps_with_tab"] += 1
            stats["tab_checked"] += 1
            if tab_now != st["tab"]:
                stats["tab_misses"].append(
                    {"step": st["step"], "want": st["tab"], "got": tab_now})
        if st["control"]:
            stats["steps_with_control"] += 1
            stats["control_checked"] += 1
            state = ch.eval(JS_CONTROL_STATE % js_str(st["control"]))
            if not (state and state.get("pane") and state.get("visible")):
                stats["control_misses"].append(
                    {"step": st["step"], "control": st["control"],
                     "tab": st["tab"], "state": state})
            elif not state.get("targets"):
                stats["target_misses"].append(
                    {"step": st["step"], "control": st["control"],
                     "all_targets": state.get("allTargets")})
    stats["control_misses_n"] = len(stats["control_misses"])
    stats["tab_misses_n"] = len(stats["tab_misses"])
    stats["target_misses_n"] = len(stats["target_misses"])
    return stats


def check_dead_buttons(ch, seed: str, n: int = 5) -> dict:
    total = ch.eval("document.querySelectorAll('.tm-cmd').length")
    if not total:
        return {"total": 0, "checked": 0, "misses": [], "misses_n": 0}
    rnd = random.Random(seed)
    idxs = sorted(rnd.sample(range(total), min(n, total)))
    misses = []
    checked = 0
    for idx in idxs:
        before = ch.eval(JS_STATUS)
        clicked = ch.eval(
            "(() => { const b = document.querySelectorAll('.tm-cmd')[%d];"
            " if (!b) return false; b.click(); return true; })()" % idx)
        time.sleep(0.12)
        after = ch.eval(JS_STATUS)
        checked += 1
        label = ch.eval(
            "(() => { const b = document.querySelectorAll('.tm-cmd')[%d];"
            " return b ? (b.dataset.control || b.textContent.trim().slice(0,30)) : ''; })()" % idx)
        if not clicked or after is None or before == after:
            misses.append({"idx": idx, "control": label, "before": before, "after": after})
    return {"total": total, "checked": checked, "misses": misses, "misses_n": len(misses)}


def check_keyboard(ch) -> dict:
    out = {"ok": False, "start": None, "right": None, "left": None,
           "targets_after_escape": None}
    has_tm = ch.eval("!!document.querySelector('.tm')")
    if not has_tm:
        out["why"] = "нет .tm"
        return out
    # детерминированный старт: первый шаг, затем фактический номер
    ch.eval(JS_CLICK_STEP % 0)
    time.sleep(0.1)
    ch.eval("(() => { const t = document.querySelector('.tm'); t.focus();"
            " return document.activeElement === t; })()")
    start = ch.eval(JS_CUR_STEP)
    out["start"] = start

    def key(vk, name):
        ch.send("Input.dispatchKeyEvent", type="rawKeyDown", windowsVirtualKeyCode=vk,
                nativeVirtualKeyCode=vk, key=name, code=name)
        ch.send("Input.dispatchKeyEvent", type="keyUp", windowsVirtualKeyCode=vk,
                nativeVirtualKeyCode=vk, key=name, code=name)

    key(39, "ArrowRight")
    time.sleep(0.12)
    out["right"] = ch.eval(JS_CUR_STEP)
    key(37, "ArrowLeft")
    time.sleep(0.12)
    out["left"] = ch.eval(JS_CUR_STEP)
    key(27, "Escape")
    time.sleep(0.12)
    out["targets_after_escape"] = ch.eval(JS_TARGETS_ALL)
    out["ok"] = (isinstance(start, int) and out["right"] == start + 1
                 and out["left"] == start and out["targets_after_escape"] == 0)
    return out


# ------------------------------------------------------------------ интерактив

JS_SET_INPUT = r"""
((field, value) => {
  const el = document.querySelector('input[data-field="' + field + '"],' +
                                    'select[data-field="' + field + '"]');
  if (!el) return false;
  const proto = el.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
  const desc = Object.getOwnPropertyDescriptor(proto, 'value');
  if (desc && desc.set) desc.set.call(el, String(value));
  else el.value = String(value);
  el.dispatchEvent(new Event('input', {bubbles: true}));
  el.dispatchEvent(new Event('change', {bubbles: true}));
  el.dispatchEvent(new Event('blur', {bubbles: true}));
  return true;
})(%s, %s)
"""

JS_ROW_STATE = r"""
((row) => {
  const r = document.querySelector('.tm-row[data-row="' + row + '"]');
  if (!r) return null;
  const msg = r.querySelector('.tm-msg');
  return {cls: r.className, ok: r.classList.contains('tm-ok'),
          bad: r.classList.contains('tm-bad'),
          msg: msg ? (msg.textContent || '').trim() : ''};
})(%s)
"""

JS_MARKER_X = r"""
(() => {
  const l = document.querySelector('.tm-marker line');
  if (!l) return null;
  return parseFloat(l.getAttribute('x1'));
})()
"""

JS_TEXT_STATUS_GRAPH = r"""
(() => {
  const s = document.querySelector('[data-status]');
  const g = document.querySelector('.tm-graph') || document.querySelector('.tm-svg');
  return ((s ? s.textContent : '') + ' ' + (g ? g.textContent : '')).trim();
})()
"""


def click_step_with_field(ch, field: str) -> bool:
    return bool(ch.eval(r"""
    ((field) => {
      for (const s of document.querySelectorAll('.tm-step')) {
        if (s.dataset.field === field) {
          const tab = s.dataset.tab;
          if (tab) {
            const t = Array.from(document.querySelectorAll('.tm-tab'))
              .find(x => (x.dataset.tab || x.textContent.trim()) === tab);
            if (t) t.click();
          }
          s.click();
          return true;
        }
      }
      return false;
    })(%s)
    """ % js_str(field)))


def check_interactive(ch, url: str) -> dict:
    res = {"number_of_steps": {}, "step_end_time": {}, "ok": False}
    ch.nav(url)  # свежая страница
    # шаг с полем number_of_steps
    clicked = click_step_with_field(ch, "number_of_steps")
    res["number_of_steps"]["step_clicked"] = clicked
    time.sleep(0.15)

    ch.eval(JS_SET_INPUT % (js_str("number_of_steps"), js_str("2")))
    time.sleep(0.2)
    two = ch.eval(JS_ROW_STATE % js_str("number_of_steps")) or {}
    res["number_of_steps"]["value_2"] = two

    ch.eval(JS_SET_INPUT % (js_str("number_of_steps"), js_str("1")))
    time.sleep(0.2)
    one = ch.eval(JS_ROW_STATE % js_str("number_of_steps")) or {}
    res["number_of_steps"]["value_1"] = one

    ok2 = bool(two.get("bad")) and "ожидается 1" in (two.get("msg") or "").lower()
    ok1 = bool(one.get("ok")) and "верно" in (one.get("msg") or "").lower()
    res["number_of_steps"]["ok"] = ok2 and ok1

    # маркер графика: нормализуем на 1, затем 10
    click_step_with_field(ch, "step_end_time_1")
    time.sleep(0.15)
    ch.eval(JS_SET_INPUT % (js_str("step_end_time_1"), js_str("1")))
    time.sleep(0.2)
    x_before = ch.eval(JS_MARKER_X)
    ch.eval(JS_SET_INPUT % (js_str("step_end_time_1"), js_str("10")))
    time.sleep(0.25)
    x_after = ch.eval(JS_MARKER_X)
    text = ch.eval(JS_TEXT_STATUS_GRAPH) or ""
    has10 = "10" in text
    shifted = (isinstance(x_before, (int, float)) and isinstance(x_after, (int, float))
               and x_after > x_before)
    res["step_end_time"] = {"x_before": x_before, "x_after": x_after,
                            "shifted": shifted, "text_has_10": has10,
                            "text": text[:200], "ok": shifted and has10}
    res["ok"] = bool(res["number_of_steps"]["ok"] and res["step_end_time"]["ok"])
    return res


# ------------------------------------------------------------------ мутант

JS_ADD_MUTANT = r"""
(() => {
  const ol = document.querySelector('.tm-steps');
  if (!ol) return false;
  const li = document.createElement('li');
  const a = document.createElement('a');
  a.className = 'tm-step';
  a.href = '#tm';
  a.dataset.step = '99';
  a.dataset.tab = 'Model';
  a.dataset.control = 'NoSuchButton';
  a.setAttribute('aria-label', 'Шаг 99: NoSuchButton');
  a.innerHTML = '<span class="tm-num">99</span><span class="tm-step-text">NoSuchButton</span>';
  li.appendChild(a);
  ol.appendChild(li);
  return true;
})()
"""

JS_CLICK_MUTANT = r"""
(() => {
  const a = document.querySelector('.tm-step[data-step="99"]');
  if (!a) return false;
  a.click();
  return true;
})()
"""

JS_TARGETS_FOR = r"""
((value) => Array.from(document.querySelectorAll('.tm-target'))
  .filter(e => e.getAttribute('data-control') === value).length)(%s)
"""


def check_mutant(ch, url: str) -> dict:
    res = {"inserted": False, "clicked": False, "js_errors": 0, "targets": None,
           "still_works": False, "ok": False}
    ch.nav(url)
    res["inserted"] = bool(ch.eval(JS_ADD_MUTANT))
    if not res["inserted"]:
        res["why"] = "нет .tm-steps"
        return res
    res["clicked"] = bool(ch.eval(JS_CLICK_MUTANT))
    time.sleep(0.2)
    res["targets"] = ch.eval(JS_TARGETS_FOR % js_str("NoSuchButton"))
    # блок должен продолжать работать: шаг 2 переключает, шаг 1 возвращает
    res["cur_before"] = ch.eval(JS_CUR_STEP)
    ch.eval(JS_CLICK_STEP % 1)
    time.sleep(0.15)
    res["cur_step2"] = ch.eval(JS_CUR_STEP)
    ch.eval(JS_CLICK_STEP % 0)
    time.sleep(0.15)
    res["cur_after_step1"] = ch.eval(JS_CUR_STEP)
    res["progress"] = ch.eval(
        "(() => { const p = document.querySelector('[data-progress]');"
        " return p ? (p.textContent || '').trim() : null; })()")
    res["status"] = (ch.eval(JS_STATUS) or "")[:120]
    res["still_works"] = (res["cur_step2"] == 2
                          and res["cur_after_step1"] == 1)
    res["ok"] = bool(res["inserted"] and res["clicked"]
                     and res["targets"] == 0 and res["still_works"])
    return res


# ------------------------------------------------------------------ страница

JS_SCROLL_W = r"""
(() => ({doc: document.documentElement.scrollWidth,
         body: document.body ? document.body.scrollWidth : null,
         inner: window.innerWidth}))()
"""


def check_page(ch, sink, url: str, product: str, module_id: str,
               cov: dict, sample: bool, seed: str) -> dict:
    sink_mark = len(sink)
    ch.nav(url)
    errs_pre = drain_errors(ch, sink, sink_mark, 0.05)

    page = {"page": url.split("/")[-1], "module": f"{product}/{module_id}",
            "tabs": None, "tabs_expected": None, "steps": 0,
            "steps_with_control": 0, "control_misses": 0,
            "tab_misses": 0, "js_errors": 0,
            "scroll_width_375": None, "dead_button_misses": 0,
            "keyboard": {}, "ok": False}

    has_tm = ch.eval("!!document.querySelector('.tm') && !!document.querySelector('.tm-step')")
    page["tm"] = bool(has_tm)

    if not sample:
        page["tabs"] = ch.eval(JS_TAB_CLICK_COUNT)
        page["tabs_expected"] = expected_tabs(product, module_id, cov)

    if has_tm:
        steps = ch.eval(JS_STEPS) or []
        st = check_steps(ch, steps)
        page["steps"] = st["steps"]
        page["steps_with_control"] = st["steps_with_control"]
        page["steps_with_tab"] = st["steps_with_tab"]
        # числа — по структуре отчёта, списки промахов — рядом, для разбора
        page["control_misses"] = st["control_misses_n"]
        page["control_misses_detail"] = st["control_misses"]
        page["tab_misses"] = st["tab_misses_n"]
        page["tab_misses_detail"] = st["tab_misses"]
        page["target_misses"] = st["target_misses_n"]
        page["target_misses_detail"] = st["target_misses"]

        if not sample:
            dead = check_dead_buttons(ch, seed, 5)
            page["dead_buttons"] = dead
            page["dead_button_misses"] = dead["misses_n"]
            page["dead_button_misses_detail"] = dead["misses"]

            # mobile=False: 375 CSS-пикселей без мобильного layout viewport (980),
            # иначе страница без <meta viewport> мерится по 980 и проверка врёт
            ch.metrics(375, 900, False)
            time.sleep(0.25)
            sw = ch.eval(JS_SCROLL_W) or {}
            page["scroll_width_375"] = sw.get("doc")
            page["scroll_width_375_detail"] = sw
            ch.reset_metrics()
            time.sleep(0.1)

        page["keyboard"] = check_keyboard(ch)

    # JS-ошибки за всю жизнь страницы (включая шаги/кнопки/клавиатуру)
    errs = drain_errors(ch, sink, sink_mark, 0.2)
    page["js_errors"] = len(errs)
    page["js_error_messages"] = errs

    checks = [page["js_errors"] == 0, bool(page["keyboard"].get("ok"))]
    if not sample:
        checks.append(page["tabs"] == page["tabs_expected"])
        checks.append(page["dead_button_misses"] == 0)
        checks.append(isinstance(page["scroll_width_375"], int)
                      and page["scroll_width_375"] <= 375)
    checks.append(page["control_misses"] == 0)
    checks.append(page["tab_misses"] == 0)
    page["ok"] = all(checks)
    return page


# ------------------------------------------------------------------ main


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true",
                    help="отладка на out/night1207b/f1/sample-*.html")
    ap.add_argument("--out", default=None)
    ap.add_argument("--keep-open", action="store_true", help="не глушить Chrome сразу")
    a = ap.parse_args()

    if not a.sample:
        static_path = os.path.join(SITE, "modules", "ansys", "static-structural.html")
        if not os.path.exists(static_path):
            print("САЙТ НЕ СОБРАН: нет site/modules/ansys/static-structural.html.\n"
                  "Соберите site/ (tools/build_site.py) или запустите с --sample "
                  "для отладки на образцах.", file=sys.stderr)
            return 2
        with open(static_path, encoding="utf-8", errors="replace") as f:
            if "tm-step" not in f.read():
                print("САЙТ НЕ СОБРАН: страница есть, но блока .tm в ней нет\n"
                      "(site/modules/ansys/static-structural.html без tm-step).\n"
                      "Соберите site/ заново или запустите с --sample.", file=sys.stderr)
                return 2

    root_dir = F1 if a.sample else SITE
    out_path = a.out or os.path.join(
        F1, "probe-sample.json" if a.sample else "probe.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    cov = coverage_map()
    srv, port = start_server(root_dir)
    base = f"http://127.0.0.1:{port}"
    sink: list = []
    ch = None
    report = {"mode": "sample" if a.sample else "site", "base": base, "pages": [],
              "mutant": {}, "interactive": {}, "summary": {}}
    if a.sample:
        report["note"] = ("образцы — статичный HTML из out/night1207b/f1; "
                          "без site/assets/taskmock.js вкладки/подсветка/клавиатура "
                          "не работают, провал этих проверок ожидаем")
        print("ВНИМАНИЕ: --sample проверяет только разметку образцов; поведения "
              "(.tm-вкладки, подсветка, клавиатура) в них нет, пока не подключён "
              "site/assets/taskmock.js.\n")
    try:
        ch = Chrome(width=1280, height=900)
        ch.connect("about:blank")
        ch.ws = EventTap(ch.ws, sink)

        for product, module_id in PAGES:
            rel = sample_rel(product, module_id) if a.sample else page_rel(product, module_id)
            url = f"{base}/{rel}"
            page = check_page(ch, sink, url, product, module_id, cov, a.sample,
                              seed=f"{product}/{module_id}")
            report["pages"].append(page)
            print(f"  {page['page']:<44} ok={page['ok']} tabs={page['tabs']}/"
                  f"{page['tabs_expected']} steps={page['steps']} "
                  f"ctrl={page['steps_with_control']} miss={page['control_misses']} "
                  f"tab={page['tab_misses']} js={page['js_errors']} "
                  f"w375={page['scroll_width_375']} dead={page['dead_button_misses']} "
                  f"kbd={page['keyboard'].get('ok')}")

        # 2. интерактив на static-structural
        prod, mod = INTERACTIVE_PAGE
        rel = sample_rel(prod, mod) if a.sample else page_rel(prod, mod)
        page_url = f"{base}/{rel}"
        ch.nav(page_url)
        report["interactive"] = check_interactive(ch, page_url)
        print(f"  interactive ok={report['interactive'].get('ok')} "
              f"steps={report['interactive']['number_of_steps'].get('ok')} "
              f"marker={report['interactive']['step_end_time'].get('shifted')}")

        # 4. мутант на той же странице
        sink_mark = len(sink)
        report["mutant"] = check_mutant(ch, page_url)
        mut_errs = drain_errors(ch, sink, sink_mark, 0.15)
        report["mutant"]["js_errors"] = len(mut_errs)
        report["mutant"]["js_error_messages"] = mut_errs
        report["mutant"]["ok"] = bool(
            report["mutant"].get("inserted") and report["mutant"].get("clicked")
            and report["mutant"].get("targets") == 0
            and report["mutant"].get("still_works")
            and not mut_errs)
        print(f"  mutant ok={report['mutant']['ok']} targets={report['mutant'].get('targets')} "
              f"works={report['mutant'].get('still_works')}")
    finally:
        if ch is not None and not a.keep_open:
            try:
                ch.close()
            except Exception:
                pass
        srv.shutdown()
        srv.server_close()

    pages = report["pages"]
    summary = {
        "pages": len(pages),
        "pages_ok": sum(1 for p in pages if p["ok"]),
        "steps": sum(p["steps"] for p in pages),
        "steps_with_control": sum(p["steps_with_control"] for p in pages),
        "control_misses": sum(p["control_misses"] for p in pages),
        "tab_misses": sum(p["tab_misses"] for p in pages),
        "target_misses": sum(p.get("target_misses") or 0 for p in pages),
        "js_errors": sum(p["js_errors"] for p in pages),
        "max_scroll_375": max([p["scroll_width_375"] or 0 for p in pages] or [0]),
        "dead_button_misses": sum(p["dead_button_misses"] for p in pages),
        "dead_buttons_checked": sum((p.get("dead_buttons") or {}).get("checked", 0)
                                    for p in pages),
        "keyboard_ok": sum(1 for p in pages if p["keyboard"].get("ok")),
        "interactive_ok": bool(report["interactive"].get("ok")),
        "mutant_ok": bool(report["mutant"].get("ok")),
    }
    summary["ok"] = (summary["pages_ok"] == summary["pages"]
                     and summary["interactive_ok"] and summary["mutant_ok"])
    report["summary"] = summary

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)

    print(f"\n{out_path}")
    print(f"итог: {summary['pages_ok']}/{summary['pages']} страниц, "
          f"шагов {summary['steps']} (с кнопкой {summary['steps_with_control']}), "
          f"промахи: кнопка {summary['control_misses']}, вкладка {summary['tab_misses']}, "
          f"цель {summary['target_misses']}, мёртвых {summary['dead_button_misses']}, "
          f"JS {summary['js_errors']}, ширина {summary['max_scroll_375']}")
    print(f"интерактив {summary['interactive_ok']}, мутант {summary['mutant_ok']}, "
          f"клавиатура {summary['keyboard_ok']}/{summary['pages']} -> "
          f"{'OK' if summary['ok'] else 'ПРОВАЛ'}")
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
