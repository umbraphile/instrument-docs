"""Блок «Подобрать модуль под задачу» для главной страницы.

Данные — data/picker.json:
  {"questions": [{"id": "load", "q": "Какая нагрузка?",
                  "options": [{"id": "static", "label": "Постоянная", "tags": ["static"]}]}],
   "modules": {"ansys/static-structural": {"title": "...", "tags": [...], "why": "..."}}}

Теги модулей выведены из purpose/use_when/subtitle в data/ansys/*.json, без
домыслов: тег стоит только там, где названная физика или выход явно описаны.
Ключ модуля — <product>/<id>, ссылка строится как modules/<product>/<id>.html.

Публичная функция — picker_block() -> HTML <section class="picker">.
Стили встроены один раз, токены темы: --panel, --line, --accent, --muted.
JS — ванильный, IIFE, без внешних библиотек; данные лежат в
<script type="application/json" id="picker-data">.

Поведение: по одному ответу в каждой из трёх групп, кнопка «Подобрать»,
все модули, которые закрывают все данные ответы (при равенстве — порядок из
JSON), у карточки — why и строка «совпало: теги · продукт», «Сбросить».
Если ни один модуль не закрыл все ответы — честная строка и три ближайших
модуля с цепочкой.
"""
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "picker.json")
DATA_BY_PRODUCT = {
    p: os.path.join(ROOT, "data", "picker-%s.json" % p) for p in ("ansys", "kicad", "knime")
}


def data_path_for(product):
    """Путь данных подбора для продукта; общий picker.json — запасной для ANSYS."""
    p = DATA_BY_PRODUCT.get(product)
    if p and os.path.exists(p):
        return p
    return DATA

STYLE = """<style>
.picker{margin:22px 0;padding:18px 20px 20px;border:1px solid var(--line);
border-radius:var(--radius,10px);background:var(--panel,#161c24)}
.picker h2{margin:0 0 6px;font-size:17px;font-weight:600;color:var(--text)}
.picker .pk-lead{margin:0 0 14px;font-size:13.5px;line-height:1.5;color:var(--muted)}.picker .pk-cases{margin:12px 0 0;padding:12px 14px;border:1px solid var(--line-soft,#2a323d);border-radius:8px;background:var(--panel-2,#1a212b)}.picker .pk-cases ul{margin:6px 0 0;padding-left:18px;font-size:13px;line-height:1.6;color:var(--muted)}.picker .pk-cases li{margin:0 0 4px}.picker .pk-cases-title{margin:0;font-size:13px;color:var(--text)}
.pk-form{display:grid;gap:14px}
.pk-q{margin:0;padding:0;border:0;min-width:0}
.pk-q legend{padding:0;margin:0 0 7px;font-size:13px;font-weight:600;color:var(--text)}
.pk-q .pk-hint{margin-left:6px;font-weight:400;color:var(--muted)}
.pk-opts{display:flex;flex-wrap:wrap;gap:7px}
.pk-opt{font:inherit;font-size:13px;line-height:1.3;padding:7px 12px;cursor:pointer;
color:var(--text);background:transparent;border:1px solid var(--line);border-radius:999px;
transition:border-color .15s,background .15s,color .15s}
.pk-opt:hover{border-color:var(--accent)}
.pk-opt:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.pk-opt[aria-pressed="true"]{border-color:var(--accent);
background:color-mix(in srgb,var(--accent) 18%,transparent);color:var(--text)}
.pk-actions{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:2px}
.pk-btn{font:inherit;font-size:13.5px;font-weight:600;padding:8px 16px;cursor:pointer;
border-radius:8px;border:1px solid var(--accent);background:var(--accent);color:var(--on-accent,#0b0f14)}
.pk-btn:hover{filter:brightness(1.08)}
.pk-btn:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.pk-btn-ghost{background:transparent;color:var(--text);border-color:var(--line)}
.pk-progress{font-size:12.5px;color:var(--muted)}
.pk-result{display:grid;gap:10px;margin-top:14px}
.pk-result:empty{margin-top:0}
.pk-card{margin:0;padding:12px 14px;border:1px solid var(--line);border-radius:9px;
border-left:3px solid var(--accent);background:color-mix(in srgb,var(--panel,#161c24) 92%,#000)}
.pk-card-title{margin:0 0 4px;font-size:14px;font-weight:600;line-height:1.3}
.pk-card-title a{color:var(--accent);text-decoration:none}
.pk-card-title a:hover{text-decoration:underline}
.pk-card-title a:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.pk-card-why{margin:0;font-size:13px;line-height:1.5;color:var(--text)}
.pk-card-meta{margin:6px 0 0;font-size:11.5px;color:var(--muted)}
.pk-note{margin:0;font-size:13px;line-height:1.5;color:var(--muted)}
.pk-note-empty{color:var(--text)}
@media (max-width:560px){.picker{padding:15px 14px 16px}.pk-opt{font-size:12.5px}}
</style>"""

JS = """<script>
(function () {
  // На главной три пикера в одной странице: id различаются суффиксом
  // программы, иначе второй и третий читают данные первого.
  var ID = document.currentScript && document.currentScript.getAttribute('data-pick') || '';
  var root = document.getElementById('picker' + (ID ? '-' + ID : ''));
  if (!root) return;
  var dataEl = document.getElementById('picker-data' + (ID ? '-' + ID : ''));
  if (!dataEl) return;
  var data;
  try { data = JSON.parse(dataEl.textContent); } catch (e) { return; }
  if (!data || !data.questions || !data.modules) return;

  var groups = data.questions.map(function (q) { return q.id; });
  var state = {};
  var out = root.querySelector('.pk-result');
  var progress = root.querySelector('.pk-progress');

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c];
    });
  }

  function answeredGroups() {
    return groups.filter(function (g) { return state[g] && state[g].length; });
  }

  function updateProgress() {
    var n = answeredGroups().length;
    if (progress) progress.textContent = 'отвечено ' + n + ' из ' + groups.length;
    // Правило видно на кнопке, а не только в мелком счётчике: два первых
    // вопроса обязательны, третий (допущения) можно пропустить.
    var ready = !!state[groups[0]] && !!state[groups[1]];
    var go = root.querySelector('.pk-go');
    if (go) {
      go.disabled = !ready;
      go.setAttribute('aria-disabled', ready ? 'false' : 'true');
      go.title = ready ? '' : 'Выберите нагрузку и результат';
    }
    var rs = root.querySelector('.pk-reset');
    if (rs) {
      rs.disabled = n === 0;
      rs.setAttribute('aria-disabled', n === 0 ? 'true' : 'false');
    }
  }

  var PRODUCT_NAMES = {ansys: 'ANSYS', kicad: 'KiCad', knime: 'KNIME'};

  function card(row, label) {
    var href = 'modules/' + row.key + '.html';
    var meta = label;
    if (row.matched && row.matched.length) meta += ' · совпало: ' + row.matched.join(', ');
    if (row.extra && row.extra.length) meta += ' · ещё: ' + row.extra.join(', ');
    var product = String(row.key).split('/')[0];
    meta += ' · ' + (PRODUCT_NAMES[product] || product);
    return '<article class="pk-card">' +
      '<h3 class="pk-card-title"><a href="' + esc(href) + '">' + esc(row.title) + '</a></h3>' +
      '<p class="pk-card-why">' + esc(row.why) + '</p>' +
      '<p class="pk-card-meta">' + esc(meta) + '</p>' +
      '</article>';
  }

  // Задачу решает цепочка узлов, а не один модуль: для каждого ответа берём
  // модуль с наибольшим числом совпавших тегов этой группы.
  function chain() {
    var parts = [];
    groups.forEach(function (g) {
      var want = state[g] || [];
      if (!want.length) return;
      var best = null, bestScore = 0;
      Object.keys(data.modules).forEach(function (key) {
        var m = data.modules[key] || {}, tags = m.tags || [];
        var hit = want.filter(function (t) { return tags.indexOf(t) >= 0; }).length;
        if (hit > bestScore) { bestScore = hit; best = {key: key, title: m.title || key}; }
      });
      if (best && bestScore) parts.push(best.title);
    });
    if (parts.length < 2) return '';
    return '<p class="pk-note pk-chain">Собрать цепочкой: ' + parts.join(' → ') + '.</p>';
  }

  // Список результатов — своя прокрутка высотой в блок из четырёх модулей
  // (добавки владельца 22:25, п.5). Без ограничения на задачу с сотней
  // совпадений страница уезжала на несколько экранов.
  var CLAMP_N = 4;
  function clampResults(box) {
    box.removeAttribute('data-clamp');
    box.style.maxHeight = '';
    box.style.overflowY = '';
    var cards = box.querySelectorAll('.pk-card');
    if (cards.length <= CLAMP_N) return;
    var r0 = cards[0].getBoundingClientRect();
    var rN = cards[CLAMP_N - 1].getBoundingClientRect();
    var block = Math.round(rN.bottom - r0.top);   // высота блока из четырёх карточек с зазорами
    var pad = Math.round(r0.top - box.getBoundingClientRect().top);
    box.style.maxHeight = (block + pad) + 'px';
    box.style.overflowY = 'auto';
    box.style.overscrollBehavior = 'contain';
    box.setAttribute('data-clamp', String(block));
  }

  function pick() {
    // Третий вопрос — про допущения: без него подбор идёт по двум первым.
    var required = groups.slice(0, 2);
    var missing = required.filter(function (g) { return !state[g] || !state[g].length; });
    if (missing.length) {
      out.innerHTML = '<p class="pk-note">Ответьте на вопросы выше — не хватает ' +
        missing.length + '.</p>';
      return;
    }
    var rows = Object.keys(data.modules).map(function (key, i) {
      var m = data.modules[key] || {};
      var tags = m.tags || [];
      var score = 0, groupsHit = 0, matched = [];
      groups.forEach(function (g) {
        var want = state[g] || [];
        var hitTags = want.filter(function (t) {
          return tags.indexOf(t) >= 0 && matched.indexOf(t) < 0;
        });
        if (hitTags.length) groupsHit += 1;
        score += hitTags.length;
        matched = matched.concat(hitTags);
      });
      return {key: key, title: m.title || key, why: m.why || '',
              score: score, groupsHit: groupsHit, matched: matched,
              extra: tags.filter(function (t) { return matched.indexOf(t) < 0; }).slice(0, 3),
              order: i};
    });
    rows.sort(function (a, b) {
      return b.groupsHit - a.groupsHit || b.score - a.score || a.order - b.order;
    });
    var answered = answeredGroups().length;
    var full = rows.filter(function (r) { return r.groupsHit === answered; });
    if (!full.length) {
      out.innerHTML = '<p class="pk-note pk-note-empty">Точного попадания нет. Ниже — модули, которые закрывают больше всего ваших ответов.</p>' +
        rows.slice(0, 3).map(function (r) { return card(r, 'закрывает ' + r.groupsHit + ' из ' + answered + ' ответов'); }).join('') +
        chain();
      clampResults(out);
      return;
    }
    out.innerHTML = '<p class="pk-note">Подошло ' + full.length + ' — показаны все ' +
      full.length + '.</p>' +
      full.map(function (r) {
        var label = 'закрывает ' + r.groupsHit + ' из ' + answered + ' ответов';
        return card(r, label);
      }).join('');
    clampResults(out);
  }

  Array.prototype.forEach.call(root.querySelectorAll('.pk-opt'), function (btn) {
    btn.addEventListener('click', function () {
      var g = btn.getAttribute('data-group');
      Array.prototype.forEach.call(root.querySelectorAll('.pk-opt[data-group="' + g + '"]'), function (b) {
        b.setAttribute('aria-pressed', b === btn ? 'true' : 'false');
      });
      state[g] = (btn.getAttribute('data-tags') || '').split(',').filter(Boolean);
      updateProgress();
    });
  });

  var go = root.querySelector('.pk-go');
  if (go) go.addEventListener('click', pick);

  var reset = root.querySelector('.pk-reset');
  if (reset) reset.addEventListener('click', function () {
    state = {};
    Array.prototype.forEach.call(root.querySelectorAll('.pk-opt'), function (b) {
      b.setAttribute('aria-pressed', 'false');
    });
    out.innerHTML = data.example ? '<p class="pk-note">' + esc(data.example) + '</p>' : '';
    updateProgress();
  });

  updateProgress();
})();
</script>"""


def load(data_path=None):
    path = data_path or DATA
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _options_html(q):
    opts = []
    for o in q.get("options", []):
        tags = ",".join(o.get("tags", []))
        opts.append(
            '<button type="button" class="pk-opt" data-group="%s" data-tags="%s" '
            'aria-pressed="false">%s</button>'
            % (html.escape(q["id"], quote=True), html.escape(tags, quote=True),
               html.escape(o.get("label", o.get("id", ""))))
        )
    return "\n".join(opts)


def _start_html(data, product=None):
    """Содержимое блока результата до первого ответа: пример, типовой путь
    программы и типовые последовательности модулей из data/use-cases.json."""
    parts = []
    example = (data.get("example") or "").strip()
    if example:
        parts.append('<p class="pk-note">' + html.escape(example) + "</p>")
    base_dir = os.path.dirname(DATA)
    if product:
        try:
            with open(os.path.join(base_dir, "flows.json"), encoding="utf-8") as f:
                flow = json.load(f).get(product) or {}
        except (OSError, ValueError):
            flow = {}
        steps = [s.get("t", "") for s in flow.get("steps", []) if s.get("t")]
        if len(steps) >= 3:
            parts.append('<p class="pk-note">Обычный путь: ' +
                         " \u2192 ".join(html.escape(s) for s in steps) + "</p>")
    cases_path = os.path.join(os.path.dirname(DATA), "use-cases.json")
    try:
        with open(cases_path, encoding="utf-8") as f:
            cases = json.load(f).get("cases", [])
    except (OSError, ValueError):
        cases = []
    known = {}
    for key, m in (data.get("modules") or {}).items():
        known[key.split("/")[-1]] = m.get("title") or key
    rows = []
    for c in cases:
        steps = [s for s in c.get("steps", []) if s.get("id") in known]
        if len(steps) < 2:
            continue
        chain = " \u2192 ".join(html.escape(known[s["id"]]) for s in steps)
        rows.append('<li><b>%s</b> \u2014 %s</li>' % (html.escape(c.get("title", "")), chain))
        if len(rows) == 3:
            break
    if rows:
        parts.append('<div class="pk-cases"><p class="pk-cases-title">Как это обычно делают:</p><ul>'
                     + "".join(rows) + "</ul></div>")
    return "".join(parts)


def picker_block(data_path=None, product=None, head_title=None, level=2):
    """HTML-блок подбора модуля; "" если данных нет или они битые.

    product подставляет данные программы, head_title — заголовок секции:
    один и тот же блок стоит и на главной (вкладками), и на странице программы.
    """
    if data_path is None and product:
        data_path = data_path_for(product)
    try:
        data = load(data_path)
    except (OSError, ValueError):
        return ""
    if not data.get("questions") or not data.get("modules"):
        return ""

    suffix = "-" + product if product else ""
    questions = []
    for i, q in enumerate(data["questions"], 1):
        questions.append(
            '<fieldset class="pk-q">\n'
            '<legend>%d. %s</legend>\n'
            '<div class="pk-opts">\n%s\n</div>\n'
            '</fieldset>' % (i, html.escape(q.get("q", q["id"])), _options_html(q))
        )

    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return (
        '<section class="picker" id="picker' + suffix + '" aria-labelledby="pk-title' + suffix + '">\n'
        + STYLE + "\n"
        + f'<h{level} id="pk-title' + suffix + '">' + (head_title or "Подобрать модуль для расчёта") + f'</h{level}>\n'
        '<p class="pk-lead">Ответьте на два вопроса — покажем все подходящие инструменты '
        'и по одной фразе, почему каждый подходит. Третий — про допущения, его можно пропустить.</p>\n'
        '<form class="pk-form" onsubmit="return false">\n'
        + "\n".join(questions) + "\n"
        '<div class="pk-actions">\n'
        '<button type="button" class="pk-btn pk-go" aria-disabled="true" disabled>Подобрать</button>\n'
        '<button type="button" class="pk-btn pk-btn-ghost pk-reset" aria-disabled="true" disabled>Сбросить</button>\n'
        '<span class="pk-progress" aria-hidden="true">отвечено 0 из 3</span>\n'
        '</div>\n'
        '</form>\n'
        '<div class="pk-result" role="region" aria-label="Результат подбора" '
        'aria-live="polite" aria-atomic="true">' + _start_html(data, product) + '</div>\n'
        '<script type="application/json" class="picker-data" data-pick="' + (product or '') +
        '" id="picker-data' + suffix + '">' + payload + '</script>\n'
        + JS.replace('<script>', '<script data-pick="' + (product or '') + '">') + "\n"
        '</section>'
    )


if __name__ == "__main__":
    print(picker_block())
