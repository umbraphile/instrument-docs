"""F5: честность макетов — видимая пометка, aria на группах, перечень подписей.

Проверки для каждого контейнера .mk2-mock / .mock / .wb-mock:
  1. Видимая пометка «макет» внутри макета (текст, не скрытый).
  2. aria-label контейнера содержит слово «Макет»; role задан.
  3. Есть пометка «условн…» в подписи рядом (что числа не данные).
  4. Число подписанных групп внутри (элементы с role и aria-label).
  5. Перечень декоративных подписей: меню, дерево проекта, строка состояния, консоль, числа.

Отрицательный контроль: убрать бейдж из DOM → проверка 1 обязана провалиться.

Запуск:
  "<venv>/Scripts/python.exe" tools/probe_f5.py --base http://127.0.0.1:8099 --out out/night1207/f5
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_1207 import Chrome  # noqa: E402

JS = r"""
(() => {
  const out = [];
  const roots = [];
  for (const b of document.querySelectorAll('.mk2-mock, .mock, .wb-mock')) roots.push(b);
  for (const b of document.querySelectorAll('.uw[class*="uw-win-"]')) roots.push(b);
  for (const body of document.querySelectorAll('.mk-body')) {
    let p = body.parentElement, i = 0;
    while (p && i < 3) { if (p.querySelector('.mock-badge')) { roots.push(p); break; } p = p.parentElement; i++; }
  }
  const boxes = Array.from(new Set(roots));
  for (const b of boxes) {
    const r = b.getBoundingClientRect();
    if (!r.width && !r.height) continue;
    const badge = Array.from(b.querySelectorAll('*')).find(e =>
      /^\s*макет\s*$/i.test((e.textContent || '').trim()) && e.children.length === 0 &&
      e.offsetParent !== null);
    const prev = b.previousElementSibling;
    const par = b.parentElement;
    const gp = par && par.previousElementSibling ? par.previousElementSibling.textContent : '';
    const capText = ((prev ? prev.textContent : '') + ' ' + (par ? par.textContent : '') + ' ' + gp).toLowerCase();
    const labels = [];
    for (const e of b.querySelectorAll('[aria-label], [role]')) {
      const t = (e.getAttribute('aria-label') || '').trim();
      if (t) labels.push({tag: e.tagName.toLowerCase(), role: e.getAttribute('role') || '', label: t});
    }
    const menu = Array.from(b.querySelectorAll('.mk2-menu span, .mk-menu span, nav span'))
      .map(e => e.textContent.trim()).filter(Boolean);
    const tree = Array.from(b.querySelectorAll('.mk2-tree li'))
      .map(e => ({t: e.textContent.trim(), lvl: e.classList.contains('lvl')}));
    const status = Array.from(b.querySelectorAll('.mk2-status, .mk-console, .mk2-console, .status'))
      .map(e => e.textContent.trim()).filter(Boolean);
    const nums = Array.from(b.querySelectorAll('*')).filter(e => e.children.length === 0)
      .map(e => (e.textContent || '').trim())
      .filter(t => /^\d+([.,]\d+)?\s*(мм|мкм|с|%|Гц|МПа|кН|Вт|мкс)?$/.test(t));
    out.push({
      id: b.id || '', cls: b.className.toString().slice(0, 60),
      role: b.getAttribute('role') || '',
      aria: b.getAttribute('aria-label') || '',
      badge: !!badge,
      caption_conditional: /условн/.test(capText),
      labeled_groups: labels.length,
      labels: labels.slice(0, 8),
      menu, tree, status, nums: nums.slice(0, 12),
    });
  }
  return out;
})()
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8099")
    ap.add_argument("--out", default="out/night1207/f5")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ch = Chrome()
    ch.connect(a.base + "/index.html")
    res = {}
    pages = ("index.html",
             "modules/ansys/workbench.html", "modules/ansys/engineering-data.html",
             "modules/ansys/spaceclaim.html", "modules/ansys/designmodeler.html",
             "modules/ansys/static-structural.html", "modules/ansys/meshing.html",
             "modules/ansys/optislang.html", "modules/ansys/fluent.html",
             "modules/kicad/eeschema.html", "modules/kicad/pcbnew.html",
             "modules/kicad/fpeditor.html", "modules/kicad/symeditor.html",
             "modules/knime/workbench.html")
    for page in pages:
        ch.nav(a.base + "/" + page)
        mocks = ch.eval(JS)
        res[page] = mocks
        for m in mocks:
            print(f"{page:22s} {m['id'] or m['cls'][:22]:22s} badge={m['badge']} role={m['role']:5s} "
                  f"aria={'Макет' in m['aria']} groups={m['labeled_groups']} cond={m['caption_conditional']}")
    # отрицательный контроль: снять бейдж «макет» у ПЕРВОГО ВИДИМОГО макета
    ch.nav(a.base + "/index.html")
    rm = ch.eval("""(() => {
        const vis = [...document.querySelectorAll('.mk2-mock, .mock, .wb-mock, .uw[class*="uw-win-"]')]
          .filter(b => b.getBoundingClientRect().width > 0);
        const b = vis[0]; if (!b) return -1;
        const badge = [...b.querySelectorAll('*')].find(e =>
          /^\\s*макет\\s*$/i.test((e.textContent || '').trim()) && !e.children.length && e.offsetParent !== null);
        if (!badge) return 0;
        badge.remove(); return 1; })()""")
    neg = ch.eval(JS)
    ch.close()
    neg_badge = bool(neg) and any(not m["badge"] for m in neg)
    neg_removed = rm == 1
    all_mocks = [m for v in res.values() for m in v]
    summary = {
        "mocks": len(all_mocks),
        "badge_missing": sum(1 for m in all_mocks if not m["badge"]),
        "aria_missing": sum(1 for m in all_mocks if "Макет" not in m["aria"]),
        "role_missing": sum(1 for m in all_mocks if not m["role"]),
        "conditional_missing": sum(1 for m in all_mocks if not m["caption_conditional"]),
        "labeled_groups_min": min([m["labeled_groups"] for m in all_mocks] or [0]),
        "negative_control_caught": neg_badge,
        "negative_control_removed": neg_removed,
        "verdict": "passed" if (all_mocks and
                                all(not m["badge"] for m in all_mocks) is False and
                                sum(1 for m in all_mocks if not m["badge"]) == 0 and
                                sum(1 for m in all_mocks if "Макет" not in m["aria"]) == 0 and
                                sum(1 for m in all_mocks if not m["role"]) == 0 and
                                sum(1 for m in all_mocks if not m["caption_conditional"]) == 0 and
                                neg_badge and neg_removed) else "failed",
    }
    with open(f"{a.out}/f5.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "pages": res}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if summary["verdict"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
