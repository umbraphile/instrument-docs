"""Макеты окон трёх программ из реальных иконок.

Каждый макет — HTML-фрагмент с встроенным SVG. Числа и геометрия условные:
это схема интерфейса, а не скриншот.
"""
import html
import math


MOCK_BADGE = ('<span class="mock-badge" title="Схема интерфейса, не снимок экрана" style="margin-left:8px;padding:1px 7px;border-radius:999px;border:1px solid var(--line);font-size:10px;line-height:16px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);white-space:nowrap">макет</span>')


def esc(s):
    return html.escape(str(s), quote=True)


def img(ref, base, size=16):
    return f'<img src="{base}assets/icons/{esc(ref)}" width="{size}" height="{size}" alt="">'


def ansys_mock(base, ic):
    # сетка пластины с отверстием: треугольники, цвет по «напряжению»
    polys = []
    w, h = 420, 230
    cols, rows = 21, 12
    dx, dy = w / cols, h / rows
    cx, cy, r = w * 0.32, h * 0.5, 26
    for i in range(cols):
        for j in range(rows):
            x0, y0 = i * dx, j * dy
            pts = [(x0, y0), (x0 + dx, y0), (x0 + dx, y0 + dy), (x0, y0 + dy)]
            mx, my = x0 + dx / 2, y0 + dy / 2
            if (mx - cx) ** 2 + (my - cy) ** 2 < (r + 4) ** 2:
                continue
            d = math.hypot(mx - cx, my - cy)
            k = max(0.0, min(1.0, (r + 70 - d) / 70))
            if k > .66:
                col = "#e8552d"
            elif k > .33:
                col = "#e8b32d"
            else:
                col = "#3fae6a"
            tri1 = f'<polygon points="{pts[0][0]},{pts[0][1]} {pts[1][0]},{pts[1][1]} {pts[3][0]},{pts[3][1]}" fill="{col}" stroke="#0e1117" stroke-width=".6"/>'
            tri2 = f'<polygon points="{pts[1][0]},{pts[1][1]} {pts[2][0]},{pts[2][1]} {pts[3][0]},{pts[3][1]}" fill="{col}" stroke="#0e1117" stroke-width=".6"/>'
            polys.append(tri1 + tri2)
    hole = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#0d1117" stroke="#2a3441" stroke-width="1"/>'
    legend = "".join(
        f'<rect x="{330+i*18}" y="206" width="18" height="7" fill="{c}"/>'
        for i, c in enumerate(["#3fae6a", "#7fc05a", "#e8b32d", "#e8552d"])
    )
    tree = [("Project", 0), ("Model", 1), ("Geometry", 2), ("Mesh", 2), ("Static Structural", 2),
            ("Engineering Data", 2), ("Solution", 3), ("Equivalent Stress", 4)]
    tree_html = "".join(
        f'<div class="mk-row" style="padding-left:{8+lvl*13}px">'
        f'<span class="mk-dot"></span>{esc(t)}</div>' for t, lvl in tree
    )
    return f"""<div class="winmock app-mock" role="group" aria-label="Макет окна ANSYS Mechanical">
     <div class="wm-title">{img("ansys/icon_NewStaticStructural_48x48.png", base)}<b>ANSYS Mechanical 2024 R1</b>
  <span class="muted" style="margin-left:auto">Static Structural · консольная пластина</span>{MOCK_BADGE}</div>
 <div class="wm-tabs"><div class="wm-tab active">Главная</div><div class="wm-tab">Модель</div>
  <div class="wm-tab">Решение</div><div class="wm-tab">Результаты</div></div>
 <div class="mk-body">
  <div class="mk-tree" role="group" aria-label="Дерево модели"><div class="mk-tree-h">Outline</div>{tree_html}</div>
  <div class="mk-view" role="group" aria-label="Поле результата"><svg viewBox="0 0 420 230" width="100%" style="display:block;border-radius:6px;background:#0b0f14">
   {''.join(polys)}{hole}{legend}
   <text x="8" y="224" fill="#aab8c6" font-size="10">Equivalent (von-Mises) Stress, MPa</text>
   <text x="398" y="212" fill="#e6edf3" font-size="10" text-anchor="end">186.4 max</text>
   <text x="398" y="224" fill="#8b98a8" font-size="9" text-anchor="end">0.02 min</text>
  </svg></div>
  <div class="mk-det" role="group" aria-label="Свойства сетки"><div class="mk-tree-h">Details of «Mesh»</div>
   <div class="mk-kv"><span>Element Size</span><b>4 мм</b></div>
   <div class="mk-kv"><span>Relevance</span><b>80</b></div>
   <div class="mk-kv"><span>Nodes</span><b>38 214</b></div>
   <div class="mk-kv"><span>Elements</span><b>19 106</b></div>
   <div class="mk-kv"><span>Solver</span><b>MAPDL</b></div>
  </div>
 </div>
 <div class="mk-status" role="status">Готово · 2 мин 14 с · Units: mm, N, MPa</div>
</div>"""


def kicad_mock(base, ic):
    board = '<rect x="70" y="30" width="250" height="150" rx="4" fill="#0d2b1f" stroke="#8fbf9f" stroke-width="1"/>'
    tracks = "".join(
        f'<path d="{d}" fill="none" stroke="#d05a3a" stroke-width="2.2"/>' for d in [
            "M 107 64 L 140 64 L 140 88 L 150 88",
            "M 163 88 L 163 120 L 230 120",
            "M 265 70 L 265 56 L 292 56",
            "M 112 120 L 112 136 L 100 136",
        ]
    )
    pads = []
    for i in range(5):
        for j in range(2):
            pads.append(f'<rect x="{100+i*28}" y="{60+j*60}" width="14" height="9" rx="2" fill="#c9c9c9"/>')
    comps = [
        (150, 88, 46, 34, "#1b2430", "U1"),
        (250, 70, 30, 22, "#1b2430", "C3"),
        (100, 128, 24, 14, "#1b2430", "R7"),
    ]
    comp_html = "".join(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="{c}" stroke="#9aa4b2" stroke-width=".8"/>'
        f'<text x="{x+w/2}" y="{y+h/2+3}" fill="#cfd6df" font-size="8" text-anchor="middle">{lbl}</text>'
        for x, y, w, h, c, lbl in comps
    )
    return f"""<div class="winmock app-mock" role="group" aria-label="Макет окна редактора плат KiCad">
     <div class="wm-title"><img src="{base}assets/logos/kicad.png" width="16" height="16" alt=""><b>PCB Editor — KiCad 9.0.3</b>
  <span class="muted" style="margin-left:auto">sensor_board · 2 слоя · 1.6 мм</span>{MOCK_BADGE}</div>
 <div class="mk-toolbar">{''.join(img(p, base, 20) for p in [
    "kicad/add_tracks_48.png", "kicad/add_via_48.png" if ic("kicad/add_via_48.png") else "kicad/add_tracks_48.png",
    "kicad/add_zone_48.png",
    "kicad/module_48.png", "kicad/drc_48.png", "kicad/plot_48.png"])}</div>
 <div class="mk-body">
  <div class="mk-tree" role="group" aria-label="Проект и слои платы"><div class="mk-tree-h">Проект</div>
   <div class="mk-row">sensor.kicad_sch</div>
   <div class="mk-row">sensor.kicad_pcb</div>
   <div class="mk-row">board.step</div>
   <div class="mk-row">gerbers/</div>
   <div class="mk-tree-h" style="margin-top:12px">Слои</div>
   <div class="mk-row">F.Cu · сигнал</div><div class="mk-row">B.Cu · земля</div>
   <div class="mk-row">F.Silkscreen</div><div class="mk-row">Edge.Cuts</div>
  </div>
  <div class="mk-view" role="group" aria-label="Поле платы в редакторе"><svg viewBox="0 0 390 210" width="100%" style="display:block;border-radius:6px;background:#0b0f14">
   <defs><pattern id="grid" width="10" height="10" patternUnits="userSpaceOnUse">
    <path d="M10 0H0V10" fill="none" stroke="#16202b" stroke-width=".5"/></pattern></defs>
   <rect width="390" height="210" fill="url(#grid)"/>
   {board}{tracks}{''.join(pads)}{comp_html}
   <text x="8" y="202" fill="#8b98a8" font-size="9">Edge.Cuts · 100 × 60 мм · F.Cu / B.Cu</text>
  </svg></div>
  <div class="mk-det" role="group" aria-label="Проверка DRC"><div class="mk-tree-h">DRC</div>
   <div class="mk-kv"><span>Нарушений</span><b>0</b></div>
   <div class="mk-kv"><span>Непроведённых</span><b>0</b></div>
   <div class="mk-kv"><span>Мин. зазор</span><b>0.20 мм</b></div>
   <div class="mk-kv"><span>Ширина 1 А</span><b>0.5 мм</b></div>
  </div>
 </div>
 <div class="mk-status" role="status">Готово · DRC пройден · 2 слоя</div>
</div>"""


def knime_mock(base, ic):
    nodes = [
        ("Excel Reader", "knime/org_knime_ext_poi_node_readsheets_xlssheetreader_png.png", 20, 66),
        ("Missing Value", "knime/org_knime_base_node_preproc_missingval_missing_png.png", 170, 40),
        ("Joiner", "knime/org_knime_base_node_preproc_join_joiner_png.png", 170, 130),
        ("Decision Tree", "knime/org_knime_base_node_mine_decisiontree2_learner_dectree_png.png", 320, 86),
        ("Scorer", "knime/org_knime_base_node_mine_scorer_scorer_png.png", 470, 86),
    ]
    fallback = "knime/org_knime_base_node_preproc_missingval_missing_png.png"
    boxes = ""
    for name, ref, x, y in nodes:
        r = ref if ic(ref) else fallback
        boxes += (f'<div class="kn-node" style="left:{x}px;top:{y}px">{img(r, base, 20)}'
                  f'<span>{esc(name)}</span></div>')
    links = [(60, 78, 170, 78), (60, 92, 110, 92), (110, 92, 110, 140), (110, 140, 170, 140),
             (230, 52, 270, 52), (270, 52, 270, 98), (270, 98, 320, 98),
             (230, 142, 320, 142), (320, 142, 320, 110), (390, 98, 470, 98)]
    paths = "".join(
        f'<path d="M {x1} {y1} C {x1+30} {y1}, {x2-30} {y2}, {x2} {y2}" fill="none" stroke="#5f6b7a" stroke-width="1.6"/>'
        for x1, y1, x2, y2 in links)
    return f"""<div class="winmock app-mock" role="group" aria-label="Макет окна KNIME">
     <div class="wm-title">{img("knime/org_knime_ext_poi_node_readsheets_xlssheetreader_png.png", base)}<b>KNIME Analytics Platform 5.12.1</b>
  <span class="muted" style="margin-left:auto">workflow: испытания_опоры</span>{MOCK_BADGE}</div>
 <div class="wm-tabs"><div class="wm-tab active">Редактор</div><div class="wm-tab">Описание</div>
  <div class="wm-tab">Переменные</div></div>
 <div class="mk-body" style="grid-template-columns:200px 1fr">
  <div class="mk-tree"><div class="mk-tree-h">KNIME Explorer</div>
   <div class="mk-row">LOCAL</div><div class="mk-row" style="padding-left:20px">испытания_опоры</div>
   <div class="mk-row" style="padding-left:20px">стенд_фильтрация</div>
   <div class="mk-row" style="padding-left:20px">водород_модель</div>
   <div class="mk-tree-h" style="margin-top:12px">Описание узла</div>
   <div class="mk-kv"><span>Строк</span><b>1 284</b></div>
   <div class="mk-kv"><span>Признаков</span><b>12</b></div>
   <div class="mk-kv"><span>Ошибки</span><b>0</b></div>
  </div>
  <div class="mk-view" tabindex="0" role="group" aria-label="Макет дерева узлов KNIME: прокрутите или используйте стрелки" style="background:#0b0f14;border-radius:6px;overflow-x:auto">
   <div style="position:relative;width:600px;height:220px">
    <svg width="600" height="220" viewBox="0 0 600 220" style="position:absolute;inset:0">{paths}</svg>
    {boxes}
   </div>
  </div>
 </div>
 <div class="mk-status">Выполнено · 5 узлов · 1.8 с</div>
</div>"""


def mockup(product, base, ic):
    if product == "ansys":
        return ansys_mock(base, ic)
    if product == "kicad":
        return kicad_mock(base, ic)
    return knime_mock(base, ic)
