"""Интерактив на главной: макет Workbench с ячейками и вьюпорт Mechanical.

Разметка собирается здесь; поведение — site/assets/viewport.js.
"""
import json
import os

from mockups import MOCK_BADGE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")


def _cells():
    path = os.path.join(DATA, "workbench-cells.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f).get("cells", {})


def workbench_mock_html(esc):
    cells = _cells()
    if not cells:
        return ""
    order = cells.get("_order") or [k for k in cells if not k.startswith("_")]
    tiles = []
    for cid in order:
        c = cells.get(cid)
        if not isinstance(c, dict):
            continue
        tiles.append(
            f'<button class="wb-cell" data-cell="{esc(cid)}" type="button">'
            f'<span class="wb-cell-name">{esc(c.get("name", cid))}</span>'
            f'<span class="wb-cell-state">{esc(c.get("state", ""))}</span></button>')
    return f"""<p class="small muted mk-note">Схема окна Workbench, не снимок экрана: подписи и числа условные.</p>
<div class="wb-mock" id="wb-mock" role="group" aria-label="Макет окна ANSYS Workbench">
 <div class="wb-toolbox" role="group" aria-label="Toolbox: список систем, макет">
  <div class="wb-head">Toolbox</div>
  <div class="wb-group">Analysis Systems</div>
  <div class="wb-item">Static Structural</div><div class="wb-item">Modal</div>
  <div class="wb-item">Steady-State Thermal</div><div class="wb-item">Fluid Flow (Fluent)</div>
  <div class="wb-group">Component Systems</div>
  <div class="wb-item">Engineering Data</div><div class="wb-item">Geometry</div>
  <div class="wb-item">Mesh</div><div class="wb-item">Results</div>
 </div>
 <div class="wb-schematic" role="group" aria-label="Project Schematic, макет">
  <div class="wb-head">Project Schematic {MOCK_BADGE}</div>
  <div class="wb-cells">{"".join(tiles)}</div>
  <div class="wb-messages" role="group" aria-label="Messages, макет">
   <div class="wb-msg">Информация: система готова к обновлению.</div>
  </div>
 </div>
 <aside class="wb-side" id="wb-side" hidden>
  <div class="wb-side-title"></div><div class="wb-side-body"></div>
  <button class="icon-btn wb-side-close" type="button" aria-label="Закрыть">×</button>
 </aside>
</div>"""


def wb_cells_json():
    """Данные ячеек для боковой панели (window.ATLAS_WB_CELLS)."""
    cells = _cells()
    out = {}
    for cid, c in cells.items():
        if not isinstance(c, dict):
            continue
        out[cid] = {"name": c.get("name", cid), "state": c.get("state", ""),
                    "what": c.get("what", ""), "check": c.get("check", [])}
    return json.dumps(out, ensure_ascii=False)


def viewport_html(esc):
    """Макет 2D-вьюпорта Mechanical. На страницы атласа больше не выводится:
    кривой canvas убран со страницы products/ansys.html (F1, 08.12). Функция
    оставлена как готовая разметка для отдельного стенда; viewport.js/css на
    месте и не подключаются ни на одной странице атласа."""
    return """<div class="mvp" id="mvp" data-model="plate-200x60x6" data-mesh="40x10" data-hole="12">
 <div class="mvp-head"><b>Эквивалентное напряжение σэкв, МПа (по Мизесу) — консольная пластина</b>
   <span class="muted">вращайте мышью · нагрузка и масштаб деформации — ползунками</span></div>
  <div class="mvp-stage">
   <canvas id="mvp-canvas" width="900" height="460" role="img"
    aria-label="Вращаемая модель консольной пластины 200 на 60 на 6 мм с отверстием 12 мм и полем эквивалентных напряжений σэкв по Мизесу от 0 до 373 МПа по шкале 0…400 МПа"></canvas>
  <div class="mvp-probe-panel" id="mvp-probe-panel" hidden>
   <div class="mvp-probe-row"><span>σ</span><b id="mvp-probe-s">—</b></div>
   <div class="mvp-probe-row"><span>координаты</span><b id="mvp-probe-xy">—</b></div>
   <div class="mvp-probe-row"><span>от закрепления</span><b id="mvp-probe-d">—</b></div>
  </div>
 </div>
 <div class="mvp-tools">
  <button class="chip on" data-view="iso" type="button" aria-pressed="true">Iso</button>
  <button class="chip" data-view="front" type="button" aria-pressed="false">Front</button>
  <button class="chip" data-view="top" type="button" aria-pressed="false">Top</button>
  <label class="mvp-scale">Масштаб деформации
   <input id="mvp-deform" type="range" min="0" max="50" value="10" step="1">
   <span class="mvp-mult" id="mvp-mult">×10</span></label>
  <label class="mvp-scale mvp-load" id="mvp-load-label"><span id="mvp-load-name">Сила, Н</span>
   <input id="mvp-load" type="range" min="20" max="240" step="5" value="120">
   <span class="mvp-mult" id="mvp-load-v">120 Н</span></label>
  <button class="chip" id="mvp-probe" type="button" aria-pressed="false">Проба: включить</button>
  <span class="mvp-readout" id="mvp-readout">проба выключена</span>
 </div>
</div>"""
