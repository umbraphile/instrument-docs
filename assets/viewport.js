/* Вьюпорт Mechanical на главной: три сценария (изгиб консоли, кручение вала,
   тепловая задача), три материала, непрерывная легенда, две точки пробы,
   экспорт PNG, клавиатура. Чистый canvas 2D, без библиотек.
   Разметка — tools/blocks_viewport.py, доп. контролы строятся здесь. */
(function () {
  "use strict";

  var canvas = document.getElementById("mvp-canvas");
  if (!canvas) return;
  var ctx = canvas.getContext("2d");
  if (!ctx) return;

  var root = document.getElementById("mvp") || canvas.parentNode;
  var legendEl = document.getElementById("mvp-legend");
  var panel = document.getElementById("mvp-probe-panel");
  var panelS = document.getElementById("mvp-probe-s");
  var panelXY = document.getElementById("mvp-probe-xy");
  var panelD = document.getElementById("mvp-probe-d");
  var elReadout = document.getElementById("mvp-readout");
  var elProbe = document.getElementById("mvp-probe");
  var elDeform = document.getElementById("mvp-deform");
  var elMult = document.getElementById("mvp-mult");
  var elCalc = null;

  /* ---------- материалы ---------- */
  var MATS = {
    steel: {
      name: "Сталь", short: "сталь",
      E: 210000, nu: 0.30, alpha: 11.7e-6,
      stops: [
        [0.00, [31, 110, 60]], [0.28, [104, 170, 58]], [0.52, [204, 208, 46]],
        [0.70, [240, 178, 26]], [0.86, [226, 98, 27]], [1.00, [198, 40, 40]]
      ]
    },
    alu: {
      name: "Алюминий", short: "алюминий",
      E: 70000, nu: 0.33, alpha: 23.0e-6,
      stops: [
        [0.00, [24, 62, 112]], [0.28, [38, 120, 168]], [0.52, [48, 176, 170]],
        [0.70, [194, 198, 74]], [0.86, [232, 132, 44]], [1.00, [206, 62, 52]]
      ]
    },
    ti: {
      name: "Титан", short: "титан",
      E: 116000, nu: 0.34, alpha: 8.6e-6,
      stops: [
        [0.00, [62, 44, 112]], [0.28, [116, 74, 164]], [0.52, [186, 92, 152]],
        [0.70, [208, 124, 96]], [0.86, [214, 148, 64]], [1.00, [232, 184, 96]]
      ]
    }
  };
  var MAT_ORDER = ["steel", "alu", "ti"];

  var SCEN = {
    bend: { name: "Изгиб консоли", title: "Эквивалентное напряжение σэкв, МПа (по Мизесу) — консольная пластина", mesh: "сетка 41 × 11" },
    torsion: { name: "Кручение вала", title: "Касательные напряжения τ, МПа (по толщине) — труба Ø60 / Ø36 мм", mesh: "сетка 21 × 32" },
    heat: { name: "Тепловая задача", title: "Температурное поле, пластина с отверстием", mesh: "сетка 41 × 11" }
  };
  var SCEN_ORDER = ["bend", "torsion", "heat"];

  /* ---------- геометрия ---------- */
  var L = 200, B = 60, T = 6;
  var NX = 40, NY = 10;
  var R = 6, HX = 60, HY = 0;
  var WN = NX + 1, HN = NY + 1, NN = WN * HN;

  var RO = 30, RI = 18, NXA = 20, NC = 32, NRC = 8;

  /* нагрузка: третий ползунок меняет сценарий нагрузки */
  var LOADS = {
    bend: { key: "force", label: "Сила, Н", word: "сила", unit: "Н", min: 20, max: 240, step: 5, def: 120 },
    torsion: { key: "torque", label: "Момент, Н·м", word: "момент", unit: "Н·м", min: 600, max: 4800, step: 100, def: 2400 },
    heat: { key: "heat", label: "Нагрев, °C", word: "нагрев", unit: "°C", min: 20, max: 120, step: 5, def: 60 }
  };
  /* шкала цвета фиксирована по сценарию и не плывёт от нагрузки */
  /* верх шкалы — максимум по всему диапазону ползунка нагрузки:
     изгиб F=240 → σmax 373,3 МПа < 400; кручение M=4800 → τmax 130,0 < 140;
     тепло ΔT=120 → 140 °C = 140. Значение поля никогда не выходит за шкалу. */
  var SCALE = {
    bend: { base: 0, max: 400, unit: "МПа", sym: "σ" },
    torsion: { base: 0, max: 140, unit: "МПа", sym: "τ" },
    heat: { base: 20, max: 140, unit: "°C", sym: "T" }
  };
  var KT = 2.8;

  /* ---------- состояние ---------- */
  var state = {
    scen: "bend", mat: "steel",
    fMin: 0, fMax: 186.7, unit: "МПа", sym: "σ",
    scaleMax: 400, fieldBase: 0,
    load: { force: 120, torque: 2400, heat: 60 },
    heatAmp: 0.6,
    probes: [], legendT: -1, zoom: 1, barBox: null, barPanel: null,
    bendW: 1.41, note: "", cutNote: ""
  };

  var nodes = [], faces = [], neigh = [];
  var W = 0, H = 0, dpr = 1, cx = 0, cy = 0, viewScale = 1;
  var yaw = -35, pitch = 30, deformN = 10;
  var dragging = false, dragId = null, lastX = 0, lastY = 0, dragMoved = 0, dragT = 0;
  var vYaw = 0, vPitch = 0, inertia = false;
  var anim = null, dirty = true, rafId = 0;
  var lastAria = "";
  var probeOn = false;
  var modelBox = { x0: 0, y0: 0, x1: 0, y1: 0 };
  var avoid = [];
  var colCache = {};

  var ISO_YAW = -35, ISO_PITCH = 30;
  /* Текущая предустановка вида: при большом масштабе деформации пластина
     уходит в профиль, и отверстие вырождается в щель. Для изометрии поднимаем
     камеру вместе с масштабом — поверхность остаётся видимой. */
  var viewKey = "iso";
  function isoPitchFor(dn) {
    /* подъём камеры нужен только изгибу: там поверхность уходит в профиль */
    if (state.scen !== "bend") return ISO_PITCH;
    return clamp(ISO_PITCH + 0.62 * dn, ISO_PITCH, 58);
  }
  var VIEWS = {
    iso: { yaw: -35, pitch: 30 },
    front: { yaw: -90, pitch: 0 },
    top: { yaw: -90, pitch: 80 }
  };

  function fmt(v) {
    var a = Math.abs(v);
    var s = a < 1 ? v.toFixed(2) : v.toFixed(1);
    return s.replace(".", ",");
  }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function fmtS(v) { return fmt(v).replace(/,0+$/, ""); }
  function rgb(c) { return "rgb(" + Math.round(c[0]) + "," + Math.round(c[1]) + "," + Math.round(c[2]) + ")"; }

  /* ---------- расчёт по формулам ---------- */
  function calcValues() {
    var m = MATS[state.mat], v = {}, sc = SCALE[state.scen];
    v.base = sc.base;
    v.scaleMax = sc.max;
    v.unit = sc.unit;
    v.sym = sc.sym;
    if (state.scen === "bend") {
      var I = B * T * T * T / 12;
      var sig = state.load.force * L * (T / 2) / I;
      v.fMax = sig * KT;
      v.bendW = state.load.force * L * L * L / (3 * m.E * I);
      v.note = "σmax " + fmtS(v.fMax) + " МПа при F = " + Math.round(state.load.force) +
        " Н · прогиб " + fmtS(v.bendW) + " мм · шкала 0…" + sc.max + " МПа";
      v.cutNote = "";
    } else if (state.scen === "torsion") {
      var J = Math.PI * (Math.pow(RO, 4) - Math.pow(RI, 4)) / 2;
      var G = m.E / (2 * (1 + m.nu));
      var tau = state.load.torque * 1000 * RO / J;
      var phi = state.load.torque * 1000 * L / (G * J) * 180 / Math.PI;
      v.fMax = tau;
      v.note = "τmax " + fmtS(tau) + " МПа при M = " + Math.round(state.load.torque) +
        " Н·м · закрутка " + fmtS(phi) + "° · шкала 0…" + sc.max + " МПа";
      v.cutNote = "снята четверть стенки у торца: 90°, 50 мм · τ от " + fmtS(tau * RI / RO) +
        " до " + fmtS(tau) + " МПа";
    } else {
      var dT = state.load.heat;
      v.fMax = 20 + dT;
      var sigTh = m.E * m.alpha * dT / (1 - m.nu);
      var bow = m.alpha * dT * L * L / (8 * T);
      v.heatAmp = bow;
      v.note = "σтерм " + fmtS(sigTh) + " МПа при ΔT = " + Math.round(dT) +
        " °C · прогиб " + fmtS(bow) + " мм · шкала 20…" + sc.max + " °C";
      v.cutNote = "";
    }
    v.note += " · E " + Math.round(m.E / 1000) + " ГПа";
    return v;
  }

  function applyCalc() {
    var v = calcValues();
    state.fMin = v.base;
    state.fMax = v.fMax;
    state.unit = v.unit;
    state.sym = v.sym;
    state.scaleMax = v.scaleMax;
    state.fieldBase = v.base;
    state.bendW = v.bendW || 1.2;
    state.heatAmp = v.heatAmp != null ? v.heatAmp : 0.6;
    state.note = v.note;
    state.cutNote = v.cutNote || "";
    if (elCalc) elCalc.textContent = v.note;
    var headB = root ? root.querySelector(".mvp-head b") : null;
    if (headB) headB.textContent = SCEN[state.scen].title;
    applyField();
    if (window.__mvp) { window.__mvp.scaleMax = state.scaleMax; window.__mvp.load = state.load; }
    updateLegend();
    updateAria();
    updateProbePanel();
  }

  /* физическое значение и доля шкалы — у каждого узла */
  function applyField() {
    var vB = state.fieldBase, vM = state.fMax;
    var span = Math.max(1e-9, state.scaleMax - vB);
    for (var k = 0; k < nodes.length; k++) {
      var n = nodes[k];
      var g = n.g != null ? n.g : (n.f != null ? n.f : 0);
      n.g = g;
      n.val = vB + (vM - vB) * g;
      n.f = clamp((n.val - vB) / span, 0, 1);
    }
  }

  /* ---------- поле / цвета ---------- */
  function nodeValue(n) { return n && n.val != null ? n.val : 0; }

  function mixColor(t, stops) {
    if (t <= 0) return stops[0][1];
    if (t >= 1) return stops[stops.length - 1][1];
    for (var i = 1; i < stops.length; i++) {
      if (t <= stops[i][0]) {
        var p = stops[i - 1], q = stops[i];
        var f = (t - p[0]) / (q[0] - p[0]);
        return [
          p[1][0] + (q[1][0] - p[1][0]) * f,
          p[1][1] + (q[1][1] - p[1][1]) * f,
          p[1][2] + (q[1][2] - p[1][2]) * f
        ];
      }
    }
    return stops[stops.length - 1][1];
  }

  function colorFor(t, shade) {
    var ti = clamp(Math.round(t * 64), 0, 64);
    var si = clamp(Math.round(shade * 20), 2, 20);
    var key = ti + ":" + si;
    var hit = colCache[key];
    if (hit) return hit;
    var c = mixColor(ti / 64, MATS[state.mat].stops);
    var k = si / 20;
    var out = rgb([c[0] * k, c[1] * k, c[2] * k]);
    colCache[key] = out;
    return out;
  }

  /* ---------- деформация ---------- */
  function defPos(x, y, z, dn) {
    if (state.scen === "torsion") {
      var th = 0.06 * dn * (x / L);
      var c = Math.cos(th), s = Math.sin(th);
      return { x: x, y: y * c - z * s, z: y * s + z * c };
    }
    if (state.scen === "heat") {
      var uh = x / L;
      var wh = state.heatAmp * dn * uh * uh;
      var sh = 2 * state.heatAmp * dn * uh / L;
      var ch = 1 / Math.sqrt(1 + sh * sh), snh = sh * ch;
      return { x: x - z * snh, y: y, z: wh + z * ch };
    }
    /* изгиб: сечение поворачивается по касательной к изогнутой оси.
       Без поворота каждый узел просто поднимался на w(x) и отверстие сминалось в щель
       (разные x получали разный подъём), при ×50 от круглого проёма оставалась полоска. */
    var uu = x / L;
    var amp = state.bendW * dn;
    var w = amp * uu * uu * (3 - uu) * 0.5;
    var slope = amp * (3 * uu - 1.5 * uu * uu) / L;
    var cb = 1 / Math.sqrt(1 + slope * slope), sb = slope * cb;
    return { x: x - z * sb, y: y, z: w + z * cb };
  }

  /* ---------- построение пластины ---------- */
  var HOLE_K = 32;
  var holeRim = { top: 0, bot: 0, cen: 0, n: 0 };

  function buildPlate(mode) {
    nodes = []; faces = []; colCache = {}; holeRim.n = 0;
    var dx = L / NX, dy = B / NY, base = [], i, j, k;
    for (j = 0; j < HN; j++) {
      for (i = 0; i < WN; i++) {
        var x = i * dx, y = -B / 2 + j * dy;
        var vx = x - HX, vy = y - HY, d = Math.sqrt(vx * vx + vy * vy), pushed = false;
        if (d < R) {
          if (d < 1e-6) { vx = 1; vy = 0; d = 1; }
          x = HX + vx / d * R; y = HY + vy / d * R; pushed = true;
        }
        base.push({ x: x, y: y, pushed: pushed, raw: 0 });
      }
    }
    /* обод отверстия — отдельное кольцо: по сетке 5 × 6 мм окружность не собрать */
    var ring = [];
    for (k = 0; k < HOLE_K; k++) {
      var ang = k / HOLE_K * Math.PI * 2;
      ring.push({ x: HX + Math.cos(ang) * R, y: HY + Math.sin(ang) * R, raw: 0 });
    }
    var rawMax = 0;
    function shape(node) {
      var px = node.x - HX, py = node.y - HY;
      var dist = Math.sqrt(px * px + py * py), raw;
      if (mode === "heat") {
        var u = node.x / L;
        raw = (1 - u) * 0.7 + 0.3 * Math.exp(-0.5 * Math.pow(dist / (2 * R), 2));
      } else {
        var b = Math.pow(Math.max(0, 1 - node.x / L), 1.2);
        var ur = (dist - R) / (R * 0.6);
        raw = b * (1 + 1.6 * Math.exp(-0.5 * ur * ur));
      }
      node.raw = raw;
      if (raw > rawMax) rawMax = raw;
    }
    for (k = 0; k < NN; k++) shape(base[k]);
    for (k = 0; k < HOLE_K; k++) shape(ring[k]);
    function gg(raw) { return rawMax > 0 ? clamp(raw / rawMax, 0.001, 1) : 0; }
    for (k = 0; k < NN; k++) {
      var r = base[k], gv = gg(r.raw);
      nodes[k] = { x: r.x, y: r.y, z: T / 2, g: gv, light: 1 };
      nodes[NN + k] = { x: r.x, y: r.y, z: -T / 2, g: gv, light: 0.55 };
    }
    var rimTop = nodes.length;
    for (k = 0; k < HOLE_K; k++) {
      var rk = ring[k], gk = gg(rk.raw);
      nodes.push({ x: rk.x, y: rk.y, z: T / 2, g: gk, light: 0.88, rim: true });
    }
    var rimBot = nodes.length;
    for (k = 0; k < HOLE_K; k++) {
      var rk2 = ring[k];
      nodes.push({ x: rk2.x, y: rk2.y, z: -T / 2, g: gg(rk2.raw), light: 0.4, rim: true });
    }
    var floorC = nodes.length;
    var cenN = { x: HX, y: HY, raw: 0 };
    shape(cenN);
    nodes.push({ x: HX, y: HY, z: -T / 2, g: gg(cenN.raw), light: 0.26, rim: true });
    holeRim.top = rimTop; holeRim.bot = rimBot; holeRim.cen = floorC; holeRim.n = HOLE_K;
    /* стенка отверстия: квад между верхним и нижним ободом.
       Дна нет: отверстие сквозное, низ стенки уходит в темноту.
       Свет по ободу — от верхней кромки к низу, чтобы толщина читалась. */
    for (k = 0; k < HOLE_K; k++) {
      var kn = (k + 1) % HOLE_K;
      faces.push({ a: rimTop + k, b: rimTop + kn, c: rimBot + kn, d: rimBot + k, kind: 3, f: 0 });
    }

    var idx = function (ii, jj) { return jj * WN + ii; };
    for (j = 0; j < NY; j++) {
      for (i = 0; i < NX; i++) {
        var a = idx(i, j), b1 = idx(i + 1, j), c = idx(i + 1, j + 1), e = idx(i, j + 1);
        var pushed = (base[a].pushed ? 1 : 0) + (base[b1].pushed ? 1 : 0) +
                     (base[c].pushed ? 1 : 0) + (base[e].pushed ? 1 : 0);
        if (pushed >= 3) continue;
        var sv = (nodes[a].g + nodes[b1].g + nodes[c].g + nodes[e].g) / 4;
        faces.push({ a: a, b: b1, c: c, d: e, kind: 0, f: sv });
        faces.push({ a: a + NN, b: b1 + NN, c: c + NN, d: e + NN, kind: 1, f: sv });
      }
    }
    for (j = 0; j < NY; j++) {
      var t0 = idx(NX, j), t1 = idx(NX, j + 1);
      faces.push({ a: t0, b: t0 + NN, c: t1 + NN, d: t1, kind: 2,
        f: (nodes[t0].g + nodes[t1].g) / 2 });
      var l0 = idx(0, j), l1 = idx(0, j + 1);
      faces.push({ a: l0, b: l0 + NN, c: l1 + NN, d: l1, kind: 5, f: 0 });
    }
    for (i = 0; i < NX; i++) {
      var ya = idx(i, NY), yb = idx(i + 1, NY);
      faces.push({ a: ya, b: yb, c: yb + NN, d: ya + NN, kind: 2,
        f: (nodes[ya].g + nodes[yb].g) / 2 });
      var za = idx(i, 0), zb = idx(i + 1, 0);
      faces.push({ a: za, b: za + NN, c: zb + NN, d: zb, kind: 2,
        f: (nodes[za].g + nodes[zb].g) / 2 });
    }
    buildNeigh();
  }

  /* ---------- построение вала ---------- */
  /* Вырез — снятая четверть стенки (90°) у ближнего торца, длина 50 мм (5 из 20 участков).
     Сектор посажен на видимую сторону: угол камеры (yaw −35°, pitch 30°) даёт th ≈ 135°,
     это j = 12 при 32 секторах, значит окно j = 8…16. */
  var CUT_FROM = 8, CUT_LEN = 8;              /* 8 секторов из 32 = 90° */
  var CUT_J0 = CUT_FROM, CUT_J1 = (CUT_FROM + CUT_LEN) % NC;
  var CUT_SEG = 5, CUT_I0 = NXA - CUT_SEG, CUT_X0 = L * CUT_I0 / NXA; /* снято x = 150…200 мм, ближний торец */
  function inCut(j) { return ((j - CUT_FROM + NC) % NC) < CUT_LEN; }

  function buildShaft() {
    nodes = []; faces = []; colCache = {}; holeRim.n = 0;
    var i, j, m, th, x, c, s, light, start;
    for (i = 0; i <= NXA; i++) {
      x = L * i / NXA;
      for (j = 0; j <= NC; j++) {
        th = j / NC * Math.PI * 2;
        c = Math.cos(th); s = Math.sin(th);
        light = 0.52 + 0.5 * Math.max(0, 0.32 * c + 0.95 * s);
        nodes.push({ x: x, y: RO * c, z: RO * s, g: 1, light: light });
      }
    }
    for (i = 0; i < NXA; i++) {
      for (j = 0; j < NC; j++) {
        if (inCut(j) && i >= CUT_I0) continue;   /* стенка снята только у ближнего торца */
        var a = i * (NC + 1) + j, b = a + NC + 1;
        faces.push({ a: a, b: b, c: b + 1, d: a + 1, kind: 0, f: 1, barrel: true });
      }
    }
    function cap(x, skipCut) {
      var st = nodes.length;
      for (m = 0; m <= NRC; m++) {
        var r = RI + (RO - RI) * m / NRC;
        for (j = 0; j <= NC; j++) {
          th = j / NC * Math.PI * 2;
          nodes.push({ x: x, y: r * Math.cos(th), z: r * Math.sin(th), g: r / RO,
            light: 0.62 + 0.34 * m / NRC });
        }
      }
      for (m = 0; m < NRC; m++) {
        var rr = (RI + (RO - RI) * (m + 0.5) / NRC) / RO;
        for (j = 0; j < NC; j++) {
          if (skipCut && inCut(j)) continue;   /* в снятом секторе торца нет */
          var q = st + m * (NC + 1) + j;
          faces.push({ a: q, b: q + NC + 1, c: q + NC + 2, d: q + 1, kind: 1, f: rr });
        }
      }
    }
    cap(0, false); cap(L, true);
    start = nodes.length;
    for (i = 0; i <= NXA; i++) {
      x = L * i / NXA;
      for (j = 0; j <= NC; j++) {
        th = j / NC * Math.PI * 2;
        /* внутренняя стенка: свет по обращённости к камере, не глухая тень */
        light = 0.62 + 0.40 * Math.max(0, -(0.32 * Math.cos(th) + 0.95 * Math.sin(th)));
        nodes.push({ x: x, y: RI * Math.cos(th), z: RI * Math.sin(th), g: RI / RO, light: light });
      }
    }
    for (i = 0; i < NXA; i++) {
      for (j = 0; j < NC; j++) {
        var p0 = start + i * (NC + 1) + j, p1 = p0 + NC + 1;
        faces.push({ a: p0, b: p0 + 1, c: p1 + 1, d: p1, kind: 2, f: RI / RO });
      }
    }
    /* торцы выреза: радиальный разрез стенки в двух плоскостях, x = CUT_X0…L */
    var planes = [CUT_J0, CUT_J1];
    for (var pi = 0; pi < planes.length; pi++) {
      var jc = planes[pi];
      th = jc / NC * Math.PI * 2;
      c = Math.cos(th); s = Math.sin(th);
      var stc = nodes.length;
      for (i = 0; i <= CUT_SEG; i++) {
        for (m = 0; m <= NRC; m++) {
          var rc = RI + (RO - RI) * m / NRC;
          nodes.push({
            x: L * (CUT_I0 + i) / NXA, y: rc * c, z: rc * s,
            g: rc / RO, light: 0.60 + 0.36 * m / NRC
          });
        }
      }
      for (i = 0; i < CUT_SEG; i++) {
        for (m = 0; m < NRC; m++) {
          var w0 = stc + i * (NRC + 1) + m, w1 = w0 + NRC + 1;
          faces.push({ a: w0, b: w1, c: w1 + 1, d: w0 + 1, kind: 6,
            f: (RI + (RO - RI) * (m + 0.5) / NRC) / RO });
        }
      }
    }
    /* торец снятого блока: кольцевая ступенька в плоскости x = CUT_X0 */
    var ste = nodes.length;
    for (j = CUT_FROM; j <= CUT_FROM + CUT_LEN; j++) {
      th = j / NC * Math.PI * 2;
      c = Math.cos(th); s = Math.sin(th);
      for (m = 0; m <= NRC; m++) {
        var re = RI + (RO - RI) * m / NRC;
        nodes.push({ x: CUT_X0, y: re * c, z: re * s, g: re / RO,
          light: 0.66 + 0.30 * m / NRC });
      }
    }
    for (j = 0; j < CUT_LEN; j++) {
      for (m = 0; m < NRC; m++) {
        var s0 = ste + j * (NRC + 1) + m, s1 = s0 + NRC + 1;
        faces.push({ a: s0, b: s0 + 1, c: s1 + 1, d: s1, kind: 6,
          f: (RI + (RO - RI) * (m + 0.5) / NRC) / RO });
      }
    }
    buildNeigh();
  }

  function buildNeigh() {
    neigh = new Array(nodes.length);
    for (var i = 0; i < nodes.length; i++) neigh[i] = {};
    function link(a, b) {
      if (a == null || b == null || a === b) return;
      neigh[a][b] = 1; neigh[b][a] = 1;
    }
    for (var k = 0; k < faces.length; k++) {
      var f = faces[k];
      link(f.a, f.b); link(f.b, f.c); link(f.c, f.d); link(f.d, f.a);
      link(f.a, f.c);
    }
  }

  function gradientAt(i) {
    var n = nodes[i];
    if (!n) return 0;
    var nb = neigh[i], best = 0, key;
    if (!nb) return 0;
    for (key in nb) {
      if (!nb.hasOwnProperty(key)) continue;
      var q = nodes[key];
      if (!q) continue;
      var dx = q.x - n.x, dy = q.y - n.y, dz = q.z - n.z;
      var d = Math.sqrt(dx * dx + dy * dy + dz * dz);
      if (d < 1e-6) continue;
      var g = Math.abs(nodeValue(q) - nodeValue(n)) / d;
      if (g > best) best = g;
    }
    return best;
  }

  /* ---------- проекция ---------- */
  var CAM_D = 700;

  function basisAt(yawDeg, pitchDeg) {
    var A = yawDeg * Math.PI / 180, P = pitchDeg * Math.PI / 180;
    var ca = Math.cos(A), sa = Math.sin(A), cp = Math.cos(P), sp = Math.sin(P);
    return {
      rx: -sa, ry: ca,
      ux: -sp * ca, uy: -sp * sa, uz: cp,
      wx: cp * ca, wy: cp * sa, wz: sp
    };
  }

  function projectAll(yawDeg, pitchDeg, dn, sc, ox, oy) {
    var bs = basisAt(yawDeg, pitchDeg);
    var n, px, py, pz, dep, f, k, d;
    for (k = 0; k < nodes.length; k++) {
      n = nodes[k];
      d = defPos(n.x, n.y, n.z, dn);
      px = d.x - L / 2;
      py = d.y;
      pz = d.z;
      dep = px * bs.wx + py * bs.wy + pz * bs.wz;
      f = CAM_D / Math.max(260, CAM_D - dep);
      n.sx = ox + (px * bs.rx + py * bs.ry) * f * sc;
      n.sy = oy - (px * bs.ux + py * bs.uy + pz * bs.uz) * f * sc;
      n.depth = dep;
    }
    bs.sc = sc; bs.ox = ox; bs.oy = oy;
    return bs;
  }

  function projDef(bs, x, y, z, dn) {
    var d = defPos(x, y, z, dn);
    var px = d.x - L / 2, py = d.y, pz = d.z;
    var dep = px * bs.wx + py * bs.wy + pz * bs.wz;
    var f = CAM_D / Math.max(260, CAM_D - dep);
    return {
      x: bs.ox + (px * bs.rx + py * bs.ry) * f * bs.sc,
      y: bs.oy - (px * bs.ux + py * bs.uy + pz * bs.uz) * f * bs.sc,
      depth: dep
    };
  }

  /* выпуклая оболочка проекции обода: силуэт сквозного цилиндра.
     При косом ракурсе верхний и нижний обод расходятся, и проём — их оболочка,
     а не только верхняя кромка (иначе отверстие сжимается в щель). */
  function hullPts(pts) {
    var p = pts.slice().sort(function (a, b) { return a.x - b.x || a.y - b.y; });
    var cross = function (o, a, b) {
      return (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x);
    };
    var lower = [], upper = [], i;
    for (i = 0; i < p.length; i++) {
      while (lower.length >= 2 && cross(lower[lower.length - 2], lower[lower.length - 1], p[i]) <= 0) lower.pop();
      lower.push(p[i]);
    }
    for (i = p.length - 1; i >= 0; i--) {
      while (upper.length >= 2 && cross(upper[upper.length - 2], upper[upper.length - 1], p[i]) <= 0) upper.pop();
      upper.push(p[i]);
    }
    lower.pop(); upper.pop();
    return lower.concat(upper);
  }

  /* ---------- размеры и вписывание ---------- */
  function bboxAt(yawDeg, pitchDeg, dn) {
    projectAll(yawDeg, pitchDeg, dn, 1, 0, 0);
    var x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9, k, n;
    for (k = 0; k < nodes.length; k++) {
      n = nodes[k];
      if (n.sx < x0) x0 = n.sx;
      if (n.sx > x1) x1 = n.sx;
      if (n.sy < y0) y0 = n.sy;
      if (n.sy > y1) y1 = n.sy;
    }
    return { x0: x0, y0: y0, x1: x1, y1: y1 };
  }

  function fit() {
    if (!W || !nodes.length) return;
    var iso = bboxAt(ISO_YAW, ISO_PITCH, deformN);
    var fr = bboxAt(-90, 0, deformN);
    var tp = bboxAt(-90, 80, deformN);
    var ux0 = Math.min(iso.x0, fr.x0, tp.x0);
    var uy0 = Math.min(iso.y0, fr.y0, tp.y0);
    var ux1 = Math.max(iso.x1, fr.x1, tp.x1);
    var uy1 = Math.max(iso.y1, fr.y1, tp.y1);
    var lpad = 16, rpad = W < 560 ? 92 : 108, tpad = 48, bpad = 34;
    var aw = Math.max(60, W - lpad - rpad);
    var ah = Math.max(50, H - tpad - bpad);
    var bw = Math.max(30, ux1 - ux0), bh = Math.max(24, uy1 - uy0);
    viewScale = Math.min(aw / bw, ah / bh) * 0.94;
    cx = lpad + aw / 2 - viewScale * (ux0 + ux1) / 2;
    cy = tpad + ah / 2 - viewScale * (uy0 + uy1) / 2;
    dirty = true;
  }

  /* ---------- отрисовка ---------- */
  function roundRect(x, y, w, h, r) {
    var rr = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + rr, y);
    ctx.lineTo(x + w - rr, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + rr);
    ctx.lineTo(x + w, y + h - rr);
    ctx.quadraticCurveTo(x + w, y + h, x + w - rr, y + h);
    ctx.lineTo(x + rr, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - rr);
    ctx.lineTo(x, y + rr);
    ctx.quadraticCurveTo(x, y, x + rr, y);
    ctx.closePath();
  }

  function rectOf(el) {
    if (!el || el.hidden) return null;
    var cr = canvas.getBoundingClientRect();
    var r = el.getBoundingClientRect();
    if (!r.width || !r.height) return null;
    return {
      x0: r.left - cr.left - 4, y0: r.top - cr.top - 4,
      x1: r.right - cr.left + 4, y1: r.bottom - cr.top + 4
    };
  }

  function hits(b, r, pad) {
    pad = pad || 0;
    return b.x0 < r.x1 + pad && b.x1 > r.x0 - pad &&
           b.y0 < r.y1 + pad && b.y1 > r.y0 - pad;
  }

  function blocked(b) {
    for (var i = 0; i < avoid.length; i++) {
      if (hits(b, avoid[i], 2)) return true;
    }
    return false;
  }

  function drawTag(text, bx, by, bw, bh, color) {
    roundRect(bx, by, bw, bh, 4);
    ctx.fillStyle = "rgba(7,12,17,0.82)";
    ctx.fill();
    ctx.strokeStyle = "rgba(130,150,170,0.3)";
    ctx.lineWidth = 1;
    ctx.stroke();
    ctx.fillStyle = color || "#c3cfda";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(text, bx + 6, by + bh / 2 + 0.5);
  }

  function outsideBox(ax, ay, bw, bh) {
    var cands = [
      { x0: clamp(ax - bw / 2, 4, W - bw - 4), y0: modelBox.y1 + 10 },
      { x0: clamp(ax - bw / 2, 4, W - bw - 4), y0: modelBox.y0 - bh - 10 },
      { x0: modelBox.x0 - bw - 10, y0: clamp(ay - bh / 2, 4, H - bh - 4) },
      { x0: modelBox.x1 + 10, y0: clamp(ay - bh / 2, 4, H - bh - 4) }
    ];
    for (var i = 0; i < cands.length; i++) {
      var c = cands[i];
      if (c.x0 < 4 || c.y0 < 4 || c.x0 + bw > W - 4 || c.y0 + bh > H - 4) continue;
      var box = { x0: c.x0, y0: c.y0, x1: c.x0 + bw, y1: c.y0 + bh };
      if (!blocked(box)) return box;
    }
    return null;
  }

  function placeLabel(text, ax, ay, order, color) {
    labelTexts.push(text);
    var tw = ctx.measureText(text).width;
    var bw = tw + 12, bh = 16, i;
    var chosen = null;
    for (i = 0; i < order.length; i++) {
      var side = order[i], bx, by;
      if (side === "above") { bx = ax - bw / 2; by = ay - bh - 9; }
      else if (side === "below") { bx = ax - bw / 2; by = ay + 9; }
      else if (side === "left") { bx = ax - bw - 11; by = ay - bh / 2; }
      else { bx = ax + 11; by = ay - bh / 2; }
      bx = clamp(bx, 4, Math.max(4, W - bw - 4));
      by = clamp(by, 4, Math.max(4, H - bh - 4));
      var box = { x0: bx, y0: by, x1: bx + bw, y1: by + bh };
      if (!blocked(box)) { chosen = box; break; }
    }
    if (!chosen) chosen = outsideBox(ax, ay, bw, bh);
    if (!chosen) {
      chosen = { x0: clamp(ax - bw / 2, 4, W - bw - 4),
                 y0: clamp(modelBox.y0 - bh - 10, 4, H - bh - 4) };
      chosen.x1 = chosen.x0 + bw;
      chosen.y1 = chosen.y0 + bh;
    }
    var lx = clamp(ax, chosen.x0 + 4, chosen.x1 - 4);
    var ly = clamp(ay, chosen.y0, chosen.y1);
    if (Math.abs(lx - ax) + Math.abs(ly - ay) > 14) {
      ctx.strokeStyle = "rgba(150,170,190,0.32)";
      ctx.lineWidth = 1;
      ctx.setLineDash([2, 3]);
      ctx.beginPath();
      ctx.moveTo(ax, ay);
      ctx.lineTo(lx, ly);
      ctx.stroke();
      ctx.setLineDash([]);
    }
    drawTag(text, chosen.x0, chosen.y0, bw, bh, color);
    avoid.push({ x0: chosen.x0 - 2, y0: chosen.y0 - 2,
                 x1: chosen.x0 + bw + 2, y1: chosen.y0 + bh + 2 });
    return chosen;
  }

  function drawLegendBar() {
    var mn = state.fieldBase, mx = state.scaleMax, i;
    ctx.font = "9.5px ui-monospace, SFMono-Regular, Consolas, monospace";
    var labels = [], lw = 0;
    for (i = 0; i < 5; i++) {
      var v = mx - (mx - mn) * (i / 4);
      var t = fmtS(v) + (i === 0 ? " " + state.unit : "");
      labels.push(t);
      lw = Math.max(lw, ctx.measureText(t).width);
    }
    var barH = clamp(Math.round(H * 0.28), 78, 132), barW = 9, padX = 8;
    var pw = barW + 8 + lw + padX * 2;
    var px = W - 14 - pw, py = 44, ph = barH + 20;
    roundRect(px, py, pw, ph, 6);
    ctx.fillStyle = "rgba(8,13,19,0.72)";
    ctx.fill();
    ctx.strokeStyle = "rgba(120,140,160,0.22)";
    ctx.lineWidth = 1;
    ctx.stroke();
    var bx = px + padX, by = py + 10;
    var st = MATS[state.mat].stops, parts = [];
    for (i = 0; i < st.length; i++) {
      parts.push(rgb(st[i][1]) + " " + Math.round(st[i][0] * 100) + "%");
    }
    var grad = ctx.createLinearGradient(0, by + barH, 0, by);
    for (i = 0; i < st.length; i++) grad.addColorStop(st[i][0], rgb(st[i][1]));
    ctx.fillStyle = grad;
    ctx.fillRect(bx, by, barW, barH);
    ctx.strokeStyle = "rgba(255,255,255,0.12)";
    ctx.strokeRect(bx + 0.5, by + 0.5, barW - 1, barH - 1);
    ctx.fillStyle = "rgba(186,200,214,0.92)";
    ctx.textBaseline = "middle";
    ctx.textAlign = "left";
    for (i = 0; i < 5; i++) {
      var ty = by + barH * (i / 4);
      ctx.fillText(labels[i], bx + barW + 6, ty);
      if (i > 0 && i < 4) {
        ctx.fillStyle = "rgba(255,255,255,0.22)";
        ctx.fillRect(bx + barW - 3, ty, 3, 1);
        ctx.fillStyle = "rgba(186,200,214,0.92)";
      }
    }
    ctx.textBaseline = "alphabetic";
    state.barBox = { x0: bx, y0: by, x1: bx + barW, y1: by + barH };
    state.barPanel = { x0: px, y0: py, x1: px + pw, y1: py + ph };
    avoid.push(state.barPanel);
    ctx.font = "11px ui-monospace, SFMono-Regular, Consolas, monospace";
  }

  function drawScoreTags() {
    var bh = 16, i;
    var tags = [];
    tags.push({ t: state.sym + "max " + fmtS(state.fMax) + " " + state.unit, c: "#e8a7a2" });
    if (state.scen === "torsion") {
      tags.push({ t: state.sym + "min " + fmtS(state.fMax * RI / RO) + " " + state.unit +
        " (r " + RI + " мм)", c: "#b9d7ea" });
    }
    tags.push({ t: "шкала " + fmtS(state.fieldBase) + "…" + fmtS(state.scaleMax) + " " + state.unit,
                c: "#9fd3a8" });
    var bw = 0;
    for (i = 0; i < tags.length; i++) {
      bw = Math.max(bw, ctx.measureText(tags[i].t).width);
    }
    bw += 12;
    var nT = tags.length, lr = state.barPanel || null;
    var top = lr ? Math.min(lr.y1 + 7, H - nT * bh - (nT - 1) * 4 - 10) : 16;
    if (top < 4) top = 4;
    var spots = [
      { x0: W - bw - 10, y0: top },
      { x0: W - bw - 10, y0: Math.max(4, top - nT * bh - 6) },
      { x0: 10, y0: H - nT * bh - (nT - 1) * 4 - 10 },
      { x0: W - bw - 10, y0: 14 }
    ];
    var use = null;
    for (i = 0; i < spots.length; i++) {
      var s = spots[i];
      if (s.x0 < 4 || s.y0 < 4 || s.y0 + nT * bh + (nT - 1) * 4 + 4 > H - 4) continue;
      var ok = true, jj;
      for (jj = 0; jj < nT; jj++) {
        var bj = { x0: s.x0, y0: s.y0 + jj * (bh + 4), x1: s.x0 + bw,
                   y1: s.y0 + jj * (bh + 4) + bh };
        if (blocked(bj)) { ok = false; break; }
      }
      if (ok) { use = { x0: s.x0, y0: s.y0 }; break; }
    }
    if (!use) use = { x0: W - bw - 10, y0: Math.max(4, H - nT * bh - (nT - 1) * 4 - 10) };
    for (i = 0; i < nT; i++) {
      drawTag(tags[i].t, use.x0, use.y0 + i * (bh + 4), bw, bh, tags[i].c);
    }
    avoid.push({ x0: use.x0 - 2, y0: use.y0 - 2, x1: use.x0 + bw + 2,
                 y1: use.y0 + nT * bh + (nT - 1) * 4 + 2 });
  }

  function strokePath(idxs, color, width) {
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.beginPath();
    for (var k = 0; k < idxs.length; k++) {
      var n = nodes[idxs[k]];
      if (!n) continue;
      if (k === 0) ctx.moveTo(n.sx, n.sy);
      else ctx.lineTo(n.sx, n.sy);
    }
    ctx.stroke();
  }

  function drawIsoLine(off, level, color, width) {
    var idx = function (ii, jj) { return off + jj * WN + ii; };
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.beginPath();
    for (var j = 0; j < NY; j++) {
      for (var i = 0; i < NX; i++) {
        var c = [nodes[idx(i, j)], nodes[idx(i + 1, j)],
                 nodes[idx(i + 1, j + 1)], nodes[idx(i, j + 1)]];
        if (!c[0] || !c[1] || !c[2] || !c[3]) continue;
        var es = [[0, 1], [1, 2], [2, 3], [3, 0]], pts = [];
        for (var e = 0; e < 4; e++) {
          var p = c[es[e][0]], q = c[es[e][1]];
          if ((p.f - level) * (q.f - level) < 0) {
            var t = (level - p.f) / (q.f - p.f);
            pts.push({ x: p.sx + (q.sx - p.sx) * t, y: p.sy + (q.sy - p.sy) * t });
          }
        }
        if (pts.length >= 2) {
          ctx.moveTo(pts[0].x, pts[0].y);
          ctx.lineTo(pts[1].x, pts[1].y);
          if (pts.length === 4) {
            ctx.moveTo(pts[2].x, pts[2].y);
            ctx.lineTo(pts[3].x, pts[3].y);
          }
        }
      }
    }
    ctx.stroke();
  }

  function drawCutFrame(bs) {
    if (state.scen !== "torsion") return;
    var i, jj, pi;
    var planes = [CUT_J0, CUT_J1];
    ctx.lineWidth = 1;
    ctx.strokeStyle = "rgba(10,15,21,0.62)";
    /* две радиальные кромки выреза вдоль оси: наружная и внутренняя */
    for (pi = 0; pi < planes.length; pi++) {
      var th = planes[pi] / NC * Math.PI * 2, c = Math.cos(th), s = Math.sin(th);
      ctx.beginPath();
      for (i = 0; i <= CUT_SEG; i++) {
        var q = projDef(bs, L * (CUT_I0 + i) / NXA, RO * c, RO * s, deformN);
        if (i === 0) ctx.moveTo(q.x, q.y); else ctx.lineTo(q.x, q.y);
      }
      ctx.stroke();
      ctx.beginPath();
      for (i = 0; i <= CUT_SEG; i++) {
        var q3 = projDef(bs, L * (CUT_I0 + i) / NXA, RI * c, RI * s, deformN);
        if (i === 0) ctx.moveTo(q3.x, q3.y); else ctx.lineTo(q3.x, q3.y);
      }
      ctx.strokeStyle = "rgba(10,15,21,0.42)";
      ctx.stroke();
      ctx.strokeStyle = "rgba(10,15,21,0.62)";
    }
    /* дуги по кромкам: у ступеньки — наружная и внутренняя, у переднего торца — только
       край расточки (наружной дуги там нет: сектор снят) */
    for (var xe = 0; xe < 2; xe++) {
      var xx = xe ? L : CUT_X0;
      var rads = xe ? [RI] : [RO, RI];
      var r0 = xe ? 1 : 0;
      for (var ri = 0; ri < rads.length; ri++) {
        ctx.beginPath();
        for (jj = 0; jj <= CUT_LEN; jj++) {
          var th2 = ((CUT_FROM + jj) % NC) / NC * Math.PI * 2;
          var q2 = projDef(bs, xx, rads[ri] * Math.cos(th2), rads[ri] * Math.sin(th2), deformN);
          if (jj === 0) ctx.moveTo(q2.x, q2.y); else ctx.lineTo(q2.x, q2.y);
        }
        var outer = (ri + r0) === 0;
        ctx.strokeStyle = outer ? "rgba(8,12,18,0.72)" : "rgba(8,12,18,0.45)";
        ctx.lineWidth = outer ? 1.1 : 0.9;
        ctx.stroke();
      }
    }
    /* светлая кромка ступеньки: граница снятого блока читается как объём */
    ctx.beginPath();
    for (jj = 0; jj <= CUT_LEN; jj++) {
      var th3 = ((CUT_FROM + jj) % NC) / NC * Math.PI * 2;
      var q4 = projDef(bs, CUT_X0, RO * Math.cos(th3), RO * Math.sin(th3), deformN);
      if (jj === 0) ctx.moveTo(q4.x, q4.y); else ctx.lineTo(q4.x, q4.y);
    }
    ctx.strokeStyle = "rgba(228,240,250,0.42)";
    ctx.lineWidth = 0.9;
    ctx.stroke();
    ctx.lineWidth = 1;
  }

  function drawIsotherms() {
    var span = Math.max(1e-9, state.scaleMax - state.fieldBase);
    var fhi = clamp((state.fMax - state.fieldBase) / span, 0.05, 1);
    var levels = [0.18, 0.36, 0.54, 0.72, 0.88];
    var off = pitch >= 0 ? 0 : NN;
    for (var l = 0; l < levels.length; l++) {
      drawIsoLine(off, fhi * levels[l], "rgba(5,9,14,0.82)", 1.7);
    }
  }

  function drawTorsionFringes(bs) {
    var nf = 6, k, i;
    ctx.strokeStyle = "rgba(255,255,255,0.13)";
    ctx.lineWidth = 1.2;
    for (k = 0; k < nf; k++) {
      var started = false;
      ctx.beginPath();
      for (i = 0; i <= 48; i++) {
        var u = i / 48, th = k / nf * Math.PI * 2 + u * 1.7;
        var y = RO * Math.cos(th), z = RO * Math.sin(th);
        var vis = Math.cos(th) * bs.wy + Math.sin(th) * bs.wz;
        var p = projDef(bs, L * u, y, z, deformN);
        if (vis > 0) {
          if (!started) { ctx.moveTo(p.x, p.y); started = true; }
          else ctx.lineTo(p.x, p.y);
        } else started = false;
      }
      ctx.stroke();
    }
  }

  /* ---------- сетка трубы (21 кольцо × 32 образующие) ---------- */
  /* Линии рисуются поверх залитых граней по видимой стороне: тонкие, alpha 0,10–0,18.
     На вырезе и торцах — своя сетка: радиальные спицы на кольцевых торцах и на ступеньке,
     продольные и радиальные линии на плоскостях среза. */
  var gridStats = { lines: 0, rings: 0, segs: 0, hidden: 0 };
  var labelTexts = [];

  function drawShaftGrid(bs) {
    if (state.scen !== "torsion") return;
    var j, i, th, c, s, q, pen, jj;
    gridStats.lines = 0; gridStats.rings = 0; gridStats.segs = 0; gridStats.hidden = 0;

    /* 32 образующие по наружной стенке; j = NC совпадает с j = 0 — не дублируем */
    ctx.lineWidth = 0.5;
    ctx.strokeStyle = "rgba(235,244,253,0.17)";
    for (j = 0; j < NC; j++) {
      th = j / NC * Math.PI * 2; c = Math.cos(th); s = Math.sin(th);
      if (c * bs.wy + s * bs.wz <= 0.02) { gridStats.hidden++; continue; }   /* обратная сторона закрыта телом */
      ctx.beginPath(); pen = false;
      for (i = 0; i <= NXA; i++) {
        if (inCut(j) && i > CUT_I0) { pen = false; continue; }   /* стенка снята */
        q = projDef(bs, L * i / NXA, RO * c, RO * s, deformN);
        if (!pen) { ctx.moveTo(q.x, q.y); pen = true; } else { ctx.lineTo(q.x, q.y); gridStats.segs++; }
      }
      ctx.stroke();
      gridStats.lines++;
    }

    /* 21 кольцо по длине */
    ctx.strokeStyle = "rgba(235,244,253,0.16)";
    for (i = 0; i <= NXA; i++) {
      ctx.beginPath(); pen = false;
      for (j = 0; j <= NC; j++) {
        jj = j % NC;
        th = jj / NC * Math.PI * 2; c = Math.cos(th); s = Math.sin(th);
        if (c * bs.wy + s * bs.wz <= 0.02 || (inCut(jj) && i > CUT_I0)) { pen = false; continue; }
        q = projDef(bs, L * i / NXA, RO * c, RO * s, deformN);
        if (!pen) { ctx.moveTo(q.x, q.y); pen = true; } else { ctx.lineTo(q.x, q.y); gridStats.segs++; }
      }
      ctx.stroke();
      gridStats.rings++;
    }

    /* внутренняя стенка в окне выреза: продолжение сетки вглубь */
    ctx.strokeStyle = "rgba(224,236,248,0.10)";
    ctx.lineWidth = 0.45;
    for (j = 0; j < NC; j++) {
      if (!inCut(j)) continue;
      th = j / NC * Math.PI * 2; c = Math.cos(th); s = Math.sin(th);
      ctx.beginPath();
      for (i = CUT_I0; i <= NXA; i++) {
        q = projDef(bs, L * i / NXA, RI * c, RI * s, deformN);
        if (i === CUT_I0) ctx.moveTo(q.x, q.y); else ctx.lineTo(q.x, q.y);
      }
      ctx.stroke();
    }
    for (i = CUT_I0; i <= NXA; i++) {
      ctx.beginPath(); pen = false;
      for (j = 0; j <= NC; j++) {
        jj = j % NC;
        if (!inCut(jj)) { pen = false; continue; }
        th = jj / NC * Math.PI * 2;
        q = projDef(bs, L * i / NXA, RI * Math.cos(th), RI * Math.sin(th), deformN);
        if (!pen) { ctx.moveTo(q.x, q.y); pen = true; } else ctx.lineTo(q.x, q.y);
      }
      ctx.stroke();
    }

    /* плоскости среза: продольные линии по толщине и радиальные по шагам вала */
    ctx.strokeStyle = "rgba(9,14,20,0.30)";
    ctx.lineWidth = 0.5;
    var planes = [CUT_J0, CUT_J1], pi, m, rr;
    for (pi = 0; pi < planes.length; pi++) {
      th = planes[pi] / NC * Math.PI * 2; c = Math.cos(th); s = Math.sin(th);
      for (m = 1; m < NRC; m++) {
        rr = RI + (RO - RI) * m / NRC;
        ctx.beginPath();
        for (i = 0; i <= CUT_SEG; i++) {
          q = projDef(bs, L * (CUT_I0 + i) / NXA, rr * c, rr * s, deformN);
          if (i === 0) ctx.moveTo(q.x, q.y); else ctx.lineTo(q.x, q.y);
        }
        ctx.stroke();
      }
      for (i = 0; i <= CUT_SEG; i++) {
        ctx.beginPath();
        for (m = 0; m <= NRC; m++) {
          rr = RI + (RO - RI) * m / NRC;
          q = projDef(bs, L * (CUT_I0 + i) / NXA, rr * c, rr * s, deformN);
          if (m === 0) ctx.moveTo(q.x, q.y); else ctx.lineTo(q.x, q.y);
        }
        ctx.stroke();
      }
    }

    /* кольцевая ступенька x = CUT_X0: радиальные спицы в секторе среза */
    for (j = CUT_FROM; j <= CUT_FROM + CUT_LEN; j++) {
      th = j / NC * Math.PI * 2; c = Math.cos(th); s = Math.sin(th);
      ctx.beginPath();
      for (m = 0; m <= NRC; m++) {
        rr = RI + (RO - RI) * m / NRC;
        q = projDef(bs, CUT_X0, rr * c, rr * s, deformN);
        if (m === 0) ctx.moveTo(q.x, q.y); else ctx.lineTo(q.x, q.y);
      }
      ctx.stroke();
    }

    /* торцы трубы: радиальные спицы по 32 секторам и кольца по толщине */
    var capX = [0, L];
    for (var ci2 = 0; ci2 < 2; ci2++) {
      var xc = capX[ci2];
      var facing = xc === L ? bs.wx : -bs.wx;      /* торец виден, если нормаль к камере */
      if (facing <= 0.02) continue;
      for (j = 0; j < NC; j++) {
        if (xc === L && inCut(j)) continue;        /* на переднем торце сектор снят */
        th = j / NC * Math.PI * 2; c = Math.cos(th); s = Math.sin(th);
        ctx.beginPath();
        for (m = 0; m <= NRC; m++) {
          rr = RI + (RO - RI) * m / NRC;
          q = projDef(bs, xc, rr * c, rr * s, deformN);
          if (m === 0) ctx.moveTo(q.x, q.y); else ctx.lineTo(q.x, q.y);
        }
        ctx.stroke();
      }
      for (m = 2; m < NRC; m += 2) {
        rr = RI + (RO - RI) * m / NRC;
        ctx.beginPath(); pen = false;
        for (j = 0; j <= NC; j++) {
          jj = j % NC;
          if (xc === L && inCut(jj)) { pen = false; continue; }
          th = jj / NC * Math.PI * 2;
          q = projDef(bs, xc, rr * Math.cos(th), rr * Math.sin(th), deformN);
          if (!pen) { ctx.moveTo(q.x, q.y); pen = true; } else ctx.lineTo(q.x, q.y);
        }
        ctx.stroke();
      }
    }
  }

  /* ---------- момент: дуга вокруг оси трубы у переднего торца ---------- */
  function arrowHead(x, y, dx, dy, size, color) {
    var m = Math.sqrt(dx * dx + dy * dy) || 1;
    var a = Math.atan2(dy / m, dx / m);
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x - size * Math.cos(a - 0.44), y - size * Math.sin(a - 0.44));
    ctx.lineTo(x - size * Math.cos(a + 0.44), y - size * Math.sin(a + 0.44));
    ctx.closePath();
    ctx.fillStyle = color;
    ctx.fill();
  }

  function drawMomentArrow(bs) {
    if (state.scen !== "torsion") return;
    var r = RO * 1.36, x = L + 8, steps = 44, i, t;
    var a0 = 0.78 * Math.PI, a1 = a0 + 1.62 * Math.PI;
    var pts = [];
    for (i = 0; i <= steps; i++) {
      t = a0 + (a1 - a0) * i / steps;
      pts.push(projDef(bs, x, r * Math.cos(t), r * Math.sin(t), deformN));
    }
    ctx.strokeStyle = "rgba(255,206,110,0.82)";
    ctx.lineWidth = 1.9;
    ctx.beginPath();
    for (i = 0; i < pts.length; i++) {
      if (i === 0) ctx.moveTo(pts[i].x, pts[i].y); else ctx.lineTo(pts[i].x, pts[i].y);
    }
    ctx.stroke();
    var last = pts[pts.length - 1], prev = pts[pts.length - 4];
    arrowHead(last.x, last.y, last.x - prev.x, last.y - prev.y, 10.5, "rgba(255,206,110,0.95)");
    var mid = pts[Math.round(steps * 0.62)];
    placeLabel("M = " + Math.round(state.load.torque) + " Н·м", mid.x, mid.y,
               ["right", "above", "left", "below"], "#ffce6e");
  }

  function render() {
    if (!W || !H || !nodes.length) return;
    labelTexts = [];
    applyField();
    var sc = viewScale * state.zoom;
    var ox = W / 2 + (cx - W / 2) * state.zoom;
    var oy = H / 2 + (cy - H / 2) * state.zoom;
    var bs = projectAll(yaw, pitch, deformN, sc, ox, oy);

    var bg = ctx.createRadialGradient(W * 0.42, H * 0.38, 8, W * 0.5, H * 0.5, Math.max(W, H) * 0.78);
    bg.addColorStop(0, "#131e28");
    bg.addColorStop(1, "#090e14");
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);

    var i, j, k, f, n;

    for (k = 0; k < faces.length; k++) {
      f = faces[k];
      f.depth = (nodes[f.a].depth + nodes[f.b].depth + nodes[f.c].depth + nodes[f.d].depth) * 0.25;
    }
    faces.sort(function (p, q) { return p.depth - q.depth; });

    var holePath = null, holeBox = null, holeCen = null, holeSil = null, holeLow = null;
    if (holeRim.n) {
      var zr = pitch >= 0 ? T / 2 : -T / 2;
      var zb = -zr;
      holePath = [];
      holeLow = [];
      var hx0 = 1e9, hy0 = 1e9, hx1 = -1e9, hy1 = -1e9;
      for (k = 0; k < holeRim.n; k++) {
        var ha = k / holeRim.n * Math.PI * 2;
        var hp = projDef(bs, HX + Math.cos(ha) * R, HY + Math.sin(ha) * R, zr, deformN);
        holePath.push(hp);
        holeLow.push(projDef(bs, HX + Math.cos(ha) * R, HY + Math.sin(ha) * R, zb, deformN));
      }
      /* силуэт нужен только для замера; рисуем проём по верхней кромке:
         у тонкой пластины нижний обод за кромкой не виден, оболочка нарисовала бы
         «окно» сквозь материал */
      holeSil = hullPts(holePath.concat(holeLow));
      for (k = 0; k < holePath.length; k++) {
        var hs = holePath[k];
        if (hs.x < hx0) hx0 = hs.x;
        if (hs.y < hy0) hy0 = hs.y;
        if (hs.x > hx1) hx1 = hs.x;
        if (hs.y > hy1) hy1 = hs.y;
      }
      holeBox = { x0: hx0 - 1, y0: hy0 - 1, x1: hx1 + 1, y1: hy1 + 1 };
      holeCen = projDef(bs, HX, HY, zr, deformN);
    }

    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    var wallDrawn = 0;

    for (k = 0; k < faces.length; k++) {
      f = faces[k];
      if (f.kind === 3 || f.kind === 4 || f.kind === 6) continue;   /* полость и торцы выреза — отдельно */
      var a = nodes[f.a], b = nodes[f.b], c = nodes[f.c], d = nodes[f.d];
      var area = Math.abs((b.sx - a.sx) * (c.sy - a.sy) - (c.sx - a.sx) * (b.sy - a.sy));
      if (area < 0.5 && f.kind === 2) continue;
      var light = (a.light + b.light + c.light + d.light) / 4;
      if (f.barrel) {
        var my2 = (a.y + b.y + c.y + d.y) / 4, mz2 = (a.z + b.z + c.z + d.z) / 4;
        var mm = Math.sqrt(my2 * my2 + mz2 * mz2) || 1;
        if ((my2 / mm) * bs.wy + (mz2 / mm) * bs.wz < 0) light *= 0.45;
      }
      var fv = (a.f + b.f + c.f + d.f) / 4;
      var col;
      if (f.kind === 5) col = "#39424e";
      else if (f.kind === 6) col = colorFor(fv, 0.7);
      else col = colorFor(fv, light);
      ctx.beginPath();
      ctx.moveTo(a.sx, a.sy);
      ctx.lineTo(b.sx, b.sy);
      ctx.lineTo(c.sx, c.sy);
      ctx.lineTo(d.sx, d.sy);
      ctx.closePath();
      ctx.fillStyle = col;
      ctx.fill();
      if (f.kind === 6) {
        ctx.strokeStyle = "rgba(238,246,252,0.8)";
        ctx.lineWidth = 1.1;
      } else {
        ctx.strokeStyle = col;
        ctx.lineWidth = 0.7;
      }
      ctx.stroke();
    }

    /* Грани выреза: торцы радиальных плоскостей и ступенька снятого блока.
       Цвет — по радиусу (f = r/RO): у внутренней стенки зелёный, у наружной красный;
       свет — по радиусу. Белой заливки нет, градиент по толщине читается. */
    var cutBox = null, cutFaces = [];
    for (k = 0; k < faces.length; k++) {
      if (faces[k].kind === 6) cutFaces.push(faces[k]);
    }
    cutFaces.sort(function (p, q) { return p.depth - q.depth; });
    for (k = 0; k < cutFaces.length; k++) {
      f = cutFaces[k];
      var ea = nodes[f.a], eb = nodes[f.b], ec = nodes[f.c], ed = nodes[f.d];
      var efv = (ea.f + eb.f + ec.f + ed.f) / 4;
      var eli = (ea.light + eb.light + ec.light + ed.light) / 4;
      ctx.beginPath();
      ctx.moveTo(ea.sx, ea.sy);
      ctx.lineTo(eb.sx, eb.sy);
      ctx.lineTo(ec.sx, ec.sy);
      ctx.lineTo(ed.sx, ed.sy);
      ctx.closePath();
      ctx.fillStyle = colorFor(clamp(efv, 0, 1), clamp(eli, 0.25, 1));
      ctx.fill();
      var cbx = [ea.sx, eb.sx, ec.sx, ed.sx], cby = [ea.sy, eb.sy, ec.sy, ed.sy];
      if (!cutBox) cutBox = { x0: Math.min.apply(null, cbx), y0: Math.min.apply(null, cby),
                              x1: Math.max.apply(null, cbx), y1: Math.max.apply(null, cby) };
      else {
        cutBox.x0 = Math.min(cutBox.x0, Math.min.apply(null, cbx));
        cutBox.y0 = Math.min(cutBox.y0, Math.min.apply(null, cby));
        cutBox.x1 = Math.max(cutBox.x1, Math.max.apply(null, cbx));
        cutBox.y1 = Math.max(cutBox.y1, Math.max.apply(null, cby));
      }
      ctx.strokeStyle = ctx.fillStyle;
      ctx.lineWidth = 0.6;
      ctx.stroke();
    }
    drawCutFrame(bs);
    drawShaftGrid(bs);

    /* торцы трубы идут в общем сортированном проходе: без наложения на стенку */

    if (state.scen === "bend" || state.scen === "heat") {
      if (pitch >= 0) {
        var out = [];
        for (i = 0; i <= NX; i++) out.push(NY * WN + i);
        for (j = NY - 1; j >= 0; j--) out.push(j * WN + NX);
        for (i = NX - 1; i >= 0; i--) out.push(i);
        for (j = 1; j <= NY; j++) out.push(j * WN);
        strokePath(out, "rgba(205,220,235,0.26)", 1);
      } else {
        var out2 = [];
        for (i = 0; i <= NX; i++) out2.push(NN + NY * WN + i);
        for (j = NY - 1; j >= 0; j--) out2.push(NN + j * WN + NX);
        for (i = NX - 1; i >= 0; i--) out2.push(NN + i);
        for (j = 1; j <= NY; j++) out2.push(NN + j * WN);
        strokePath(out2, "rgba(205,220,235,0.2)", 1);
      }
      if (pitch > 1.5) {
        ctx.strokeStyle = "rgba(7,11,15,0.32)";
        ctx.lineWidth = 0.5;
        for (j = 0; j < HN; j++) {
          ctx.beginPath();
          for (i = 0; i < WN; i++) {
            n = nodes[j * WN + i];
            if (i === 0) ctx.moveTo(n.sx, n.sy); else ctx.lineTo(n.sx, n.sy);
          }
          ctx.stroke();
        }
        for (i = 0; i < WN; i += 4) {
          ctx.beginPath();
          for (j = 0; j < HN; j++) {
            n = nodes[j * WN + i];
            if (j === 0) ctx.moveTo(n.sx, n.sy); else ctx.lineTo(n.sx, n.sy);
          }
          ctx.stroke();
        }
      }
    }

    /* площадь обода на экране: в профильном виде (Front) она нулевая —
       тогда проём не рисуем совсем, иначе он мажет кромку полосой */
    var holeArea = 0;
    if (holePath) {
      for (i = 0; i < holePath.length; i++) {
        var pa = holePath[i], pb = holePath[(i + 1) % holePath.length];
        holeArea += pa.x * pb.y - pb.x * pa.y;
      }
      holeArea = Math.abs(holeArea) * 0.5;
    }

    if (holePath && holeSil && holeArea > 6) {
      /* Проём = силуэт сквозного цилиндра (оболочка верхнего и нижнего обода),
         а не только верхняя кромка: при косом ракурсе обод расходятся на толщину,
         и отверстие перестаёт сжиматься в щель.
         Внутри: заливка по глубине (верх светлее, низ тёмный), кольца по стенке,
         светлый обод по верхней кромке, ни одного пикселя фона. */
      ctx.save();
      ctx.beginPath();
      for (i = 0; i < holePath.length; i++) {
        if (i === 0) ctx.moveTo(holePath[i].x, holePath[i].y);
        else ctx.lineTo(holePath[i].x, holePath[i].y);
      }
      ctx.closePath();
      ctx.clip();
      var fRim = 0;
      for (i = 0; i < holeRim.n; i++) fRim += nodes[holeRim.top + i].f;
      fRim /= holeRim.n;
      var base0 = mixColor(clamp(fRim, 0, 1), MATS[state.mat].stops);
      var hb0 = holeBox || { x0: 0, y0: 0, x1: W, y1: H };
      var hMin = Math.min(hb0.x1 - hb0.x0, hb0.y1 - hb0.y0);
      /* Крупный проём (×1, ~45×21 px): поле внутри сохранено и затемнено по глубине,
         верхняя стенка ловит свет — цилиндр читается.
         Мелкий/профильный (×50, ~26×16 px): нейтральный тёмный проём, иначе
         градиент не помещается в пиксели и превращается в кашу. */
      var strong = hMin >= 16;
      var base = strong
        ? [base0[0] * 0.86, base0[1] * 0.86, base0[2] * 0.86]
        : [base0[0] * 0.30 + 32, base0[1] * 0.30 + 36, base0[2] * 0.30 + 44];
      var tone = function (k) {
        return "rgb(" + Math.round(base[0] * k) + "," + Math.round(base[1] * k) + "," +
          Math.round(base[2] * k) + ")";
      };
      var gr = ctx.createLinearGradient(0, hb0.y0, 0, hb0.y1 + 1);
      if (strong) {
        gr.addColorStop(0.00, tone(1.30));
        gr.addColorStop(0.28, tone(0.94));
        gr.addColorStop(0.56, tone(0.52));
        gr.addColorStop(0.82, tone(0.22));
        gr.addColorStop(1.00, tone(0.09));
      } else {
        gr.addColorStop(0.00, tone(1.05));
        gr.addColorStop(0.30, tone(0.92));
        gr.addColorStop(0.60, tone(0.78));
        gr.addColorStop(0.85, tone(0.63));
        gr.addColorStop(1.00, tone(0.52));
      }
      ctx.fillStyle = gr;
      ctx.fill();
      /* кольца по стенке на промежуточных глубинах: толщина читается */
      var dz = pitch >= 0 ? -1 : 1;
      var nRings = strong ? 3 : 1;   /* мелкий проём: один контур, иначе каша */
      for (var ring = 1; ring <= nRings; ring++) {
        var zz = zr + dz * T * ring / (nRings + 1);
        ctx.beginPath();
        for (i = 0; i <= holeRim.n; i++) {
          var ka = i % holeRim.n;
          var ha2 = ka / holeRim.n * Math.PI * 2;
          var q2 = projDef(bs, HX + Math.cos(ha2) * R, HY + Math.sin(ha2) * R, zz, deformN);
          if (i === 0) ctx.moveTo(q2.x, q2.y); else ctx.lineTo(q2.x, q2.y);
          if (i < holeRim.n) wallDrawn++;
        }
        ctx.strokeStyle = "rgba(232,242,252," + (0.34 - 0.07 * ring).toFixed(2) + ")";
        ctx.lineWidth = 1.05;
        ctx.stroke();
      }
      /* кромка выхода: нижний обод, видимая часть */
      if (strong) {
      ctx.beginPath();
      for (i = 0; i <= holeRim.n; i++) {
        var kl = i % holeRim.n;
        var ql = holeLow[kl];
        if (i === 0) ctx.moveTo(ql.x, ql.y); else ctx.lineTo(ql.x, ql.y);
      }
      ctx.strokeStyle = "rgba(170,195,215,0.30)";
      ctx.lineWidth = 0.9;
      ctx.stroke();
      }
      ctx.restore();
      /* контактная тень вокруг проёма: кромка отделяется от поверхности */
      ctx.beginPath();
      for (i = 0; i < holePath.length; i++) {
        if (i === 0) ctx.moveTo(holePath[i].x, holePath[i].y);
        else ctx.lineTo(holePath[i].x, holePath[i].y);
      }
      ctx.closePath();
      ctx.strokeStyle = "rgba(3,6,10,0.30)";
      ctx.lineWidth = 1.6;
      ctx.stroke();
      /* верхняя кромка: тёмный шов + тонкий светлый обод */
      ctx.beginPath();
      for (i = 0; i < holePath.length; i++) {
        if (i === 0) ctx.moveTo(holePath[i].x, holePath[i].y);
        else ctx.lineTo(holePath[i].x, holePath[i].y);
      }
      ctx.closePath();
      ctx.strokeStyle = "rgba(4,8,12,0.44)";
      ctx.lineWidth = 1.15;
      ctx.stroke();
      ctx.strokeStyle = "rgba(214,230,244,0.48)";
      ctx.lineWidth = 0.8;
      ctx.stroke();
    }

    if (state.scen === "heat") drawIsotherms();

    var x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (k = 0; k < nodes.length; k++) {
      n = nodes[k];
      if (n.sx < x0) x0 = n.sx;
      if (n.sx > x1) x1 = n.sx;
      if (n.sy < y0) y0 = n.sy;
      if (n.sy > y1) y1 = n.sy;
    }
    modelBox.x0 = x0; modelBox.y0 = y0; modelBox.x1 = x1; modelBox.y1 = y1;

    avoid = [{ x0: x0 - 3, y0: y0 - 3, x1: x1 + 3, y1: y1 + 3 }];
    var lr = rectOf(legendEl);
    if (lr) avoid.push(lr);
    var pr = rectOf(panel);
    if (pr) avoid.push(pr);
    var axisX = (panel && !panel.hidden && W >= 560) ? 214 : 36;
    avoid.push({ x0: axisX - 30, y0: H - 58, x1: axisX + 54, y1: H - 4 });

    if (state.legendT >= 0) {
      var band = state.legendT, bd = 0.06;
      ctx.save();
      ctx.lineWidth = 1.2;
      for (k = 0; k < faces.length; k++) {
        f = faces[k];
        if (f.kind >= 3) continue;
        var da = nodes[f.a], db = nodes[f.b], dc = nodes[f.c], dd = nodes[f.d];
        ctx.beginPath();
        ctx.moveTo(da.sx, da.sy);
        ctx.lineTo(db.sx, db.sy);
        ctx.lineTo(dc.sx, dc.sy);
        ctx.lineTo(dd.sx, dd.sy);
        ctx.closePath();
        ctx.fillStyle = "rgba(5,9,14,0.46)";
        ctx.fill();
      }
      for (k = 0; k < faces.length; k++) {
        f = faces[k];
        if (f.kind >= 3) continue;
        var bfa = (nodes[f.a].f + nodes[f.b].f + nodes[f.c].f + nodes[f.d].f) / 4;
        if (Math.abs(bfa - band) > bd) continue;
        var fa = nodes[f.a], fb = nodes[f.b], fc = nodes[f.c], fd = nodes[f.d];
        ctx.beginPath();
        ctx.moveTo(fa.sx, fa.sy);
        ctx.lineTo(fb.sx, fb.sy);
        ctx.lineTo(fc.sx, fc.sy);
        ctx.lineTo(fd.sx, fd.sy);
        ctx.closePath();
        ctx.fillStyle = "rgba(255,255,255,0.5)";
        ctx.fill();
        ctx.strokeStyle = "rgba(255,255,255,0.95)";
        ctx.stroke();
      }
      if (state.scen === "bend" || state.scen === "heat") {
        var off2 = pitch >= 0 ? 0 : NN;
        drawIsoLine(off2, band, "rgba(8,12,18,0.75)", 4);
        drawIsoLine(off2, band, "rgba(255,255,255,0.98)", 2);
      }
      ctx.restore();
    }

    ctx.font = "11px ui-monospace, SFMono-Regular, Consolas, monospace";
    ctx.textBaseline = "alphabetic";
    ctx.textAlign = "left";
    ctx.fillStyle = "rgba(198,212,224,0.86)";
    var capText;
    if (state.scen === "bend") {
      capText = "σэкв, " + state.unit + " (по Мизесу)";
    } else if (state.scen === "torsion") {
      /* диапазон по толщине стенки считается от текущего момента:
         τ внутренней стенки = τmax · RI/RO; при M=4800 это 78…130, при 2400 — 39…65 */
      var tauHi = state.fMax, tauLo = tauHi * RI / RO;
      capText = state.sym + ", " + state.unit + " · по толщине стенки " +
        fmtS(tauLo) + "…" + fmtS(tauHi);
    } else {
      capText = state.sym + ", " + state.unit;
    }
    /* длинная подпись (диапазон по толщине) не должна упираться в правый край */
    var capFs = 11;
    while (capFs > 8 && ctx.measureText(capText).width > W - 24) {
      capFs -= 1;
      ctx.font = capFs + "px ui-monospace, SFMono-Regular, Consolas, monospace";
    }
    ctx.fillText(capText, 12, 20);
    var capW = ctx.measureText(capText).width;
    ctx.fillStyle = "rgba(150,166,180,0.8)";
    ctx.font = "10px ui-monospace, SFMono-Regular, Consolas, monospace";
    ctx.fillText(SCEN[state.scen].mesh + " · " + MATS[state.mat].short, 12, 34);
    avoid.push({ x0: 6, y0: 4, x1: Math.min(W - 4, 18 + Math.max(170, capW)), y1: 40 });
    if (state.cutNote) {
      ctx.fillStyle = "rgba(160,176,192,0.82)";
      ctx.font = "10px ui-monospace, SFMono-Regular, Consolas, monospace";
      /* узкий экран: строка о вырезе не должна упираться в правый край */
      var fs = 10;
      while (fs > 8 && ctx.measureText(state.cutNote).width > W - 24) {
        fs -= 1;
        ctx.font = fs + "px ui-monospace, SFMono-Regular, Consolas, monospace";
      }
      ctx.fillText(state.cutNote, 12, 48);
      var cnw = ctx.measureText(state.cutNote).width;
      avoid.push({ x0: 6, y0: 38, x1: Math.min(W - 4, 14 + cnw), y1: 53 });
    }
    ctx.font = "11px ui-monospace, SFMono-Regular, Consolas, monospace";

    if (state.scen === "bend" || state.scen === "heat") {
      var pL = projDef(bs, L, -B / 2, -T / 2, deformN);
      placeLabel("200 мм", pL.x, pL.y, ["below", "above", "right", "left"]);
      var pB2 = projDef(bs, 0, -B / 2, 0, deformN);
      placeLabel("60 мм", pB2.x, pB2.y, ["left", "below", "above", "right"]);
      if (state.scen === "bend") {
        var pH = projDef(bs, HX, HY, pitch >= 0 ? T / 2 : -T / 2, deformN);
        placeLabel("Ø12 мм", pH.x, pH.y, ["above", "left", "right", "below"], "#d8e2ec");
      }
    } else {
      var pA = projDef(bs, L, RO, 0, deformN);
      placeLabel("Ø60 мм", pA.x, pA.y, ["above", "right", "left", "below"]);
      var pE = projDef(bs, L, 0, RO, deformN);
      placeLabel("L 200 мм", pE.x, pE.y, ["below", "right", "left", "above"]);
      var pI = projDef(bs, L, RI, 0, deformN);
      placeLabel("Ø36 мм", pI.x, pI.y, ["above", "left", "right", "below"], "#d8e2ec");
      drawMomentArrow(bs);
    }

    drawLegendBar();
    drawScoreTags();
    drawAxes(bs);
    drawProbes(bs);
    window.__mvpHole = holePath
      ? { pts: holePath.map(function (p) { return [p.x, p.y]; }),
          sil: holeSil ? holeSil.map(function (p) { return [p.x, p.y]; }) : null,
          wall: wallDrawn,
          cen: holeCen ? [holeCen.x, holeCen.y] : null }
      : null;
    window.__mvpGrid = {
      lines: gridStats.lines, rings: gridStats.rings, segs: gridStats.segs,
      hidden: gridStats.hidden,
      want: { lines: NC, rings: NXA + 1 }
    };
    window.__mvpLabels = labelTexts.slice();
    state.caption = capText;
    window.__mvpCaption = { text: capText, unit: state.unit };
    window.__mvpFrame = {
      w: W, h: H, dpr: dpr,
      cut: cutBox,
      model: [modelBox.x0, modelBox.y0, modelBox.x1, modelBox.y1],
      scen: state.scen
    };
    /* aria-label описывает текущую сцену: сценарий, материал, поле, нагрузку,
       шкалу и масштаб деформации. Пишется только при изменении строки. */
    updateAria();
  }

  function drawAxes(bs) {
    if (panel && !panel.hidden && W < 560) return;
    var ox = (panel && !panel.hidden) ? 214 : 36, oy = H - 30, len = 22;
    var dir = function (wx, wy, wz) {
      var dx = wx * bs.rx + wy * bs.ry;
      var dy = -(wx * bs.ux + wy * bs.uy + wz * bs.uz);
      var m = Math.sqrt(dx * dx + dy * dy) || 1;
      return { x: dx / m, y: dy / m };
    };
    var ax = [[1, 0, 0, "#d07171", "X"], [0, 1, 0, "#74bf82", "Y"], [0, 0, 1, "#7aa6d6", "Z"]];
    ctx.lineWidth = 1.4;
    ctx.font = "9px ui-monospace, Consolas, monospace";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    for (var i = 0; i < ax.length; i++) {
      var v = dir(ax[i][0], ax[i][1], ax[i][2]);
      ctx.strokeStyle = ax[i][3];
      ctx.beginPath();
      ctx.moveTo(ox, oy);
      ctx.lineTo(ox + v.x * len, oy + v.y * len);
      ctx.stroke();
      ctx.fillStyle = ax[i][3];
      ctx.fillText(ax[i][4], ox + v.x * (len + 8), oy + v.y * (len + 8));
    }
    ctx.textAlign = "left";
    ctx.textBaseline = "alphabetic";
  }

  function drawProbes(bs) {
    if (!state.probes.length) return;
    var names = ["A", "B"], colors = ["#ffffff", "#ffd166"], i;
    if (state.probes.length === 2) {
      var pa = nodes[state.probes[0]], pb = nodes[state.probes[1]];
      ctx.strokeStyle = "rgba(255,209,102,0.65)";
      ctx.lineWidth = 1;
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.moveTo(pa.sx, pa.sy);
      ctx.lineTo(pb.sx, pb.sy);
      ctx.stroke();
      ctx.setLineDash([]);
    }
    for (i = 0; i < state.probes.length && i < 2; i++) {
      var n = nodes[state.probes[i]];
      if (!n) continue;
      var sx = n.sx, sy = n.sy;
      ctx.beginPath();
      ctx.arc(sx, sy, 8, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(255,255,255,0.12)";
      ctx.fill();
      ctx.beginPath();
      ctx.arc(sx, sy, 4.5, 0, Math.PI * 2);
      ctx.strokeStyle = colors[i];
      ctx.lineWidth = 1.6;
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(sx, sy, 1.6, 0, Math.PI * 2);
      ctx.fillStyle = colorFor(n.f, 1);
      ctx.fill();
      var label = names[i] + " " + state.sym + " " + fmt(nodeValue(n)) + " " + state.unit;
      placeLabel(label, sx, sy, i === 0 ? ["above", "right", "left", "below"]
                                        : ["below", "left", "right", "above"], colors[i]);
    }
  }

  /* ---------- легенда ---------- */
  function buildLegend() {
    /* шкала рисуется в канве (drawLegendBar): она попадает в экспорт PNG */
    if (!legendEl) return;
    legendEl.innerHTML = "";
    legendEl.hidden = true;
  }

  function updateLegend() {
    /* значения шкалы берутся из state при отрисовке; DOM-легенды больше нет */
    return;
  }

  /* ---------- панель пробы ---------- */
  var elGrad = null, elDelta = null, elDeltaRow = null, elPt = null;

  function buildProbeRows() {
    if (!panel || panel.getAttribute("data-extended")) return;
    panel.setAttribute("data-extended", "1");
    var html = panel.innerHTML;
    html += '<div class="mvp-probe-row"><span>градиент</span><b id="mvp-probe-grad">—</b></div>' +
      '<div class="mvp-probe-row"><span>точка</span><b id="mvp-probe-pt">A</b></div>' +
      '<div class="mvp-probe-row mvp-probe-delta" id="mvp-probe-drow" hidden>' +
      '<span>Δ A→B</span><b id="mvp-probe-delta">—</b></div>';
    panel.innerHTML = html;
    panelS = document.getElementById("mvp-probe-s");
    panelXY = document.getElementById("mvp-probe-xy");
    panelD = document.getElementById("mvp-probe-d");
    elGrad = document.getElementById("mvp-probe-grad");
    elDelta = document.getElementById("mvp-probe-delta");
    elDeltaRow = document.getElementById("mvp-probe-drow");
    elPt = document.getElementById("mvp-probe-pt");
  }

  function updateProbePanel() {
    if (!panel) return;
    if (!state.probes.length) {
      panel.hidden = true;
      return;
    }
    var idx = state.probes[state.probes.length - 1];
    var n = nodes[idx];
    if (!n) { panel.hidden = true; return; }
    var val = nodeValue(n);
    panel.hidden = false;
    if (panelS) panelS.textContent = fmt(val) + " " + state.unit;
    if (panelXY) panelXY.textContent = "x " + fmt(n.x) + " · y " + fmt(n.y) + " мм";
    if (panelD) panelD.textContent = fmt(n.x) + " мм";
    if (elGrad) elGrad.textContent = fmt(gradientAt(idx)) + " " + state.unit + "/мм";
    if (elPt) elPt.textContent = state.probes.length === 2 ? "B" : "A";
    if (state.probes.length === 2 && elDeltaRow && elDelta) {
      var a = nodes[state.probes[0]], b = nodes[state.probes[1]];
      var dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z;
      var dist = Math.sqrt(dx * dx + dy * dy + dz * dz);
      var dv = nodeValue(b) - nodeValue(a);
      elDeltaRow.hidden = false;
      elDelta.textContent = "Δ" + state.sym + " " + fmt(Math.abs(dv)) + " " + state.unit +
        " · " + fmt(dist) + " мм";
    } else if (elDeltaRow) {
      elDeltaRow.hidden = true;
    }
  }

  /* ---------- проба ---------- */
  function nearestNode(p) {
    var best = -1, bd = 1e18, bestDepth = -1e9;
    for (var k = 0; k < nodes.length; k++) {
      var n = nodes[k];
      var dx = n.sx - p.x, dy = n.sy - p.y;
      var d = dx * dx + dy * dy;
      if (d < bd - 9) { bd = d; best = k; bestDepth = n.depth; }
      else if (d < bd + 9 && n.depth > bestDepth) { bd = Math.min(bd, d); best = k; bestDepth = n.depth; }
    }
    return { i: best, d: Math.sqrt(bd) };
  }

  function probeAt(p) {
    var r = nearestNode(p);
    var near = (p.x >= modelBox.x0 - 2 && p.x <= modelBox.x1 + 2 &&
                p.y >= modelBox.y0 - 2 && p.y <= modelBox.y1 + 2);
    if (r.i >= 0 && (near || r.d < 36)) {
      if (state.probes.length >= 2) state.probes = [];
      state.probes.push(r.i);
      if (panel) panel.hidden = false;
      updateProbePanel();
      var n = nodes[r.i];
      if (elReadout) {
        elReadout.textContent = "проба " + (state.probes.length === 2 ? "B" : "A") + ": " +
          state.sym + " " + fmt(nodeValue(n)) + " " + state.unit + " · x " + fmt(n.x) + " мм";
      }
      dirty = true;
      schedule();
    } else if (elReadout) {
      elReadout.textContent = "мимо модели: щёлкните по телу";
    }
  }

  function hoverAt(p) {
    var r = nearestNode(p);
    if (r.i >= 0 && r.d < 22) {
      var n = nodes[r.i];
      if (elReadout) {
        elReadout.textContent = state.sym + " " + fmt(nodeValue(n)) + " " + state.unit +
          " · x " + fmt(n.x) + " мм";
      }
    }
  }

  /* ---------- события ---------- */
  function pos(e) {
    var r = canvas.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  }

  canvas.addEventListener("pointerdown", function (e) {
    if (e.pointerType === "mouse" && e.button !== 0) return;
    var p = pos(e);
    dragging = true;
    dragId = e.pointerId;
    lastX = p.x; lastY = p.y;
    dragMoved = 0;
    dragT = performance.now();
    vYaw = 0; vPitch = 0;
    inertia = false;
    anim = null;
    try { canvas.setPointerCapture(e.pointerId); } catch (err) {}
    e.preventDefault();
  });

  canvas.addEventListener("pointermove", function (e) {
    var p = pos(e);
    if (!dragging) {
      var bb = state.barBox;
      if (bb && p.x >= bb.x0 - 4 && p.x <= bb.x1 + 60 && p.y >= bb.y0 && p.y <= bb.y1) {
        state.legendT = clamp(1 - (p.y - bb.y0) / (bb.y1 - bb.y0), 0, 1);
        if (elReadout) {
          elReadout.textContent = "легенда: " +
            fmtS(state.fieldBase + state.legendT * (state.scaleMax - state.fieldBase)) +
            " " + state.unit;
        }
        dirty = true;
        schedule();
        return;
      }
      if (state.legendT >= 0) {
        state.legendT = -1;
        dirty = true;
        schedule();
      }
      if (probeOn) hoverAt(p);
      return;
    }
    if (e.pointerId !== dragId) return;
    var dx = p.x - lastX, dy = p.y - lastY;
    lastX = p.x; lastY = p.y;
    dragMoved += Math.abs(dx) + Math.abs(dy);
    viewKey = null;   /* ручной поворот: предустановка больше не держит камеру */
    yaw += dx * 0.34;
    pitch = clamp(pitch + dy * 0.3, -80, 80);
    vYaw = vYaw * 0.7 + dx * 0.34 * 0.3;
    vPitch = vPitch * 0.7 + dy * 0.3 * 0.3;
    dirty = true;
    schedule();
    e.preventDefault();
  });

  function endDrag(e, cancelled) {
    if (!dragging || e.pointerId !== dragId) return;
    dragging = false;
    dragId = null;
    try { canvas.releasePointerCapture(e.pointerId); } catch (err) {}
    var p = pos(e);
    if (!cancelled && dragMoved < 6 && performance.now() - dragT < 600) {
      probeAt(p);
      return;
    }
    if (!reduce && !cancelled && (Math.abs(vYaw) > 0.02 || Math.abs(vPitch) > 0.02)) {
      inertia = true;
      schedule();
    }
  }

  canvas.addEventListener("pointerup", function (e) { endDrag(e, false); e.preventDefault(); });
  canvas.addEventListener("pointercancel", function (e) { endDrag(e, true); });

  /* ---------- клавиатура ---------- */
  canvas.setAttribute("tabindex", "0");
  canvas.addEventListener("keydown", function (e) {
    var k = e.key, used = true;
    if (k === "ArrowLeft") yaw -= 10;
    else if (k === "ArrowRight") yaw += 10;
    else if (k === "ArrowUp") pitch = clamp(pitch - 8, -80, 80);
    else if (k === "ArrowDown") pitch = clamp(pitch + 8, -80, 80);
    else if (k === "+" || k === "=" || k === "Add") state.zoom = clamp(state.zoom * 1.15, 0.5, 2.6);
    else if (k === "-" || k === "_" || k === "Subtract") state.zoom = clamp(state.zoom / 1.15, 0.5, 2.6);
    else if (k === "0" || k === "Home") { state.zoom = 1; setView("iso"); return; }
    else used = false;
    if (!used) return;
    inertia = false; anim = null;
    dirty = true;
    schedule();
    e.preventDefault();
  });

  /* ---------- анимация ---------- */
  function schedule() {
    if (!rafId) rafId = requestAnimationFrame(tick);
  }

  function tick(t) {
    rafId = 0;
    var active = false;
    if (anim) {
      var k = Math.min(1, (t - anim.t0) / anim.dur);
      var e = 1 - Math.pow(1 - k, 3);
      yaw = anim.y0 + (anim.y1 - anim.y0) * e;
      pitch = anim.p0 + (anim.p1 - anim.p0) * e;
      if (k >= 1) anim = null;
      dirty = true;
      active = true;
    }
    if (inertia && !reduce) {
      yaw += vYaw;
      pitch = clamp(pitch + vPitch, -80, 80);
      vYaw *= 0.94;
      vPitch *= 0.94;
      if (Math.abs(vYaw) < 0.004 && Math.abs(vPitch) < 0.004) inertia = false;
      dirty = true;
      active = true;
    }
    if (dirty) {
      dirty = false;
      render();
    }
    if (active) schedule();
  }

  /* ---------- виды ---------- */
  var chips = root ? root.querySelectorAll(".mvp-tools .chip[data-view]") : [];

  function markView(key) {
    for (var i = 0; i < chips.length; i++) {
      var on = chips[i].getAttribute("data-view") === key;
      chips[i].classList.toggle("on", on);
      chips[i].setAttribute("aria-pressed", on ? "true" : "false");
    }
  }

  function setView(key) {
    var v = VIEWS[key];
    if (!v) return;
    viewKey = key;
    if (key === "iso") v = { yaw: v.yaw, pitch: isoPitchFor(deformN) };
    markView(key);
    inertia = false;
    if (reduce) {
      yaw = v.yaw; pitch = v.pitch; anim = null; dirty = true; schedule();
      return;
    }
    var d = ((v.yaw - yaw + 540) % 360) - 180;
    anim = { t0: performance.now(), dur: 300, y0: yaw, y1: yaw + d, p0: pitch, p1: v.pitch };
    schedule();
  }

  for (var ci = 0; ci < chips.length; ci++) {
    chips[ci].addEventListener("click", function () { setView(this.getAttribute("data-view")); });
  }

  /* ---------- масштаб деформации ---------- */
  function onDeform() {
    deformN = parseFloat(elDeform.value);
    if (!isFinite(deformN)) deformN = 0;
    if (elMult) elMult.textContent = "×" + deformN;
    if (viewKey === "iso" && state.scen === "bend") {
      var tp = isoPitchFor(deformN);
      if (Math.abs(tp - pitch) > 0.5) {
        if (reduce) pitch = tp;
        else anim = { t0: performance.now(), dur: 240, y0: yaw, y1: yaw, p0: pitch, p1: tp };
      }
    }
    fit();
    updateAria();
    schedule();
  }
  if (elDeform) {
    elDeform.addEventListener("input", onDeform);
    deformN = parseFloat(elDeform.value) || 0;
    if (elMult) elMult.textContent = "×" + deformN;
  }

  /* ---------- проба: кнопка ---------- */
  function toggleProbe() {
    probeOn = !probeOn;
    if (elProbe) {
      elProbe.classList.toggle("on", probeOn);
      elProbe.setAttribute("aria-pressed", probeOn ? "true" : "false");
      elProbe.textContent = probeOn ? "Проба: выключить" : "Проба: включить";
    }
    if (!probeOn) {
      state.probes = [];
      if (panel) panel.hidden = true;
      if (elReadout) elReadout.textContent = "проба выключена";
    } else if (elReadout) {
      elReadout.textContent = "щёлкните по модели";
    }
    dirty = true;
    schedule();
  }
  if (elProbe) elProbe.addEventListener("click", toggleProbe);

  /* ---------- контролы: сценарий, материал, нагрузка, PNG ---------- */
  var scenChips = [], matChips = [];
  var elLoad = null, elLoadV = null, elLoadLabel = null;

  function makeChip(text, attr, val) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = "chip";
    b.textContent = text;
    b.setAttribute(attr, val);
    b.setAttribute("aria-pressed", "false");
    return b;
  }

  function buildControls() {
    var tools = root.querySelector(".mvp-tools");
    if (!tools) return;
    var box = document.createElement("div");
    box.className = "mvp-controls";

    var ls = document.createElement("span");
    ls.className = "mvp-ctl-label";
    ls.textContent = "Сценарий";
    box.appendChild(ls);

    var i;
    for (i = 0; i < SCEN_ORDER.length; i++) {
      var key = SCEN_ORDER[i];
      var b = makeChip(SCEN[key].name, "data-scen", key);
      if (key === state.scen) { b.classList.add("on"); b.setAttribute("aria-pressed", "true"); }
      (function (k, btn) {
        btn.addEventListener("click", function () { setScenario(k); });
      })(key, b);
      scenChips.push(b);
      box.appendChild(b);
    }

    var lm = document.createElement("span");
    lm.className = "mvp-ctl-label";
    lm.textContent = "Материал";
    box.appendChild(lm);

    for (i = 0; i < MAT_ORDER.length; i++) {
      var mk = MAT_ORDER[i];
      var mb = makeChip(MATS[mk].name, "data-mat", mk);
      if (mk === state.mat) { mb.classList.add("on"); mb.setAttribute("aria-pressed", "true"); }
      (function (k, btn) {
        btn.addEventListener("click", function () { setMaterial(k); });
      })(mk, mb);
      matChips.push(mb);
      box.appendChild(mb);
    }

    var ex = document.createElement("button");
    ex.type = "button";
    ex.className = "chip mvp-export";
    ex.id = "mvp-export";
    ex.textContent = "Экспорт PNG";
    ex.addEventListener("click", exportPng);
    box.appendChild(ex);

    var calc = document.createElement("span");
    calc.className = "mvp-calc";
    calc.id = "mvp-calc";
    calc.textContent = state.note;
    box.appendChild(calc);
    elCalc = calc;

    tools.parentNode.insertBefore(box, tools);
    buildLoadControl();
  }

  /* третий ползунок: сила, момент или нагрев по сценарию */
  function buildLoadControl() {
    var tools = root.querySelector(".mvp-tools");
    if (!tools) return;
    var inp = document.getElementById("mvp-load");
    var lab = inp ? inp.parentNode : null;
    var name = document.getElementById("mvp-load-name");
    var val = document.getElementById("mvp-load-v");
    if (!inp || !lab || !name || !val) {
      lab = document.createElement("label");
      lab.className = "mvp-scale mvp-load";
      lab.id = "mvp-load-label";
      name = document.createElement("span");
      name.id = "mvp-load-name";
      inp = document.createElement("input");
      inp.type = "range";
      inp.id = "mvp-load";
      inp.setAttribute("aria-label", "Нагрузка");
      val = document.createElement("span");
      val.className = "mvp-mult";
      val.id = "mvp-load-v";
      lab.appendChild(name);
      lab.appendChild(inp);
      lab.appendChild(val);
      var sc = tools.querySelector(".mvp-scale");
      if (sc && sc.parentNode) sc.parentNode.insertBefore(lab, sc.nextSibling);
      else tools.insertBefore(lab, tools.firstChild);
    }
    elLoad = inp; elLoadV = val; elLoadLabel = name;
    inp.addEventListener("input", function () { setLoad(parseFloat(inp.value)); });
    syncLoadControl();
  }

  function syncLoadControl() {
    var L2 = LOADS[state.scen];
    if (!L2) return;
    if (elLoad) {
      elLoad.min = L2.min;
      elLoad.max = L2.max;
      elLoad.step = L2.step;
      elLoad.value = state.load[L2.key];
      elLoad.setAttribute("aria-valuetext", Math.round(state.load[L2.key]) + " " + L2.unit);
      elLoad.title = L2.label + ": " + L2.min + "…" + L2.max;
    }
    if (elLoadV) elLoadV.textContent = Math.round(state.load[L2.key]) + " " + L2.unit;
    if (elLoadLabel) elLoadLabel.textContent = L2.label;
  }

  function setLoad(v) {
    var L2 = LOADS[state.scen];
    if (!L2 || !isFinite(v)) return;
    state.load[L2.key] = clamp(v, L2.min, L2.max);
    syncLoadControl();
    applyCalc();
    render();
  }

  function setScenario(key) {
    if (!SCEN[key] || key === state.scen) return;
    state.scen = key;
    if (viewKey === "iso") pitch = isoPitchFor(deformN);
    state.probes = [];
    state.legendT = -1;
    state.zoom = 1;
    for (var i = 0; i < scenChips.length; i++) {
      var on = scenChips[i].getAttribute("data-scen") === key;
      scenChips[i].classList.toggle("on", on);
      scenChips[i].setAttribute("aria-pressed", on ? "true" : "false");
    }
    if (panel) panel.hidden = true;
    if (elReadout) elReadout.textContent = probeOn ? "щёлкните по модели" : "проба выключена";
    syncLoadControl();
    applyCalc();
    if (key === "torsion") buildShaft(); else buildPlate(key === "heat" ? "heat" : "bend");
    applyField();
    fit();
    render();
  }

  function setMaterial(key) {
    if (!MATS[key] || key === state.mat) return;
    state.mat = key;
    colCache = {};
    for (var i = 0; i < matChips.length; i++) {
      var on = matChips[i].getAttribute("data-mat") === key;
      matChips[i].classList.toggle("on", on);
      matChips[i].setAttribute("aria-pressed", on ? "true" : "false");
    }
    applyCalc();
    if (state.scen === "bend") fit();
    render();
  }

  /* ---------- экспорт ---------- */
  function exportPng() {
    if (!W || !nodes.length) return;
    dirty = false;
    render();
    var url;
    try { url = canvas.toDataURL("image/png"); }
    catch (err) { if (elReadout) elReadout.textContent = "PNG: canvas недоступен"; return; }
    window.__mvpLastPng = url;
    var d = new Date();
    function p2(v) { return v < 10 ? "0" + v : "" + v; }
    var name = "viewport-" + d.getFullYear() + "-" + p2(d.getMonth() + 1) + "-" + p2(d.getDate()) +
      "_" + p2(d.getHours()) + p2(d.getMinutes()) + ".png";
    try {
      var a = document.createElement("a");
      a.href = url;
      a.download = name;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    } catch (err2) {}
    if (elReadout) {
      elReadout.textContent = "PNG " + name + " · " + Math.round(url.length / 1024) + " КБ";
    }
  }

  /* ---------- доступность ---------- */
  function loadText() {
    var L2 = LOADS[state.scen];
    if (!L2) return "";
    return L2.word + " " + Math.round(state.load[L2.key]) + " " + L2.unit;
  }

  function updateAria() {
    var m = MATS[state.mat];
    var scenName = SCEN[state.scen].name.toLowerCase();
    var text = "Интерактивная модель: " + scenName + ", поле " + state.sym + " от " +
      fmtS(state.fieldBase) + " до " + fmtS(state.fMax) + " " + state.unit +
      ", шкала " + fmtS(state.fieldBase) + "…" +
      fmtS(state.scaleMax) + " " + state.unit +
      ", " + loadText() + ", материал — " + m.short +
      ", масштаб деформации ×" + Math.round(deformN) + ". " +
      "Клик по модели ставит точку пробы, вторая даёт разницу. " +
      "Стрелки вращают, плюс и минус меняют масштаб, ползунок нагрузки меняет поле.";
    if (text === lastAria) return;
    lastAria = text;
    canvas.setAttribute("aria-label", text);
  }

  function buildHint() {
    var stage = root.querySelector(".mvp-stage");
    if (!stage) return;
    var hint = document.createElement("p");
    hint.className = "mvp-hint";
    hint.id = "mvp-hint";
    hint.textContent = "Клик по модели — точка пробы, вторая точка показывает разницу Δ. " +
      "Стрелки — поворот, + и − — масштаб, 0 — сброс вида. Наведите на легенду, чтобы подсветить зону.";
    stage.parentNode.insertBefore(hint, stage.nextSibling);
    canvas.setAttribute("aria-describedby", "mvp-hint");
  }

  /* ---------- тестовый API ---------- */
  window.__mvp = {
    build: "mvp-v9",
    state: state,
    load: state.load,
    scaleMax: state.scaleMax,
    getPng: function () { return canvas.toDataURL("image/png"); },
    setScenario: setScenario,
    setMaterial: setMaterial,
    setLoad: setLoad,
    syncLoad: syncLoadControl,
    /* приёмочный хук: поставить углы камеры напрямую */
    setAngles: function (y, p) {
      yaw = y; pitch = clamp(p, -80, 80); viewKey = null; dirty = true; schedule();
    },
    field: function () {
      var out = [];
      for (var k = 0; k < nodes.length; k++) out.push([k, nodes[k].val, nodes[k].f, nodes[k].g]);
      return out;
    },
    probe: function () { return state.probes.slice(); },
    values: function () {
      return {
        scen: state.scen, mat: state.mat,
        fMin: state.fieldBase, fMax: state.fMax, unit: state.unit,
        scaleMax: state.scaleMax,
        load: { force: state.load.force, torque: state.load.torque, heat: state.load.heat },
        note: state.note, probes: state.probes.length,
        caption: state.caption || "",
        tauLo: state.scen === "torsion" ? state.fMax * RI / RO : null,
        tauHi: state.scen === "torsion" ? state.fMax : null,
        deform: deformN
      };
    }
  };

  /* ---------- размер и кадры ---------- */
  function resize() {
    var r = canvas.getBoundingClientRect();
    var w = Math.max(140, Math.round(r.width || 900));
    var h = Math.max(90, Math.round(r.height || 460));
    var d = Math.min(window.devicePixelRatio || 1, 2);
    if (canvas.width !== Math.round(w * d) || canvas.height !== Math.round(h * d)) {
      canvas.width = Math.round(w * d);
      canvas.height = Math.round(h * d);
    }
    dpr = d;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    W = w; H = h;
    fit();
    if (nodes.length) { dirty = false; render(); }
    else schedule();
  }

  window.addEventListener("resize", resize);
  if (window.ResizeObserver) new ResizeObserver(resize).observe(canvas);

  /* ---------- старт ---------- */
  var reduce = false, mq = null;
  if (window.matchMedia) {
    mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    reduce = mq.matches;
    var onMq = function (e) {
      reduce = e.matches;
      if (reduce) { inertia = false; anim = null; }
    };
    if (mq.addEventListener) mq.addEventListener("change", onMq);
    else if (mq.addListener) mq.addListener(onMq);
  }

  applyCalc();
  buildLegend();
  buildProbeRows();
  buildHint();
  buildControls();
  updateLegend();
  buildPlate("bend");
  if (elReadout) elReadout.textContent = "проба выключена";
  resize();
})();
