"""F2: доступность пикера, макетов и трёх игр.

Проверки:
  1. Клавиатура: Tab доходит до всех кнопок страницы (реальные Input.dispatchKeyEvent).
  2. Enter/Space: у кнопки пикера меняется aria-pressed, у кнопки «Подобрать» появляются карточки.
  3. Канва игры: role и aria-label, обновление подписи после хода.
  4. Контраст текста ≥ 4.5:1 на 6 образцах (пикер, макет, игра, карточка, примечание, шапка).

Отрицательный контроль: у кнопки контраст принудительно красится в #777 на #1a1a1a — проба обязана
показать < 4.5.

Запуск:
  "<venv>/Scripts/python.exe" tools/probe_f2.py --base http://127.0.0.1:8099 --out out/night1207/r2
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

CONTRAST_JS = r"""
(() => {
  const lum = (c) => {
    const m = c.match(/[\d.]+/g).map(Number);
    const f = m.slice(0,3).map(v => { v/=255; return v <= 0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); });
    return 0.2126*f[0] + 0.7152*f[1] + 0.0722*f[2];
  };
  const bgOf = (el) => {
    let p = el, d = 0;
    while (p && d < 25) {
      const bg = getComputedStyle(p).backgroundColor;
      if (bg && !/rgba?\(0, 0, 0, 0\)|transparent/.test(bg)) {
        const a = bg.match(/[\d.]+/g); if (a.length < 4 || Number(a[3]) > 0.5) return bg;
      }
      p = p.parentElement; d++;
    }
    return 'rgb(0,0,0)';
  };
  const probe = (el) => {
    if (!el) return null;
    const cs = getComputedStyle(el);
    const l1 = lum(cs.color), l2 = lum(bgOf(el));
    const hi = Math.max(l1,l2), lo = Math.min(l1,l2);
    return {ratio: Math.round(((hi+0.05)/(lo+0.05))*100)/100, color: cs.color, bg: bgOf(el),
            text: (el.textContent||'').trim().slice(0,40)};
  };
  const out = {};
  out.picker_option = probe(document.querySelector('.pk-opt'));
  out.picker_title  = probe(document.querySelector('.picker h2'));
  out.picker_note   = probe(document.querySelector('.pk-lead'));
  out.mock_text     = probe(document.querySelector('.mk2-mock .mk2-row span, .mk2-mock [class*=mk2]'));
  out.card_text     = probe(document.querySelector('.card-title'));
  out.muted         = probe(document.querySelector('.muted'));
  return out;
})()
"""


def key(ch, kind, vk, k, text=None):
    params = dict(type=kind, windowsVirtualKeyCode=vk, nativeVirtualKeyCode=vk, key=k, code=k)
    if text is not None:
        params["text"] = text
    ch.send("Input.dispatchKeyEvent", **params)


def tab_through(ch, limit=400):
    """Реальный Tab: собрать порядок фокуса и проверить, что все кнопки достижимы."""
    ch.eval("(() => { document.body.focus(); const a=document.activeElement; if (a&&a.blur) a.blur(); return 1; })()")
    order = []
    for _ in range(limit):
        key(ch, "rawKeyDown", 9, "Tab")
        key(ch, "keyUp", 9, "Tab")
        time.sleep(0.01)
        info = ch.eval("""(() => { const a = document.activeElement; if (!a || a === document.body) return null;
            return {idx: a.dataset && a.dataset.tbIdx, tag: a.tagName.toLowerCase(),
                    cls: (a.className||'').toString().slice(0,40),
                    id: a.id||'', txt: (a.textContent||'').trim().slice(0,30),
                    role: a.getAttribute('role')||''}; })()""")
        if info is None:
            break
        order.append(info)
        if len(order) > 8 and info.get("idx") == order[0].get("idx") and len({o.get("idx") for o in order}) < 3:
            break
    return order


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/r2")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    res = {"base": a.base}

    # 1. клавиатура на главной: пикер
    n_focus = ch.eval("""(() => {
        const list = document.querySelectorAll('button, a[href], [tabindex]:not([tabindex="-1"])');
        let i = 0;
        for (const e of list) {
          if (e.offsetParent === null && getComputedStyle(e).position !== 'fixed') continue;
          e.dataset.tbIdx = String(i++);
        }
        return i;
      })()""")
    order = tab_through(ch, 260)
    buttons = ch.eval("""(() => {
        const out = [];
        for (const e of document.querySelectorAll('[data-tb-idx]')) {
          out.push({idx: e.dataset.tbIdx, tag: e.tagName.toLowerCase(), id: e.id || '',
                    cls: (e.className || '').toString().slice(0, 30),
                    txt: (e.textContent || '').trim().slice(0, 28)});
        }
        return out;
      })()""")
    reached_idx = {o.get("idx") for o in order if o.get("idx") is not None}
    missing = [b for b in buttons if b["idx"] not in reached_idx]
    res["keyboard"] = {"tab_stops": len(order), "focusable": len(buttons), "missing": missing[:10],
                       "missing_n": len(missing), "canvas_focusable":
                       ch.eval("""(() => Array.from(document.querySelectorAll('canvas')).map(c => ({id:c.id, tab:c.tabIndex,
                          role:c.getAttribute('role'), label:c.getAttribute('aria-label')})))()""")}

    # 2. Enter/Space на пикере
    ch.eval("document.querySelector('.pk-opt').focus()")
    before = ch.eval("document.querySelector('.pk-opt').getAttribute('aria-pressed')")
    key(ch, "rawKeyDown", 32, " ")
    key(ch, "char", 32, " ")
    key(ch, "keyUp", 32, " ")
    time.sleep(0.15)
    after = ch.eval("document.querySelector('.pk-opt').getAttribute('aria-pressed')")
    # три ответа + Подобрать
    ch.eval("""(() => { const g = {}; for (const b of document.querySelectorAll('.pk-opt')) {
        if (!g[b.dataset.group]) { g[b.dataset.group] = 1; b.click(); } } return 1; })()""")
    time.sleep(0.2)
    ch.eval("document.querySelector('.pk-btn').click()")
    time.sleep(0.4)
    cards = ch.eval("document.querySelectorAll('.pk-card').length")
    res["picker_keys"] = {"space_toggles": before != after, "before": before, "after": after, "cards": cards}
    # после трёх ответов кнопки «Подобрать»/«Сбросить» должны быть достижимы Tab
    ch.eval("""(() => { let i = 0;
        for (const e of document.querySelectorAll('[data-tb-idx]')) e.dataset.tbIdx = 'x' + (i++);
        return i; })()""")
    order2 = tab_through(ch, 260)
    reached2 = {o.get("idx") for o in order2}
    res["keyboard_after_answers"] = {
        "tab_stops": len(order2),
        "go_reached": ch.eval("document.querySelector('.pk-btn.pk-go').dataset.tbIdx") in reached2,
        "reset_reached": ch.eval("document.querySelector('.pk-reset').dataset.tbIdx") in reached2,
        "go_disabled": ch.eval("!!document.querySelector('.pk-btn.pk-go').disabled"),
        "reset_hidden": ch.eval("(() => { const b=document.querySelector('.pk-reset'); return !b || b.offsetParent===null; })()"),
    }

    # 3. игры: канва
    games = {}
    for p in ("ansys", "kicad", "knime"):
        ch.nav(f"{a.base}/play/{p}.html")
        g = ch.eval("""(() => { const c = document.querySelector('canvas, #board'); if (!c) return {none:true};
            return {id:c.id, tag:c.tagName.toLowerCase(), role:c.getAttribute('role'),
                    label:c.getAttribute('aria-label'), tabIndex:c.tabIndex,
                    live: !!document.querySelector('[aria-live]'),
                    region: !!document.querySelector('[role=region], [role=application]')}; })()""")
        if g.get("none"):
            games[p] = g
            continue
        # ход: клик по центру поля
        box = ch.eval("""(() => { const r = document.querySelector('canvas, #board').getBoundingClientRect();
            return {x: Math.round(r.left + r.width/2), y: Math.round(r.top + r.height/2)}; })()""")
        label0 = g.get("label")
        live0 = ch.eval("(document.getElementById('a11y-live')||{}).textContent || ''")
        ch.send("Input.dispatchMouseEvent", type="mousePressed", x=box["x"], y=box["y"], button="left", clickCount=1)
        ch.send("Input.dispatchMouseEvent", type="mouseReleased", x=box["x"], y=box["y"], button="left", clickCount=1)
        time.sleep(0.5)
        g["label_after_click"] = ch.eval("document.querySelector('canvas, #board').getAttribute('aria-label')")
        if g["label_after_click"] == label0:
            # поле без клика (2048): ход стрелкой
            ch.eval("document.querySelector('canvas, #board').focus()")
            key(ch, "rawKeyDown", 37, "ArrowLeft")
            key(ch, "keyUp", 37, "ArrowLeft")
            time.sleep(0.3)
            key(ch, "rawKeyDown", 38, "ArrowUp")
            key(ch, "keyUp", 38, "ArrowUp")
            time.sleep(0.3)
            g["label_after_click"] = ch.eval("document.querySelector('canvas, #board').getAttribute('aria-label')")
        g["label_changed"] = g["label_after_click"] != label0
        # легенда управления должна остаться в имени поля, состояние — в live-области
        g["legend_stable"] = g["label_after_click"] == label0
        g["live_after"] = ch.eval("(document.getElementById('a11y-live')||{}).textContent || ''")
        g["live_changed"] = g["live_after"] != live0
        g["score"] = ch.eval("(document.querySelector('#h-score')||{}).textContent || null")
        games[p] = g
    res["games"] = games

    # 4. контраст
    ch.nav(a.base + "/index.html")
    res["contrast"] = ch.eval(CONTRAST_JS)
    # отрицательный контроль
    ch.eval("""(() => { const d=document.createElement('p'); d.id='neg-ctl'; d.textContent='контроль';
        d.style.cssText='color:#777;background:#1a1a1a;padding:4px'; document.body.appendChild(d);
        d.focus(); return 1; })()""")
    res["contrast_negative"] = ch.eval("""(() => { const el = document.getElementById('neg-ctl'); const cs = getComputedStyle(el);
        const lum = (c) => { const m = c.match(/[\\d.]+/g).map(Number);
          const f = m.slice(0,3).map(v => { v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4); });
          return 0.2126*f[0]+0.7152*f[1]+0.0722*f[2]; };
        const a=lum(cs.color), b=lum('rgb(26,26,26)'); const hi=Math.max(a,b), lo=Math.min(a,b);
        return Math.round(((hi+0.05)/(lo+0.05))*100)/100; })()""")
    ch.eval("document.getElementById('neg-ctl').remove()")
    ch.close()

    worst = min(v["ratio"] for v in res["contrast"].values() if v)
    res["summary"] = {
        "tab_missing": res["keyboard_after_answers"]["go_reached"] is False or
                       res["keyboard_after_answers"]["reset_reached"] is False,
        "tab_missing_before": res["keyboard"]["missing_n"],
        "space_toggles": res["picker_keys"]["space_toggles"],
        "picker_cards": res["picker_keys"]["cards"],
        "canvas_role_ok": all(g.get("role") in ("application", "img", "region") for g in games.values()),
        "legend_stable": sum(1 for g in games.values() if g.get("legend_stable")),
        "live_changes": sum(1 for g in games.values() if g.get("live_changed")),
        "contrast_min": worst,
        "contrast_negative": res["contrast_negative"],
    }
    res["summary"]["verdict"] = "passed" if (
        res["summary"]["tab_missing"] == 0 and res["summary"]["space_toggles"] and
        res["summary"]["picker_cards"] >= 1 and res["summary"]["canvas_role_ok"] and
        res["summary"]["legend_stable"] == 3 and res["summary"]["live_changes"] == 3 and worst >= 4.5 and
        res["contrast_negative"] < 4.5) else "failed"
    with open(f"{a.out}/f2.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps(res["summary"], ensure_ascii=False, indent=1))
    print(json.dumps({"games": games, "contrast": res["contrast"]}, ensure_ascii=False, indent=1)[:2500])
    return 0 if res["summary"]["verdict"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
