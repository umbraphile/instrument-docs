"""Генератор объясняющих схем к модулям атласа.

Один модуль — одна схема, объясняющая суть инструмента, а не украшение.
Схема выбирается по архетипу (поле, тепло, течение, формы колебаний, сетка,
цепь, разрез платы, поток данных, электромагнетизм, оптика, блок), а числа и
подписи берутся из данных самого модуля (purpose/example/facts).

Запуск:
    python3 tools/gen_diagrams.py            # сгенерировать все схемы
    python3 tools/gen_diagrams.py --check    # только проверить готовые файлы
    python3 tools/gen_diagrams.py --only ansys/static-structural

Куда пишет:
    site/assets/diagrams/gen/<product>-<id>.svg
    data/diagrams/generated.json
"""
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SITE = os.environ.get("ATLAS_SITE") or os.path.join(ROOT, "site")
OUT_SVG = os.path.join(SITE, "assets", "diagrams", "gen")
OUT_JSON = os.path.join(DATA, "diagrams", "generated.json")

W, H = 640, 300
BG = "#0f1319"
FG = "#e6edf3"
DIM = "#98a8b8"
LINE = "#2a3746"
ACCENT = {"ansys": "#ffb71b", "kicad": "#2a9df4", "knime": "#f5d000"}

# Средняя ширина знака при font-size=12: 6.2 px (кириллица, Segoe UI).
CHAR_W = 6.2 / 12.0


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def tw(text, size=12):
    """Оценка ширины строки: bbox ≈ 6.2 px на символ при 12 px."""
    return len(text) * CHAR_W * size


def fit(text, maxw, size=12):
    """Обрезает строку под ширину maxw по той же оценке 6.2 px/символ."""
    if tw(text, size) <= maxw:
        return text
    n = int(maxw / (CHAR_W * size))
    if n <= 1:
        return "…"
    cut = text[:max(n - 1, 1)].rstrip(" ,:;—-")
    return cut + "…"


def wrap(text, maxw, size=11, max_lines=2):
    """Разбивает подпись на строки по словам; многоточие только в последней."""
    words = str(text).split()
    lines, cur = [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        if not cur or tw(cand, size) <= maxw:
            cur = cand
            continue
        lines.append(cur)
        cur = w
        if len(lines) == max_lines:
            break
    if cur:
        if len(lines) < max_lines:
            lines.append(cur)
        else:
            lines[-1] = fit(lines[-1] + " " + cur, maxw, size)
    return [fit(l, maxw, size) for l in lines[:max_lines]]


def first_sentence(text, maxw, size=11, max_lines=1):
    """Первое предложение (или первая часть до двоеточия) — для подвала схемы."""
    t = (text or "").strip()
    if not t:
        return ""
    head = t.split(":")[0].strip()
    if 40 <= len(head) < len(t) - 10:
        return head
    for sep in ("。", ". ", "; ", " — "):
        i = t.find(sep)
        if 0 < i < 150:
            t = t[:i + (1 if sep == ". " else 0)]
            break
    return t


class Svg:
    """Собирает SVG и ведёт реестр текстовых боксов для проверки наложений."""

    def __init__(self, key, title, subtitle, note=""):
        self.key = key
        self.parts = []
        self.texts = []
        self.add(f'<rect x="0" y="0" width="{W}" height="{H}" rx="10" fill="{BG}"/>')
        self.text(24, 28, fit(title, 592, 15), 15, weight="600")
        if subtitle:
            self.text(24, 48, fit(subtitle, 580, 11), 11, fill=DIM)
        self.add(f'<line x1="24" y1="58" x2="616" y2="58" stroke="{LINE}"/>')
        self.note = note

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, size=12, anchor="start", fill=FG, weight=None,
             opacity=None, maxw=None):
        s = s.strip()
        if not s:
            raise ValueError(f"{self.key}: пустая подпись")
        if maxw:
            s = fit(s, maxw, size)
        if size < 11:
            raise ValueError(f"{self.key}: font-size {size} < 11: {s}")
        w = tw(s, size)
        x0 = x if anchor == "start" else (x - w / 2 if anchor == "middle" else x - w)
        self.texts.append({"x": x0, "y": y - 0.78 * size, "w": w, "h": size, "s": s})
        attrs = [f'x="{x:g}"', f'y="{y:g}"', f'font-size="{size:g}"', f'fill="{fill}"',
                 'font-family="Segoe UI, Arial, sans-serif"']
        if anchor != "start":
            attrs.append(f'text-anchor="{anchor}"')
        if weight:
            attrs.append(f'font-weight="{weight}"')
        if opacity is not None:
            attrs.append(f'opacity="{opacity}"')
        self.add("<text " + " ".join(attrs) + ">" + esc(s) + "</text>")

    def para(self, x, y, s, maxw, size=11, anchor="start", fill=FG, weight=None,
             max_lines=2, lead=13):
        """Абзац в 1–2 строки: y — базовая линия первой строки."""
        lines = wrap(s, maxw, size, max_lines)
        for i, ln in enumerate(lines):
            self.text(x, y + i * lead, ln, size, anchor=anchor, fill=fill,
                      weight=weight, maxw=maxw)
        return len(lines)

    def footer(self, s, size=11):
        self.text(24, 284, fit(s, 592, size), size, fill="#8b9aab")

    def footer2(self, s, size=11):
        """Подвал в две строки — для длинных purpose-подписей."""
        for i, ln in enumerate(wrap(s, 592, size, 2)):
            self.text(24, 268 + i * 16, ln, size, fill="#8b9aab", maxw=592)

    def svg(self):
        body = "\n".join(self.parts)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
                f'width="{W}" height="{H}" role="img" aria-label="{esc(self.key)}">\n'
                f'<title>{esc(self.key)}</title>\n{body}\n</svg>')

    def check(self):
        """Наложения текстов и выход за поле — грубая, но полезная проверка."""
        bad = []
        for t in self.texts:
            if t["x"] < 4 or t["x"] + t["w"] > W - 4 or t["y"] < 2 or t["y"] + t["h"] > H - 2:
                bad.append(f'за полем: {t["s"]!r} ({t["x"]:.0f},{t["y"]:.0f})')
        for i, a in enumerate(self.texts):
            for b in self.texts[i + 1:]:
                if (a["x"] < b["x"] + b["w"] - 1 and b["x"] < a["x"] + a["w"] - 1 and
                        a["y"] < b["y"] + b["h"] - 1 and b["y"] < a["y"] + a["h"] - 1):
                    bad.append(f'наложение: {a["s"]!r} / {b["s"]!r}')
        return bad


# --------------------------------------------------------------------------
# Числа из данных модуля
# --------------------------------------------------------------------------

UNITS = ["В/мм", "В/м", "А/м", "кДж/кг", "кг/с", "м/с", "ГГц", "МГц", "кГц", "Гц",
         "ГПа", "МПа", "кПа", "Па", "мТл", "Тл", "кВт", "Вт", "кН", "Н", "мкм",
         "нм", "мм", "мс", "с", "мин", "К", "°C", "°", "В", "А", "%", "дБ",
         "пФ", "Ом", "м"]
_UNIT_RE = "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True))
NUM_RE = re.compile(r"(?<![\d.,])(-?\d+(?:[.,]\d+)?)\s*(" + _UNIT_RE + r")(?![\w/])")

PREF = {
    "field": ["МПа", "ГПа", "кПа", "Па"],
    "thermal": ["К", "°C", "Вт", "кВт"],
    "flow": ["кПа", "МПа", "Па"],
    "modal": ["Гц", "кГц", "МГц"],
    "mesh": ["мм", "мкм", "м"],
    "circuit": ["Гц", "кГц", "МГц", "Ом", "пФ", "В", "А", "мм"],
    "stackup": ["мм", "мкм"],
    "em": ["Тл", "мТл", "В/м", "В/мм", "А/м", "МГц", "ГГц", "В"],
    "optics": ["мкм", "нм", "ГГц", "%"],
    "dataflow": ["%"],
    "cascade": ["м/с", "мм", "кг/с"],
    "df_join": ["%"], "df_chart": ["%"], "df_scatter": ["%"],
    "df_tree": ["%"], "df_io": ["%"], "df_filter": ["%"],
    "block": None,
}


def _valid(num):
    digits = num.replace(",", "").replace(".", "").lstrip("-")
    if len(digits) > 1 and digits.startswith("0"):
        return False          # обрывки вида «000» из форматированных чисел
    return True


def pick_number(example_result, kind, purpose=""):
    """Первое число с единицей из example.result, подходящее архетипу."""
    text = example_result or ""
    found = [(m.group(1), m.group(2)) for m in NUM_RE.finditer(text) if _valid(m.group(1))]
    pref = PREF.get(kind)
    if pref is None:
        return found[0] if found else None
    for unit in pref:
        for num, u in found:
            if u == unit:
                return (num, u)
    return None


def table_shape(example_result):
    """«40 000 × 6» / «24 000 строк» → форма таблицы для потока данных."""
    text = example_result or ""
    m = re.search(r"(\d{1,3}(?:[  ]\d{3})+|\d{3,})\s*[×x]\s*(\d+)", text)
    if m:
        return (m.group(1).strip(), m.group(2))
    m = re.search(r"(\d{1,3}(?:[  ]\d{3})+|\d{3,})\s*строк", text)
    if m:
        return (m.group(1).strip(), None)
    return None


# --------------------------------------------------------------------------
# Архетипы
# --------------------------------------------------------------------------

def grad_id(key):
    return "g" + re.sub(r"[^a-z0-9]", "", key.lower())


def draw_field(s, ctx):
    gid = grad_id(ctx["key"])
    s.add(f'<defs><radialGradient id="{gid}" gradientUnits="userSpaceOnUse" '
          f'cx="300" cy="152" r="230">'
          '<stop offset="0" stop-color="#ff6b45"/>'
          '<stop offset="0.22" stop-color="#f6ad55"/>'
          '<stop offset="0.5" stop-color="#3f78ad"/>'
          '<stop offset="1" stop-color="#1c3450"/></radialGradient>'
          f'<clipPath id="{gid}c"><path d="M64,84 H286 A14,14 0 0 1 300,98 V152 H372 '
          'V226 H64 Z"/></clipPath></defs>')
    s.add(f'<rect x="64" y="84" width="308" height="142" fill="url(#{gid})" '
          f'clip-path="url(#{gid}c)"/>')
    s.add('<path d="M64,84 H286 A14,14 0 0 1 300,98 V152 H372 V226 H64 Z" '
          'fill="none" stroke="#d6e2ee" stroke-width="2"/>')
    s.add('<circle cx="300" cy="152" r="5" fill="#ff5c5c" stroke="#ffffff" stroke-width="1.5"/>')
    s.add('<circle cx="300" cy="152" r="26" fill="none" stroke="#ff8a80" '
          'stroke-width="1.2" stroke-dasharray="4 4"/>')
    s.add('<line x1="308" y1="145" x2="430" y2="112" stroke="#ffb3a7" stroke-width="1.2"/>')
    stress = ctx["num"]
    s.text(436, 108, "σmax " + (f"{stress[0]} {stress[1]}" if stress else "—"), 14,
           weight="600", fill="#ffd0c4", maxw=190)
    s.text(436, 128, "концентратор", 12, fill="#ffb3a7", maxw=190)
    s.text(436, 146, "отсюда пойдёт трещина", 11, fill=DIM, maxw=190)
    # легенда
    s.add(f'<defs><linearGradient id="{gid}l" x1="0" x2="1">'
          '<stop offset="0" stop-color="#1c3450"/>'
          '<stop offset="0.45" stop-color="#3f78ad"/>'
          '<stop offset="0.75" stop-color="#f6ad55"/>'
          '<stop offset="1" stop-color="#ff6b45"/></linearGradient></defs>')
    s.add(f'<rect x="64" y="244" width="140" height="9" fill="url(#{gid}l)"/>')
    s.text(64, 270, "0", 11, fill=DIM)
    s.text(204, 270, "σ, МПа →", 11, fill=DIM)
    s.add('<line x1="64" y1="253" x2="204" y2="253" stroke="#3a4a5c" stroke-width="0.8"/>')
    s.footer("Напряжение по Мизесу: цвет — запас, точка — место, где деталь начинает течь")


def draw_thermal(s, ctx):
    s.add('<rect x="64" y="116" width="100" height="72" rx="4" fill="#7a3b22" '
          'stroke="#f0a060" stroke-width="1.8"/>')
    s.add('<rect x="284" y="92" width="42" height="120" fill="#2b3a4a" '
          'stroke="#7d9db8" stroke-width="1.8"/>')
    s.add('<rect x="484" y="116" width="100" height="72" rx="4" fill="#17415a" '
          'stroke="#4fa3c7" stroke-width="1.8"/>')
    for y in (138, 170):
        s.add(f'<line x1="166" y1="{y}" x2="278" y2="{y}" stroke="#f0a060" stroke-width="2"/>')
        s.add(f'<polygon points="278,{y} 268,{y-5} 268,{y+5}" fill="#f0a060"/>')
        s.add(f'<line x1="330" y1="{y}" x2="478" y2="{y}" stroke="#4fa3c7" stroke-width="2"/>')
        s.add(f'<polygon points="478,{y} 468,{y-5} 468,{y+5}" fill="#4fa3c7"/>')
    s.text(114, 108, "источник", 12, anchor="middle", maxw=104)
    s.text(114, 206, "P, Вт", 11, anchor="middle", fill=DIM)
    s.text(534, 108, "сток", 12, anchor="middle", maxw=104)
    s.text(534, 206, "радиатор, корпус", 11, anchor="middle", fill=DIM, maxw=104)
    s.text(305, 226, "стенка δ", 11, anchor="middle", maxw=90)
    s.add('<line x1="284" y1="82" x2="326" y2="82" stroke="#7d9db8" stroke-width="1.2"/>')
    s.add('<line x1="284" y1="78" x2="284" y2="86" stroke="#7d9db8" stroke-width="1.2"/>')
    s.add('<line x1="326" y1="78" x2="326" y2="86" stroke="#7d9db8" stroke-width="1.2"/>')
    temp = ctx["num"]
    s.text(64, 92, "T₁ " + (f"{temp[0]} {temp[1]}" if temp else "?"), 14, weight="600",
           fill="#ffcfae", maxw=150)
    s.text(412, 92, "T₂ < T₁", 14, weight="600", fill="#9fd6ee", maxw=150)
    s.text(218, 132, "тепло", 11, fill=DIM, maxw=60)
    s.footer("Тепло идёт от источника к стоку: R = δ/λ, Q = (T₁ − T₂)/R, ΔT = Q·R")


def draw_flow(s, ctx):
    top = "M64,104 H250 L290,132 H350 L390,104 H576"
    bot = "M64,196 H250 L290,168 H350 L390,196 H576"
    s.add(f'<path d="{top}" fill="none" stroke="#8fb6d6" stroke-width="2"/>')
    s.add(f'<path d="{bot}" fill="none" stroke="#8fb6d6" stroke-width="2"/>')
    s.add('<path d="M64,104 V196" stroke="#8fb6d6" stroke-width="2"/>')
    s.add('<path d="M576,104 V196" stroke="#8fb6d6" stroke-width="2"/>')
    for d in ("M64,124 C200,124 262,142 320,142 C378,142 440,124 576,124",
              "M64,150 H576",
              "M64,176 C200,176 262,158 320,158 C378,158 440,176 576,176"):
        s.add(f'<path d="{d}" fill="none" stroke="#59a7d6" stroke-width="1.4" '
              'stroke-dasharray="9 5" opacity="0.9"/>')
    for y in (124, 150, 176):
        s.add(f'<polygon points="500,{y} 488,{y-5} 488,{y+5}" fill="#59a7d6"/>')
    s.text(64, 96, "вход", 12, weight="600", maxw=90)
    s.text(576, 96, "выход", 12, anchor="end", weight="600", maxw=90)
    s.text(320, 90, "сужение", 11, anchor="middle", fill=DIM, maxw=90)
    s.add('<line x1="320" y1="94" x2="320" y2="128" stroke="#3a4a5c" stroke-width="1"/>')
    dp = ctx["num"]
    s.add('<rect x="368" y="206" width="150" height="34" rx="6" fill="#16202c" '
          'stroke="#3a4a5c"/>')
    s.text(380, 229, "Δp = p₁ − p₂" if not dp else f"Δp {dp[0]} {dp[1]}", 13,
           weight="600", fill="#b9e2ff", maxw=130)
    s.text(64, 232, "скорость растёт, давление падает", 11, fill=DIM, maxw=280)
    s.footer("Неразрывность: A₁·v₁ = A₂·v₂; перепад Δp = p₁ − p₂ читается по давлениям на границах")


def draw_modal(s, ctx):
    modes = [
        ("M76,100 C210,100 268,70 344,70 C412,70 462,100 500,100", 100, "f₁"),
        ("M76,160 C176,160 216,120 306,120 C386,120 424,200 500,200", 160, "f₂"),
        ("M76,220 C146,220 190,196 250,196 C310,196 330,244 392,244 "
         "C452,244 472,220 500,220", 220, "f₃"),
    ]
    f = ctx["num"]
    for i, (d, y, lab) in enumerate(modes):
        s.add(f'<path d="{d}" fill="none" stroke="#7fb2d9" stroke-width="2.2"/>')
        s.add(f'<line x1="76" y1="{y-34}" x2="76" y2="{y+34}" stroke="#d6e2ee" stroke-width="2"/>')
        for k in range(-3, 4):
            s.add(f'<line x1="76" y1="{y+k*10}" x2="66" y2="{y+k*10-7}" '
                  'stroke="#8b9aab" stroke-width="1"/>')
        value = f"{f[0]} {f[1]}" if (f and i == 0) else "—"
        s.text(516, y + 5, f"{lab} {value}", 12, weight="600" if i == 0 else None, maxw=112)
    s.text(64, 76, "заделка", 11, fill=DIM, maxw=80)
    s.text(500, 76, "свободный конец", 11, anchor="end", fill=DIM, maxw=110)
    s.footer("Форма — какая геометрия колеблется; частота f = (1/2π)·√(k/m) растёт от формы к форме")


def draw_mesh(s, ctx):
    # пристеночная сетка: полосы сгущаются к стенке (снизу)
    xs = [64.0]
    step = 40.0
    while xs[-1] < 528:
        xs.append(min(xs[-1] + step, 528.0))
        step = max(9.0, step * 0.78)
    y0, y1 = 224.0, 96.0
    rows = [y0 - (y0 - y1) * (k / 8.0) ** 1.55 for k in range(9)]
    for x in xs:
        s.add(f'<line x1="{x:.1f}" y1="{rows[-1]:.1f}" x2="{x:.1f}" y2="{rows[0]:.1f}" '
              'stroke="#4c86b8" stroke-width="0.9" opacity="0.85"/>')
    for y in rows:
        s.add(f'<line x1="{xs[0]:.1f}" y1="{y:.1f}" x2="{xs[-1]:.1f}" y2="{y:.1f}" '
              'stroke="#4c86b8" stroke-width="0.9" opacity="0.85"/>')
    for i in range(len(xs) - 1):
        for j in range(len(rows) - 1):
            if (i + j) % 2 == 0:
                s.add(f'<line x1="{xs[i]:.1f}" y1="{rows[j]:.1f}" x2="{xs[i+1]:.1f}" '
                      f'y2="{rows[j+1]:.1f}" stroke="#4c86b8" stroke-width="0.7" '
                      'opacity="0.55"/>')
            else:
                s.add(f'<line x1="{xs[i]:.1f}" y1="{rows[j+1]:.1f}" x2="{xs[i+1]:.1f}" '
                      f'y2="{rows[j]:.1f}" stroke="#4c86b8" stroke-width="0.7" '
                      'opacity="0.55"/>')
    s.add(f'<line x1="64" y1="224" x2="576" y2="224" stroke="#d6e2ee" stroke-width="2.4"/>')
    s.text(64, 242, "стенка", 12, weight="600", maxw=80)
    h = ctx["num"]
    s.add('<line x1="404" y1="86" x2="452" y2="86" stroke="#cfe0f0" stroke-width="1.2"/>')
    s.add('<polygon points="404,86 414,82 414,90" fill="#cfe0f0"/>')
    s.add('<polygon points="452,86 442,82 442,90" fill="#cfe0f0"/>')
    s.text(428, 78, "h " + (f"{h[0]} {h[1]}" if h else "?"), 12, anchor="middle",
           weight="600", maxw=120)
    s.add('<line x1="470" y1="212" x2="470" y2="224" stroke="#f6ad55" stroke-width="1.2"/>')
    s.text(480, 218, "y⁺ у стенки", 11, fill="#f6c98a", maxw=110)
    s.footer("Размер ячейки h задаёт цену и точность: у стенки сетка мельче, y⁺ = uτ·y/ν")


def draw_circuit(s, ctx):
    s.add('<circle cx="56" cy="150" r="11" fill="none" stroke="#8fb6d6" stroke-width="1.8"/>')
    s.add('<path d="M51,146 q5,8 10,0" fill="none" stroke="#8fb6d6" stroke-width="1.4"/>')
    s.add('<line x1="67" y1="150" x2="150" y2="150" stroke="#dbe6f2" stroke-width="1.8"/>')
    # резистор
    x = 150
    pts = [(150, 150)]
    for i in range(6):
        x += 12
        pts.append((x, 136 if i % 2 == 0 else 164))
    pts.append((x + 12, 150))
    s.add('<polyline points="' + " ".join(f"{a},{b}" for a, b in pts) +
          '" fill="none" stroke="#dbe6f2" stroke-width="1.8"/>')
    s.add('<line x1="234" y1="150" x2="320" y2="150" stroke="#dbe6f2" stroke-width="1.8"/>')
    s.add('<circle cx="150" cy="150" r="4" fill="#ffb71b"/>')
    s.add('<circle cx="320" cy="150" r="4" fill="#ffb71b"/>')
    s.add('<line x1="320" y1="150" x2="320" y2="188" stroke="#dbe6f2" stroke-width="1.8"/>')
    s.add('<line x1="292" y1="188" x2="348" y2="188" stroke="#dbe6f2" stroke-width="2.4"/>')
    s.add('<line x1="292" y1="204" x2="348" y2="204" stroke="#dbe6f2" stroke-width="2.4"/>')
    s.add('<line x1="320" y1="204" x2="320" y2="228" stroke="#dbe6f2" stroke-width="1.8"/>')
    for i, w in enumerate((26, 16, 8)):
        s.add(f'<line x1="{320-w/2:g}" y1="{228+i*6}" x2="{320+w/2:g}" y2="{228+i*6}" '
              'stroke="#dbe6f2" stroke-width="1.8"/>')
    s.add('<line x1="320" y1="150" x2="520" y2="150" stroke="#dbe6f2" stroke-width="1.8"/>')
    s.add('<polygon points="470,150 458,145 458,155" fill="#dbe6f2"/>')
    s.text(300, 132, "R1", 12, weight="600", maxw=40)
    s.text(356, 200, "C1", 12, weight="600", maxw=40)
    s.text(52, 124, "Uвх", 12, weight="600", maxw=60, anchor="middle")
    s.text(540, 144, "Uвых", 12, weight="600", maxw=70)
    s.text(150, 180, "узел A", 11, anchor="middle", fill=DIM, maxw=70)
    s.text(320, 256, "0", 12, anchor="middle", fill=DIM, maxw=20)
    v = ctx["num"]
    s.text(520, 116, (f"{v[0]} {v[1]}" if v else "частота среза"), 12, anchor="end",
           weight="600", fill="#ffd79a", maxw=120)
    s.footer("Цепь включения: узлы, элементы, земля — то, что уходит в netlist и на плату")


def draw_layup(s, ctx):
    """Пакет слоёв композита: ориентации волокна по толщине."""
    plies = [("+45°", -1), ("−45°", 1), ("90°", 0), ("0°", 0), ("90°", 1), ("+45°", -1)]
    y = 84
    for i, (name, tilt) in enumerate(plies):
        shade = "#2f5d8a" if i % 2 == 0 else "#2a5470"
        s.add(f'<rect x="176" y="{y}" width="300" height="23" fill="{shade}" '
              'stroke="#0f1319" stroke-width="1"/>')
        for k in range(-6, 14):
            x0 = 176 + k * 24
            dx = 14 * tilt
            s.add(f'<line x1="{x0:g}" y1="{y+22}" x2="{x0+dx:g}" y2="{y+1}" '
                  'stroke="#9dc3e0" stroke-width="0.8" opacity="0.55"/>')
        s.text(166, y + 16, name, 11, anchor="end", fill="#cfe0f0", maxw=70)
        y += 25
    s.add(f'<line x1="160" y1="84" x2="160" y2="{y-2}" stroke="#d6e2ee" stroke-width="1.2"/>')
    s.text(24, 110, "пакет", 12, weight="600", maxw=110)
    s.text(24, 128, "слоёв", 12, weight="600", maxw=110)
    s.text(24, 150, "порядок", 11, fill="#b8c6d4", maxw=110)
    s.text(24, 166, "укладки", 11, fill="#b8c6d4", maxw=110)
    s.add('<line x1="492" y1="84" x2="492" y2="236" stroke="#d6e2ee" stroke-width="1.2"/>')
    s.text(504, 110, "волокно", 11, fill="#9fd6ee", maxw=110)
    s.text(504, 128, "по слою", 11, fill="#9fd6ee", maxw=110)
    s.text(504, 158, "критерий", 11, fill="#b8c6d4", maxw=110)
    s.text(504, 174, "считается", 11, fill="#b8c6d4", maxw=110)
    s.text(504, 190, "по слою", 11, fill="#b8c6d4", maxw=110)
    s.footer("Каждый слой — своя ориентация волокна: жёсткость и прочность считаются по слою, а не по детали целиком")


def draw_stackup(s, ctx):
    if ctx["product"] == "ansys":
        draw_layup(s, ctx)
        return
    layers = [(78, 8, "#3c4d5e", "маска"), (86, 14, "#c98b3a", "медь"),
              (100, 96, "#2e6b4f", "FR-4"), (196, 14, "#c98b3a", "медь"),
              (210, 10, "#3c4d5e", "маска")]
    for y, h, color, name in layers:
        s.add(f'<rect x="150" y="{y}" width="330" height="{h}" fill="{color}" '
              'stroke="#0f1319" stroke-width="1"/>')
        s.text(140, y + h / 2 + 4, name, 11, anchor="end", maxw=90, fill=DIM)
    s.add('<rect x="212" y="80" width="150" height="6" fill="#e0a352"/>')
    s.text(287, 74, "дорожка", 11, anchor="middle", fill="#f0c58a", maxw=90)
    s.add('<rect x="424" y="86" width="10" height="124" fill="#e0a352" opacity="0.85"/>')
    s.text(440, 152, "переход", 11, fill="#f0c58a", maxw=80)
    s.text(315, 150, "диэлектрик", 11, anchor="middle", fill="#cfe6da", maxw=110)
    t = ctx["num"]
    s.add('<line x1="500" y1="100" x2="524" y2="100" stroke="#cfe0f0" stroke-width="1"/>')
    s.add('<line x1="500" y1="196" x2="524" y2="196" stroke="#cfe0f0" stroke-width="1"/>')
    s.add('<line x1="518" y1="100" x2="518" y2="196" stroke="#cfe0f0" stroke-width="1.2"/>')
    s.add('<polygon points="518,100 514,110 522,110" fill="#cfe0f0"/>')
    s.add('<polygon points="518,196 514,186 522,186" fill="#cfe0f0"/>')
    s.text(532, 152, (f"{t[0]} {t[1]}" if t else "δ"), 12, weight="600", maxw=90)
    s.text(532, 172, "толщина", 11, fill=DIM, maxw=90)
    s.footer("Разрез платы: слои меди и диэлектрика, дорожка сверху, переход насквозь")


def draw_dataflow(s, ctx):
    boxes = [(48, "данные"), (178, ctx["title_raw"]), (308, "результат")]
    for i, (x, label) in enumerate(boxes):
        s.add(f'<rect x="{x}" y="104" width="110" height="52" rx="6" fill="#1b2430" '
              'stroke="#3a4a5c" stroke-width="1.4"/>')
        s.add(f'<rect x="{x}" y="104" width="110" height="5" rx="2" fill="#f5d000"/>')
        s.add(f'<rect x="{x-5}" y="120" width="9" height="9" fill="#f5d000"/>')
        s.add(f'<rect x="{x+106}" y="120" width="9" height="9" fill="#f5d000"/>')
        s.add(f'<rect x="{x-5}" y="140" width="9" height="9" fill="#7f8c99"/>')
        s.para(x + 55, 136, label, 94, 11, anchor="middle", max_lines=2, lead=13)
    for x0, x1 in ((163, 178), (293, 308)):
        s.add(f'<line x1="{x0}" y1="130" x2="{x1-8}" y2="130" stroke="#8fb6d6" stroke-width="2"/>')
        s.add(f'<polygon points="{x1-8},130 {x1-17},125 {x1-17},135" fill="#8fb6d6"/>')
    # таблица на выходе
    s.add('<rect x="452" y="88" width="156" height="132" fill="#131b24" stroke="#3a4a5c"/>')
    s.add('<rect x="452" y="88" width="156" height="20" fill="#263445"/>')
    for c in range(1, 4):
        s.add(f'<line x1="{452+c*39}" y1="88" x2="{452+c*39}" y2="220" stroke="#3a4a5c"/>')
    for r in range(1, 6):
        s.add(f'<line x1="452" y1="{88+r*22}" x2="608" y2="{88+r*22}" stroke="#2a3746"/>')
    for c, name in enumerate(("A", "B", "C", "D")):
        s.text(452 + 19.5 + c * 39, 103, name, 11, anchor="middle", fill="#9fd6ee", maxw=30)
    s.add('<line x1="418" y1="130" x2="444" y2="130" stroke="#8fb6d6" stroke-width="2"/>')
    s.add('<polygon points="444,130 435,125 435,135" fill="#8fb6d6"/>')
    shape = ctx.get("shape")
    note = ""
    if shape and shape[1]:
        note = f"{shape[0]} строк × {shape[1]} колонок"
    elif shape:
        note = f"{shape[0]} строк"
    s.text(452, 236, note or "таблица на выходе", 11, fill=DIM, maxw=156)
    s.footer2("Поток данных: узлы, порты, связи; таблица на выходе — то, что видно в KNIME")


def draw_em(s, ctx):
    s.add('<rect x="246" y="96" width="12" height="112" fill="#c98b3a"/>')
    s.add('<rect x="382" y="96" width="12" height="112" fill="#c98b3a"/>')
    s.text(252, 88, "+U", 13, anchor="middle", weight="600", maxw=60)
    s.text(388, 88, "0", 13, anchor="middle", weight="600", maxw=40)
    for y in (116, 142, 168, 194):
        s.add(f'<line x1="262" y1="{y}" x2="376" y2="{y}" stroke="#6fc3ff" '
              'stroke-width="1.3" stroke-dasharray="7 4"/>')
        s.add(f'<polygon points="330,{y} 320,{y-5} 320,{y+5}" fill="#6fc3ff"/>')
    s.add('<line x1="252" y1="224" x2="388" y2="224" stroke="#8fb6d6" stroke-width="1.2"/>')
    s.add('<line x1="252" y1="220" x2="252" y2="228" stroke="#8fb6d6" stroke-width="1.2"/>')
    s.add('<line x1="388" y1="220" x2="388" y2="228" stroke="#8fb6d6" stroke-width="1.2"/>')
    s.text(320, 246, "d", 12, anchor="middle", weight="600", maxw=40)
    s.text(64, 146, "обкладка", 11, fill=DIM, maxw=90)
    s.text(64, 164, "заряд +q", 11, fill=DIM, maxw=90)
    b = ctx["num"]
    s.text(430, 116, (f"{b[0]} {b[1]}" if b else "B, Тл"), 14, weight="600",
           fill="#b9e2ff", maxw=170)
    s.text(430, 138, "поле между обкладками", 11, fill=DIM, maxw=170)
    s.text(430, 158, "E = U/d", 11, fill=DIM, maxw=170)
    s.footer("Поле и его величина: E = U/d (В/м), B = μ₀·H (Тл); силовые линии идут от + к −")


def draw_optics(s, ctx):
    s.add('<line x1="64" y1="150" x2="576" y2="150" stroke="#33414f" '
          'stroke-width="1" stroke-dasharray="6 5"/>')
    s.add('<ellipse cx="300" cy="150" rx="17" ry="62" fill="#7fb2d9" fill-opacity="0.14" '
          'stroke="#7fb2d9" stroke-width="1.8"/>')
    s.add('<path d="M64,110 H288 L566,193" fill="none" stroke="#8fd0ff" stroke-width="1.6"/>')
    s.add('<path d="M64,190 H288 L566,107" fill="none" stroke="#8fd0ff" stroke-width="1.6"/>')
    s.add('<polygon points="300,110 292,107 292,113" fill="#8fd0ff"/>')
    s.add('<polygon points="300,190 292,187 292,193" fill="#8fd0ff"/>')
    s.add('<circle cx="430" cy="150" r="4.5" fill="#ffb71b"/>')
    s.text(64, 96, "параллельный пучок", 11, fill=DIM, maxw=150)
    s.text(438, 176, "фокус F", 11, fill="#ffd79a", maxw=90)
    s.add('<line x1="300" y1="252" x2="430" y2="252" stroke="#cfe0f0" stroke-width="1.2"/>')
    s.add('<line x1="300" y1="248" x2="300" y2="256" stroke="#cfe0f0" stroke-width="1.2"/>')
    s.add('<line x1="430" y1="248" x2="430" y2="256" stroke="#cfe0f0" stroke-width="1.2"/>')
    s.text(365, 246, "f", 12, anchor="middle", weight="600", maxw=40)
    s.text(300, 234, "линза", 11, anchor="middle", fill=DIM, maxw=70)
    s.text(64, 232, "преломление собирает пучок в точку", 11, fill=DIM, maxw=200)
    s.footer("Ход луча: тонкая линза 1/f = (n−1)(1/R₁ − 1/R₂); фокус там, где сходятся лучи")


def draw_block(s, ctx):
    s.add('<rect x="64" y="76" width="512" height="146" rx="10" fill="none" '
          'stroke="#3a4a5c" stroke-dasharray="6 5"/>')
    boxes = [(88, "вход", ctx["in_full"]), (260, "обработка", ctx["mid_full"]),
             (432, "выход", ctx["out_full"])]
    for i, (x, head, sub) in enumerate(boxes):
        s.add(f'<rect x="{x}" y="96" width="120" height="90" rx="8" fill="#1b2430" '
              'stroke="#4c86b8" stroke-width="1.4"/>')
        s.text(x + 60, 118, head, 12, anchor="middle", weight="600", maxw=110)
        s.para(x + 60, 138, sub, 112, 11, anchor="middle", fill=DIM, max_lines=4, lead=12)
        s.text(x + 60, 88, str(i + 1), 11, anchor="middle", fill="#7f8c99", maxw=20)
    for x0, x1 in ((212, 260), (384, 432)):
        s.add(f'<line x1="{x0}" y1="136" x2="{x1-10}" y2="136" stroke="#8fb6d6" stroke-width="2"/>')
        s.add(f'<polygon points="{x1-10},136 {x1-20},131 {x1-20},141" fill="#8fb6d6"/>')
    s.text(320, 212, ctx["group_title"] or ctx["group"], 11, anchor="middle",
           fill="#8b9aab", maxw=460)
    s.footer2(ctx["purpose"] or ctx["group_note"]
              or "Суть инструмента: что подают, что он делает, что отдаёт")


def _grid(s, x, y, w, h, cols=3, rows=4, head=True):
    """Пустая таблица-заготовка: рамка, шапка, линии."""
    s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#131b24" '
          'stroke="#3a4a5c"/>')
    hh = 20 if head else 0
    if head:
        s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{hh}" fill="#263445"/>')
    for c in range(1, cols):
        cx = x + w * c / cols
        s.add(f'<line x1="{cx:.1f}" y1="{y}" x2="{cx:.1f}" y2="{y+h}" stroke="#2a3746"/>')
    step = (h - hh) / max(rows, 1)
    for r in range(1, rows):
        ry = y + hh + step * r
        s.add(f'<line x1="{x}" y1="{ry:.1f}" x2="{x+w}" y2="{ry:.1f}" stroke="#2a3746"/>')
    return hh, step


def draw_df_join(s, ctx):
    for y, ly, label in ((84, 78, ctx["in1"]), (176, 158, ctx["in2"])):
        _grid(s, 40, y, 148, 62, cols=3, rows=3)
        s.para(40, ly, label, 148, 11, fill="#9fd6ee", max_lines=2, lead=12)
    s.add('<rect x="212" y="124" width="104" height="52" rx="6" fill="#1b2430" '
          'stroke="#4c86b8" stroke-width="1.4"/>')
    s.para(264, 142, ctx["title_raw"], 94, 11, anchor="middle", weight="600", max_lines=2, lead=13)
    s.text(264, 168, "по ключу", 11, anchor="middle", fill="#f5d000", maxw=96)
    for y0, y1 in ((115, 136), (207, 164)):
        s.add(f'<line x1="190" y1="{y0}" x2="210" y2="{y1}" stroke="#8fb6d6" stroke-width="1.8"/>')
        s.add(f'<polygon points="210,{y1} 200,{y1-3} 200,{y1+4}" fill="#8fb6d6"/>')
    s.add('<line x1="318" y1="150" x2="348" y2="150" stroke="#8fb6d6" stroke-width="2"/>')
    s.add('<polygon points="348,150 339,145 339,155" fill="#8fb6d6"/>')
    _grid(s, 352, 82, 248, 140, cols=3, rows=5)
    for c, name in enumerate(("ключ", "лев", "прав")):
        s.text(352 + 41 + c * 83, 97, name, 11, anchor="middle", fill="#9fd6ee", maxw=80)
    s.para(352, 238, ctx["out_full"], 248, 11, fill=DIM, max_lines=2, lead=12)
    s.text(264, 200, "дубли ключей", 11, anchor="middle", fill=DIM, maxw=120)
    s.text(264, 216, "размножают строки", 11, anchor="middle", fill=DIM, maxw=130)
    s.footer2("Соединение по ключу: две таблицы на входе, одна на выходе; тип ключа должен совпадать, иначе совпадений ноль")


def draw_df_chart(s, ctx):
    _grid(s, 40, 92, 140, 112, cols=3, rows=4)
    s.para(40, 218, ctx["in1"], 140, 11, fill=DIM, max_lines=2, lead=12)
    s.add('<line x1="186" y1="152" x2="214" y2="152" stroke="#8fb6d6" stroke-width="2"/>')
    s.add('<polygon points="214,152 205,147 205,157" fill="#8fb6d6"/>')
    s.add('<rect x="214" y="132" width="86" height="40" rx="5" fill="#1b2430" '
          'stroke="#4c86b8" stroke-width="1.2"/>')
    s.para(257, 148, ctx["title_raw"], 78, 11, anchor="middle", max_lines=2, lead=12)
    ax, ay = 322, 234
    s.add(f'<line x1="{ax}" y1="{ay}" x2="596" y2="{ay}" stroke="#6b7c8f" stroke-width="1.4"/>')
    s.add(f'<line x1="{ax}" y1="{ay}" x2="{ax}" y2="96" stroke="#6b7c8f" stroke-width="1.4"/>')
    for k in range(5):
        bx = ax + 14 + k * 52
        bh = (44, 76, 34, 92, 60)[k]
        s.add(f'<rect x="{bx}" y="{ay-bh}" width="32" height="{bh}" fill="#f5d000" opacity="0.85"/>')
        s.add(f'<line x1="{bx}" y1="{ay-bh}" x2="{bx+32}" y2="{ay-bh}" stroke="#ffe680"/>')
    s.text(ax, 108, "значение", 11, fill=DIM, maxw=90)
    s.text(596, 252, "категория", 11, anchor="end", fill=DIM, maxw=110)
    s.text(ax + 2, 252, "0", 11, fill=DIM, maxw=20)
    s.footer2("Таблица на входе, диаграмма на выходе: данные не меняются, меняется представление — то, что видно в отчёте")


def draw_df_scatter(s, ctx):
    ax, ay = 84, 240
    s.add(f'<line x1="{ax}" y1="{ay}" x2="470" y2="{ay}" stroke="#6b7c8f" stroke-width="1.4"/>')
    s.add(f'<line x1="{ax}" y1="{ay}" x2="{ax}" y2="88" stroke="#6b7c8f" stroke-width="1.4"/>')
    pts = [(150, 200), (168, 186), (186, 210), (160, 216), (204, 194),
           (300, 130), (318, 118), (334, 140), (312, 152), (290, 142),
           (420, 190), (440, 176), (458, 196), (430, 210), (412, 172)]
    colors = ["#6fc3ff"] * 5 + ["#f5d000"] * 5 + ["#7ee0a8"] * 5
    for (px, py), c in zip(pts, colors):
        s.add(f'<circle cx="{px}" cy="{py}" r="4.2" fill="{c}" opacity="0.9"/>')
    s.text(ax, 100, "признак 2", 11, fill=DIM, maxw=90)
    s.text(470, 256, "признак 1", 11, anchor="end", fill=DIM, maxw=100)
    s.text(492, 116, "кластеры", 12, weight="600", fill="#cfe0f0", maxw=110)
    for i, (c, name) in enumerate(zip(("#6fc3ff", "#f5d000", "#7ee0a8"),
                                      ("группа 1", "группа 2", "группа 3"))):
        y = 140 + i * 22
        s.add(f'<circle cx="498" cy="{y-4}" r="4" fill="{c}"/>')
        s.text(510, y, name, 11, fill=DIM, maxw=96)
    s.text(492, 210, "метки классов", 11, fill=DIM, maxw=110)
    s.text(492, 226, "на тех же точках", 11, fill=DIM, maxw=110)
    s.footer2("Признаки — точки в пространстве: кластер или класс виден как группа, а не как строка таблицы")


def draw_df_tree(s, ctx):
    _grid(s, 40, 96, 132, 104, cols=2, rows=4)
    s.para(40, 74, ctx["in1"], 132, 11, fill=DIM, max_lines=2, lead=12)
    s.add('<line x1="178" y1="152" x2="206" y2="152" stroke="#8fb6d6" stroke-width="2"/>')
    s.add('<polygon points="206,152 197,147 197,157" fill="#8fb6d6"/>')
    s.add('<rect x="236" y="86" width="164" height="38" rx="6" fill="#1b2430" '
          'stroke="#f5d000" stroke-width="1.4"/>')
    s.text(318, 110, "признак ≤ порог", 11, anchor="middle", fill="#ffe680", maxw=152)
    s.add('<line x1="318" y1="124" x2="318" y2="146" stroke="#8fb6d6" stroke-width="1.6"/>')
    s.add('<line x1="236" y1="146" x2="400" y2="146" stroke="#8fb6d6" stroke-width="1.6"/>')
    for x0 in (236, 400):
        s.add(f'<line x1="{x0}" y1="146" x2="{x0}" y2="168" stroke="#8fb6d6" stroke-width="1.6"/>')
    s.text(208, 142, "да", 11, fill=DIM, maxw=40)
    s.text(406, 142, "нет", 11, fill=DIM, maxw=40)
    for x0, lab, color in ((236, "класс A", "#6fc3ff"), (400, "класс B", "#7ee0a8")):
        s.add(f'<rect x="{x0-42}" y="168" width="120" height="36" rx="6" fill="#16202c" '
              f'stroke="{color}" stroke-width="1.2"/>')
        s.text(x0 + 18, 191, lab, 11, anchor="middle", fill=color, maxw=112)
    s.text(470, 108, "правило", 12, weight="600", fill="#cfe0f0", maxw=120)
    s.text(470, 128, "читается", 11, fill=DIM, maxw=120)
    s.text(470, 144, "сверху вниз", 11, fill=DIM, maxw=120)
    s.text(470, 176, "модель", 11, fill=DIM, maxw=120)
    s.text(470, 192, "без формул", 11, fill=DIM, maxw=120)
    s.footer2("Дерево решений: каждый узел — проверка признака, лист — класс; модель объясняется словами")


def draw_df_io(s, ctx):
    read = ctx.get("io_dir") != "write"

    def sheet(x, y, label):
        s.add(f'<path d="M{x},{y} h56 l16,16 v86 h-72 z" fill="#16202c" stroke="#7fb2d9" stroke-width="1.4"/>')
        s.add(f'<path d="M{x+56},{y} v16 h16" fill="none" stroke="#7fb2d9" stroke-width="1.4"/>')
        for k in range(4):
            s.add(f'<line x1="{x+10}" y1="{y+40+k*14}" x2="{x+58}" y2="{y+40+k*14}" '
                  'stroke="#4c86b8" stroke-width="1.2"/>')
        s.para(x + 36, y + 124, label, 130, 11, anchor="middle", fill=DIM,
               max_lines=2, lead=12)

    if read:
        sheet(86, 92, ctx["in1"])
        _grid(s, 380, 92, 216, 120, cols=3, rows=4)
        s.para(380, 230, ctx["out_full"], 216, 11, fill=DIM, max_lines=2, lead=12)
        s.add('<line x1="200" y1="152" x2="366" y2="152" stroke="#8fb6d6" stroke-width="2"/>')
        s.add('<polygon points="366,152 356,147 356,157" fill="#8fb6d6"/>')
        s.text(240, 140, "чтение", 11, fill="#9fd6ee", maxw=90)
        s.footer2("Ввод: файл или запрос превращается в типизированную таблицу — дальше с ней работают узлы")
    else:
        _grid(s, 40, 92, 216, 120, cols=3, rows=4)
        s.text(40, 232, ctx["in1"], 11, fill=DIM, maxw=216)
        sheet(420, 92, ctx["out2"])
        s.add('<line x1="272" y1="152" x2="410" y2="152" stroke="#8fb6d6" stroke-width="2"/>')
        s.add('<polygon points="410,152 400,147 400,157" fill="#8fb6d6"/>')
        s.text(310, 140, "запись", 11, fill="#9fd6ee", maxw=90)
        s.footer2("Вывод: таблица уходит в файл или книгу, а поток отдаёт её дальше без изменений")


def draw_df_filter(s, ctx):
    _grid(s, 40, 100, 176, 120, cols=3, rows=5)
    for k in (1, 3):
        y = 120 + k * 20 - 7
        s.add(f'<line x1="40" y1="{y:.1f}" x2="216" y2="{y:.1f}" stroke="#ff8a80" stroke-width="1"/>')
    s.para(40, 78, ctx["in1"], 176, 11, fill=DIM, max_lines=2, lead=12)
    s.add('<line x1="222" y1="160" x2="250" y2="160" stroke="#8fb6d6" stroke-width="2"/>')
    s.add('<polygon points="250,160 241,155 241,165" fill="#8fb6d6"/>')
    s.add('<rect x="250" y="126" width="120" height="68" rx="6" fill="#1b2430" '
          'stroke="#4c86b8" stroke-width="1.4"/>')
    s.para(310, 146, ctx["title_raw"], 110, 11, anchor="middle", weight="600", max_lines=2, lead=13)
    s.text(310, 182, "условие", 11, anchor="middle", fill="#f5d000", maxw=110)
    s.add('<line x1="376" y1="160" x2="404" y2="160" stroke="#8fb6d6" stroke-width="2"/>')
    s.add('<polygon points="404,160 395,155 395,165" fill="#8fb6d6"/>')
    _grid(s, 404, 104, 192, 108, cols=2, rows=4)
    s.para(404, 226, ctx["out_full"], 192, 11, fill=DIM, max_lines=2, lead=12)
    s.footer2("Отбор: часть строк или колонок уходит дальше, остальное остаётся в исходной таблице")


def draw_cascade(s, ctx):
    for y in (100, 216):
        s.add(f'<line x1="64" y1="{y}" x2="576" y2="{y}" stroke="#d6e2ee" stroke-width="2"/>')
    for cx in (132, 252, 372, 492):
        s.add(f'<path d="M{cx},108 C{cx-20},140 {cx-20},178 {cx},210 '
              f'C{cx+18},178 {cx+18},140 {cx},108 Z" fill="#2f5d8a" '
              'stroke="#9dc3e0" stroke-width="1.4"/>')
    for y in (128, 158, 188):
        s.add(f'<line x1="72" y1="{y}" x2="560" y2="{y}" stroke="#59a7d6" '
              'stroke-width="1.2" stroke-dasharray="8 5" opacity="0.85"/>')
        s.add(f'<polygon points="300,{y} 290,{y-5} 290,{y+5}" fill="#59a7d6"/>')
    s.text(64, 90, "поток", 12, weight="600", maxw=90)
    s.text(576, 90, "за венцом", 12, anchor="end", weight="600", maxw=110)
    s.add('<line x1="132" y1="232" x2="252" y2="232" stroke="#cfe0f0" stroke-width="1.2"/>')
    s.add('<line x1="132" y1="228" x2="132" y2="236" stroke="#cfe0f0" stroke-width="1.2"/>')
    s.add('<line x1="252" y1="228" x2="252" y2="236" stroke="#cfe0f0" stroke-width="1.2"/>')
    s.text(192, 250, "шаг t", 12, anchor="middle", weight="600", maxw=90)
    s.text(24, 158, "лопатки", 11, fill=DIM, maxw=90)
    num = ctx["num"]
    s.text(576, 122, (f"в примере {num[0]} {num[1]}" if num else "профиль"), 13, anchor="end",
           weight="600", fill="#b9e2ff", maxw=190)
    s.text(576, 146, "сечения по высоте", 11, anchor="end", fill=DIM, maxw=190)
    s.footer("Решётка профилей: форма лопатки, шаг и углы задают, как поток поворачивает и с какой скоростью уходит")


ARCH = {
    "field": draw_field,
    "thermal": draw_thermal,
    "flow": draw_flow,
    "modal": draw_modal,
    "mesh": draw_mesh,
    "circuit": draw_circuit,
    "stackup": draw_stackup,
    "dataflow": draw_dataflow,
    "em": draw_em,
    "optics": draw_optics,
    "block": draw_block,
    "cascade": draw_cascade,
    "df_join": draw_df_join,
    "df_chart": draw_df_chart,
    "df_scatter": draw_df_scatter,
    "df_tree": draw_df_tree,
    "df_io": draw_df_io,
    "df_filter": draw_df_filter,
}

# Таблица соответствия: (product, group) -> архетип по умолчанию.
GROUP_ARCH = {
    ("ansys", "structure"): "field",
    ("ansys", "dynamics"): "field",
    ("ansys", "thermal"): "thermal",
    ("ansys", "fluids"): "flow",
    ("ansys", "turbo"): "flow",
    ("ansys", "em"): "em",
    ("ansys", "optics"): "optics",
    ("ansys", "coupled"): "block",
    ("ansys", "platform"): "block",
    ("kicad", "editors"): "circuit",
    ("kicad", "utilities"): "block",
    ("knime", "basics"): "dataflow",
    ("knime", "extensions"): "dataflow",
    ("knime", "nodes"): "dataflow",
}

# Точечные исключения: id -> архетип (по смыслу модуля, не по группе).
ID_ARCH = {
    "modal": "modal", "harmonic-response": "modal", "random-vibration": "modal",
    "response-spectrum": "modal", "eigenvalue-buckling": "modal",
    "acoustics-systems": "modal",
    "acoustics": "block",
    "turbogrid": "mesh", "icem-cfd": "mesh", "meshing": "mesh",
    "fluent-meshing": "mesh", "turbo-setup": "mesh",
    "bladegen": "cascade", "turbomachinery": "cascade", "throughflow": "cascade",
    "vista-tf": "cascade",
    "chemkin": "block", "ensight": "block", "optislang": "block",
    "cfd-post": "field",
    "aqwa-diffraction": "flow", "aqwa-response": "flow",
    "thermal-electric": "thermal", "icepak": "thermal", "sherlock": "thermal",
    "electronics-reliability": "thermal", "injection-molding": "thermal",
    "coupled-field": "thermal", "additive": "thermal",
    "electric": "em", "magnetostatic": "em", "q3d": "em", "siwave": "em",
    "maxwell": "em", "hfss": "em", "lumerical-fdtd": "em",
    "eeschema": "circuit", "spice-simulator": "circuit", "symeditor": "block",
    "calculator": "circuit",
    "pcbnew": "stackup", "fpeditor": "stackup", "3dviewer": "stackup",
    "gerbview": "stackup", "board-setup": "stackup", "plot-export": "stackup",
    "acp": "stackup",
    "speos": "optics", "lumerical-mode": "optics", "lumerical-device": "optics",
    "lumerical-interconnect": "optics",
    "engineering-data": "block", "material-designer": "block",
}

# Подварианты потока данных: по сути узла, а не «таблица → узел → таблица».
DF_VARIANT = {
    "joiner": "df_join",
    "bar-chart": "df_chart", "visualization": "df_chart", "time-series": "df_chart",
    "scatter-plot": "df_scatter", "kmeans": "df_scatter", "knn": "df_scatter",
    "pca": "df_scatter", "scorer": "df_scatter", "number-normalizer": "df_scatter",
    "decision-tree-learner": "df_tree", "random-forest-learner": "df_tree",
    "ml-nodes": "df_tree",
    "csv-reader": "df_io", "excel-reader": "df_io", "database": "df_io",
    "db-query": "df_io", "rest-api": "df_io", "io-nodes": "df_io",
    "excel-writer": "df_io", "streaming": "df_io",
    "row-filter": "df_filter", "column-filter": "df_filter",
    "missing-value": "df_filter", "missing-values": "df_filter",
    "partition": "df_filter",
}
DF_WRITE = {"excel-writer", "streaming"}


# Теги, которые перебивают группу (интерфейс, установка, справка — не поток данных).
TAG_ARCH = {
    "интерфейс": "block", "репозиторий": "block", "установка": "block",
    "hub": "block", "публикация": "block", "расширения": "block",
    "плагины": "block", "библиотеки": "block", "лицензии": "block",
    "просмотр": "block", "просмотрgerber": "block",
}


# Одинаковые или «потоковые» id: архетип зависит от продукта. Схема проекта ANSYS
# (Workbench, System Coupling, Custom Systems) — блок, а не табличный поток; картинку
# «узлы, порты, таблица — то, что видно в KNIME» рисовал draw_dataflow, и на трёх
# страницах ANSYS стояла подпись KNIME (находка 11.12, тот же класс, что M3).
PRODUCT_ID_ARCH = {
    ("ansys", "workbench"): "block",
    ("ansys", "system-coupling"): "block",
    ("ansys", "custom-systems"): "block",
    ("knime", "workbench"): "dataflow",
}


def classify(product, group, mod):
    mid = mod.get("id", "")
    if (product, mid) in PRODUCT_ID_ARCH:
        return PRODUCT_ID_ARCH[(product, mid)]
    if mid in ID_ARCH:
        return ID_ARCH[mid]
    for tag in (mod.get("tags") or []):
        if tag in TAG_ARCH:
            return TAG_ARCH[tag]
    kind = GROUP_ARCH.get((product, group), "block")
    if kind == "dataflow" and mid in DF_VARIANT:
        return DF_VARIANT[mid]
    return kind


CAPTION = {
    "field": "Картина поля — {sub}; где концентратор и максимум",
    "thermal": "Путь тепла от источника к стоку — {sub}; R = δ/λ",
    "flow": "Течение в канале — {sub}; вход, выход и перепад Δp",
    "modal": "Формы колебаний — {sub}; первые три тона",
    "mesh": "Сетка и размер ячейки — {sub}; сгущение к стенке, y⁺",
    "circuit": "Цепь включения — {sub}; элементы, узлы, земля",
    "stackup": "Разрез по слоям — {sub}; медь, диэлектрик, переход",
    "dataflow": "Поток данных — {sub}; узлы, связи, таблица на выходе",
    "em": "Поле и его величина — {sub}; силовые линии между обкладками",
    "optics": "Ход луча — {sub}; линза и фокус",
    "block": "Суть — {sub}",
    "cascade": "Решётка профилей — {sub}; шаг, углы, поворот потока",
    "df_join": "Две таблицы — {sub}; ключ, дубли, потерянные строки",
    "df_chart": "Таблица и график — {sub}; данные те же, представление другое",
    "df_scatter": "Точки в признаках — {sub}; кластеры и метки классов",
    "df_tree": "Дерево решений — {sub}; проверка в узле, класс в листе",
    "df_io": "Файл и таблица — {sub}; что читается и что пишется",
    "df_filter": "Отбор — {sub}; что уходит дальше, что остаётся",
}


# --------------------------------------------------------------------------
# Сборка
# --------------------------------------------------------------------------

def collect_modules():
    rows = []
    for path in sorted(glob.glob(os.path.join(DATA, "*", "*.json"))):
        product = os.path.basename(os.path.dirname(path))
        if product not in ("ansys", "kicad", "knime"):
            continue
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        group = doc.get("group") or ""
        for m in doc.get("modules") or []:
            rows.append({
                "product": product,
                "group": group,
                "group_title": doc.get("group_title", ""),
                "group_note": doc.get("group_note", ""),
                "module": m,
            })
    rows.sort(key=lambda r: (r["product"], r["group"], r["module"]["id"]))
    return rows


def make_diagram(row):
    product, group, m = row["product"], row["group"], row["module"]
    key = f"{product}/{m['id']}"
    kind = classify(product, group, m)
    subtitle = (m.get("subtitle") or "").strip()
    example = m.get("example") or {}
    result = example.get("result") or ""
    num = pick_number(result, kind, m.get("purpose") or "")
    inputs = m.get("inputs") or []
    outputs = m.get("outputs") or []
    ctx = {
        "key": key,
        "product": product,
        "group": group,
        "group_title": row["group_title"],
        "group_note": row["group_note"],
        "num": num,
        "shape": table_shape(result) if kind == "dataflow" else None,
        "short_title": fit(m.get("title", ""), 96, 11),
        "title_raw": m.get("title", ""),
        "in_full": (inputs[0] if inputs else "вход"),
        "mid_full": (subtitle or m.get("title", "")),
        "out_full": (outputs[0] if outputs else "результат"),
        "in_text": fit(inputs[0], 100, 11) if inputs else "запрос",
        "out_text": fit(outputs[0], 100, 11) if outputs else "результат",
        "in1": (inputs[0].split(":")[0] if inputs else "вход"),
        "in2": (inputs[1].split(":")[0] if len(inputs) > 1 else "вторая таблица"),
        "out2": (outputs[1].split(":")[0] if len(outputs) > 1 else "результат"),
        "purpose": first_sentence(m.get("purpose"), 592, 11),
        "io_dir": "write" if (kind == "df_io" and m.get("id") in DF_WRITE) else "read",
        "mid_text": fit(subtitle.split(":")[0] if subtitle else m.get("title", ""), 100, 11),
    }
    s = Svg(key, m.get("title", ""), subtitle)
    ARCH[kind](s, ctx)
    cap = CAPTION[kind].format(sub=subtitle or m.get("title", ""))
    if kind == "stackup" and product == "ansys":
        cap = "Пакет слоёв — {sub}; углы укладки по толщине".format(
            sub=subtitle or m.get("title", ""))
    if num:
        cap += f"; в примере {num[0]} {num[1]}"
    return s, kind, cap, num


def build(only=None):
    rows = collect_modules()
    os.makedirs(OUT_SVG, exist_ok=True)
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    diagrams = {}
    stats = {"modules": 0, "svg": 0, "kinds": {}, "numbers": 0, "warn": []}
    for row in rows:
        m = row["module"]
        key = f"{row['product']}/{m['id']}"
        if only and key != only:
            continue
        s, kind, cap, num = make_diagram(row)
        problems = s.check()
        if problems:
            stats["warn"] += [f"{key}: {p}" for p in problems]
        name = f"{row['product']}-{m['id']}.svg"
        with open(os.path.join(OUT_SVG, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(s.svg() + "\n")
        diagrams[key] = {"svg": f"gen/{name}", "caption": cap[:160], "kind": kind}
        stats["modules"] += 1
        stats["svg"] += 1
        stats["kinds"][kind] = stats["kinds"].get(kind, 0) + 1
        if num:
            stats["numbers"] += 1
    doc = {"diagrams": dict(sorted(diagrams.items()))}
    with open(OUT_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    return stats


def check(sample=0):
    """Проверка готовых файлов: XML, координаты, подписи, размеры."""
    bad = []
    files = sorted(glob.glob(os.path.join(OUT_SVG, "*.svg")))
    sizes = set()
    empty_text = 0
    texts = 0
    for path in files:
        name = os.path.basename(path)
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as e:
            bad.append(f"{name}: XML — {e}")
            continue
        if root.get("viewBox") != f"0 0 {W} {H}":
            bad.append(f"{name}: viewBox {root.get('viewBox')!r}")
        raw = open(path, encoding="utf-8").read()
        for token in ("NaN", "None", "url(http", "xlink:href", "<image"):
            if token in raw:
                bad.append(f"{name}: найден {token}")
        for el in root.iter():
            if not isinstance(el.tag, str):
                continue
            for attr, val in el.attrib.items():
                if re.search(r"(?<![\w.])-?\d+(?:\.\d+)?", val):
                    try:
                        float(val)
                    except ValueError:
                        pass
            if el.tag.endswith("text"):
                texts += 1
                if not (el.text or "").strip():
                    empty_text += 1
                    bad.append(f"{name}: пустой <text>")
                size = float(el.get("font-size", "12"))
                if size < 11:
                    bad.append(f"{name}: font-size {size}")
                for p in ("font-family",):
                    if p not in el.attrib:
                        bad.append(f"{name}: нет {p}")
                if "http" in (el.text or ""):
                    bad.append(f"{name}: ссылка в тексте")
        sizes.add(len(raw))
    return {
        "files": len(files),
        "bad": bad[:40],
        "bad_count": len(bad),
        "texts": texts,
        "empty_text": empty_text,
        "distinct_sizes": len(sizes),
    }


def main(argv):
    if "--check" in argv:
        res = check()
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0 if res["bad_count"] == 0 else 1
    only = None
    if "--only" in argv:
        only = argv[argv.index("--only") + 1]
    stats = build(only)
    print(json.dumps({k: v for k, v in stats.items() if k != "warn"},
                     ensure_ascii=False, indent=1))
    if stats["warn"]:
        print("ПРЕДУПРЕЖДЕНИЯ:")
        for w in stats["warn"][:20]:
            print(" ", w)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
