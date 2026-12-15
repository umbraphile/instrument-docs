/* fidget-knime.js — «Пазл со смешением» KNIME.
 * ATLAS_FIDGETS.knime = {init(canvas), state()}
 *
 * Две детали разных цветов из палитры шести цветов. Форма стыка берётся из
 * пула (зуб, шейка, трапеция, двойной) без повторов подряд. При соединении в
 * точке стыка золотая вспышка, обе детали плавно переходят в смешанный цвет
 * и растворяются.
 *
 * Логическая сетка: высота фиксирована (52), ширина считается от пропорций
 * зоны, поэтому масштаб по осям одинаковый и детали не сплющиваются.
 */
(function () {
  "use strict";

  var VH = 52;                       /* логическая высота */
  var VW = 560;                      /* логическая ширина, уточняется в measure() */
  var MIN_VW = 150, MAX_VW = 640;

  var FLASH_MS = 190;                /* вспышка в стыке */
  var MIX_MS = 340;                  /* переход к смешанному цвету */
  var FADE_MS = 320;                 /* растворение */
  var LABEL_MS = 800;                /* пауза после смешения (надписи нет) */
  var RET_MS = 260;                  /* плавный возврат после промаха */
  var BORN_MS = 170;
  var TOL_DIST = 10, TOL_ANG = 12;   /* допуск попадания и остаточного угла */

  /* 6 цветов палитры */
  var PALETTE = [
    [74, 143, 245],   /* синий */
    [65, 192, 126],   /* зелёный */
    [240, 153, 60],   /* оранжевый */
    [154, 111, 242],  /* фиолетовый */
    [40, 185, 182],   /* бирюзовый */
    [239, 111, 158]   /* розовый */
  ];

  var SHAPES = ["tooth", "neck", "trapezoid", "double"];
  var SHAPE_RU = { tooth: "зуб", neck: "шейка", trapezoid: "трапеция", double: "двойной" };

  var INK = "#8f9dad";
  var ACCENT = "#f5d000";
  var SOUND_KEY = "atlas-sound";

  /* ---------- цвет ---------- */
  function css(c, lighten) {
    var r = c[0], g = c[1], b = c[2];
    if (lighten) {
      r += (255 - r) * lighten;
      g += (255 - g) * lighten;
      b += (255 - b) * lighten;
    }
    return "rgb(" + Math.round(r) + "," + Math.round(g) + "," + Math.round(b) + ")";
  }
  function hexOf(c) {
    function h(v) { var s = Math.round(v).toString(16); return s.length < 2 ? "0" + s : s; }
    return "#" + h(c[0]) + h(c[1]) + h(c[2]);
  }
  function lerpCol(a, b, t) {
    return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
  }
  /* смешение: покомпонентное среднее + небольшое осветление, чтобы результат
     заведомо отличался от обеих исходных красок */
  function mixCols(a, b) {
    var c = lerpCol(a, b, 0.5);
    return [c[0] + (255 - c[0]) * 0.17, c[1] + (255 - c[1]) * 0.17, c[2] + (255 - c[2]) * 0.17];
  }

  /* ---------- детерминированный шум ---------- */
  function mulberry32(a) {
    return function () {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function soundEnabled() {
    try {
      var v = localStorage.getItem(SOUND_KEY);
      return !(v === "off" || v === "0" || v === "false");
    } catch (e) { return true; }
  }

  var lastApi = null;

  function init(canvas) {
    if (!canvas || typeof canvas.getContext !== "function") return null;
    if (canvas.__knimeFidget) return canvas.__knimeFidget;
    var ctx = canvas.getContext("2d");
    if (!ctx) return null;

    /* Логическая ширина — своя у каждого холста. Общая переменная ломала
       случай «шапка + карточка на одной странице»: вторая инициализация
       перезаписывала ширину первой, и детали растягивались. */
    var VW = 560;

    var mq = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
    function reduced() { return !!(mq && mq.matches); }

    /* --- тормоз цикла: скрытая вкладка, reduce, data-paused="1" -------
       Раньше цикл крутился всегда: 3 секунды простоя давали 1059 мс
       TaskDuration, а пауза из app.js только гасила рисующие вызовы. */
    var FRAME_MS = 1000 / 30;
    var lastDraw = 0;
    var timer = 0;

    function pageHidden() {
      return document.hidden === true || document.visibilityState === "hidden";
    }

    function paused() {
      var d = canvas.dataset;
      return pageHidden() || reduced() || !!(d && d.paused === "1");
    }

    function wake() {
      if (S.raf || timer) return;
      if (paused()) return;
      var wait = 0;
      if (lastDraw) {
        wait = FRAME_MS - (now() - lastDraw);
        if (wait < 1) wait = 0;
      }
      if (wait) {
        timer = setTimeout(function () { timer = 0; wake(); }, wait);
      } else {
        S.raf = requestAnimationFrame(frame);
      }
    }

    function measure() {
      var r = canvas.getBoundingClientRect();
      var cw = Math.max(40, Math.round(r.width) || 560);
      var ch = Math.max(20, Math.round(r.height) || VH);
      var dpr = Math.max(1, Math.min(3, window.devicePixelRatio || 1));
      var pw = Math.round(cw * dpr), ph = Math.round(ch * dpr);
      if (canvas.width !== pw) canvas.width = pw;
      if (canvas.height !== ph) canvas.height = ph;

      var want = Math.round(cw * VH / ch);
      var vw = Math.max(MIN_VW, Math.min(MAX_VW, want || VW));
      ctx.setTransform(dpr * (cw / vw), 0, 0, dpr * (ch / VH), 0, 0);
      return vw;
    }

    var S = {
      joined: 0,
      failures: 0,
      streak: 0,
      hint: false,
      phase: "idle",          /* idle | returning | joined | mix | fade | label */
      counter: 0,
      shape: SHAPES[0],
      colors: [[74, 143, 245], [65, 192, 126]],
      mixRGB: null,
      anchor: null,
      moving: null,
      start: { x: 0, y: 0, angle: 0 },
      target: { x: 0, y: 0 },
      seam: { x: 0, y: 0 },
      drag: false,
      dragOff: { x: 0, y: 0 },
      tPhase: 0,
      born: 0,
      raf: 0,
      last: 0
    };

    function now() {
      return (window.performance && performance.now) ? performance.now() : Date.now();
    }

    function updateAria() {
      var txt = "Пазл: собрано " + S.joined +
        " · стык: " + (SHAPE_RU[S.shape] || S.shape) + (S.hint ? " · подсказка" : "");
      canvas.setAttribute("aria-label", txt);
      canvas.setAttribute("data-joined", String(S.joined));
      canvas.setAttribute("data-shape", S.shape);
    }

    /* ---------- звук ---------- */
    var actx = null;
    function clickSound() {
      if (!soundEnabled()) return;
      try {
        var AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return;
        if (!actx) actx = new AC();
        if (actx.state === "suspended") { try { actx.resume(); } catch (e) {} }
        var t0 = actx.currentTime;
        var o = actx.createOscillator();
        var g = actx.createGain();
        o.type = "triangle";
        o.frequency.setValueAtTime(1180, t0);
        o.frequency.exponentialRampToValueAtTime(540, t0 + 0.05);
        g.gain.setValueAtTime(0.0001, t0);
        g.gain.exponentialRampToValueAtTime(0.12, t0 + 0.006);
        g.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.095);
        o.connect(g);
        g.connect(actx.destination);
        o.start(t0);
        o.stop(t0 + 0.11);
      } catch (e) { /* звук не критичен */ }
    }

    /* ---------- генерация пары ---------- */
    /* мешок форм: все 4 формы выпадают по кругу, соседний повтор исключён */
    function pickShape() {
      if (!S.bag || !S.bag.length) {
        S.bag = SHAPES.slice();
        for (var i = S.bag.length - 1; i > 0; i--) {
          var j = Math.floor(Math.random() * (i + 1));
          var tmp = S.bag[i]; S.bag[i] = S.bag[j]; S.bag[j] = tmp;
        }
        if (S.bag[0] === S.shape && S.bag.length > 1) {
          var k = 1 + Math.floor(Math.random() * (S.bag.length - 1));
          S.bag[0] = S.bag[k]; S.bag[k] = S.shape;
        }
      }
      return S.bag.shift();
    }

    function colDist(a, b) {
      return Math.sqrt(Math.pow(a[0] - b[0], 2) + Math.pow(a[1] - b[1], 2) + Math.pow(a[2] - b[2], 2));
    }

    function pickColors() {
      var a = Math.floor(Math.random() * PALETTE.length);
      var b = Math.floor(Math.random() * (PALETTE.length - 1));
      if (b >= a) b += 1;
      var guard = 0;
      while (guard++ < 24) {
        var same = (hexOf(PALETTE[a]) === hexOf(S.colors[0]) && hexOf(PALETTE[b]) === hexOf(S.colors[1])) ||
                   (hexOf(PALETTE[a]) === hexOf(S.colors[1]) && hexOf(PALETTE[b]) === hexOf(S.colors[0]));
        if (!same && colDist(PALETTE[a], PALETTE[b]) >= 95) break;
        a = (a + 1) % PALETTE.length;
        b = (b + 2) % PALETTE.length;
        if (b === a) b = (b + 1) % PALETTE.length;
      }
      return [PALETTE[a], PALETTE[b]];
    }

    function spawn() {
      var rnd = mulberry32((S.counter + 1) * 7919 + 13);

      /* В шапке зона широкая и низкая: деталь масштабируется по ширине,
         иначе на 620 px она занимает 7 % и читается как пустая полоса. */
      var inStrip = !!(canvas.closest && canvas.closest(".fid-strip"));
      var ph, pw;
      if (inStrip) {
        pw = Math.round(Math.min(120, Math.max(44, VW * 0.2)));
        ph = Math.round(Math.min(VH - 12, pw / 1.9));
      } else {
        ph = Math.round(Math.min(26, Math.max(20, VH * 0.48)));   /* ≈25 */
        pw = Math.round(Math.min(58, Math.max(34, ph * 1.8)));    /* ≈45: влезает под 45° */
      }
      var protr = Math.round(ph * 0.4);                             /* ≈10 */
      var ay = Math.round((VH - ph) / 2);

      var ax = Math.round(VW * 0.5 - pw + protr / 2);
      if (ax < 6) ax = 6;

      var jx = (rnd() - 0.5) * 8;
      var jy = (rnd() - 0.5) * 6;
      var maxX = Math.max(6, VW - pw - 6);
      var sx0 = Math.min(maxX, Math.round(VW * 0.5 + Math.max(pw * 1.9, VW * 0.16) + jx));
      var sy0 = Math.max(4, Math.min(VH - ph - 4, Math.round(ay + jy)));

      var steps = [15, 30, 45];
      /* В шапке деталь широкая (до 120 px) и низкая: поворот на 45° выводил
         её за верхний и нижний край зоны. Наклон остаётся в карточке, где
         высота 128 px, а здесь деталь встаёт прямо. */
      var tilt = inStrip ? 0 : (rnd() < 0.5 ? -1 : 1) * steps[Math.floor(rnd() * 3)];

      S.counter++;
      S.shape = pickShape();
      S.colors = pickColors();
      S.hint = false;

      S.anchor = {
        x: ax, y: ay, w: pw, h: ph, angle: 0,
        shape: S.shape, male: true, protr: protr,
        base: S.colors[0]
      };
      S.moving = {
        x: sx0, y: sy0, w: pw, h: ph, angle: tilt,
        shape: S.shape, male: false, protr: protr,
        base: S.colors[1]
      };
      S.start = { x: sx0, y: sy0, angle: tilt };
      S.target = { x: ax + pw, y: ay };
      S.seam = { x: ax + pw, y: ay + ph / 2 };
      S.phase = "idle";
      S.drag = false;
      S.born = now();
      updateAria();
    }

    /* ---------- математика ---------- */
    function angleNorm(a) {
      a = a % 360;
      if (a > 180) a -= 360;
      if (a < -180) a += 360;
      return a;
    }
    function piecePoint(p, lx, ly) {
      var cx = p.x + p.w / 2, cy = p.y + p.h / 2;
      var a = p.angle * Math.PI / 180;
      var dx = lx - p.w / 2, dy = ly - p.h / 2;
      return {
        x: cx + dx * Math.cos(a) - dy * Math.sin(a),
        y: cy + dx * Math.sin(a) + dy * Math.cos(a)
      };
    }
    function hit(p, px, py) {
      /* Деталь маленькая (45x25 на канве 52 px): нажатие считаем по габариту
         без поворота, с запасом 6 px — иначе половина видимой детали не берётся. */
      var cx = p.x + p.w / 2, cy = p.y + p.h / 2;
      return Math.abs(px - cx) <= p.w / 2 + 6 && Math.abs(py - cy) <= p.h / 2 + 6;
    }
    function socketMouth() {
      var p = S.moving;
      return piecePoint(p, 0, p.h / 2);
    }

    /* ---------- профиль стыка ----------
     * Рисуется от (x0, 0) вниз до (x0, h). «out» — выступ наружу для шипа
     * (male) и такой же отступ внутрь для гнезда (female): x = x0 + out.
     */
    function connector(g, x0, h, shape, P) {
      var cy = h / 2;
      var th = Math.min(7, h * 0.26);

      if (shape === "tooth") {
        g.lineTo(x0, cy - th);
        g.lineTo(x0 + P, cy - th);
        g.lineTo(x0 + P, cy + th);
        g.lineTo(x0, cy + th);
      } else if (shape === "trapezoid") {
        var b = th * 1.22, t = th * 0.6;
        g.lineTo(x0, cy - b);
        g.lineTo(x0 + P, cy - t);
        g.lineTo(x0 + P, cy + t);
        g.lineTo(x0, cy + b);
      } else if (shape === "double") {
        var e = h * 0.125, c = e * 1.85, p2 = P * 0.86;
        g.lineTo(x0, cy - c - e);
        g.lineTo(x0 + p2, cy - c - e);
        g.lineTo(x0 + p2, cy - c + e);
        g.lineTo(x0, cy - c + e);
        g.lineTo(x0, cy + c - e);
        g.lineTo(x0 + p2, cy + c - e);
        g.lineTo(x0 + p2, cy + c + e);
        g.lineTo(x0, cy + c + e);
      } else {                            /* neck — круглая шейка */
        var ns = th * 0.55;
        var R = P * 0.46;
        var xc = x0 + P - R;
        var a = Math.asin(Math.min(1, ns / R));
        var hx = Math.sqrt(Math.max(0.01, R * R - ns * ns));
        g.lineTo(xc - hx, cy - ns);
        g.arc(xc, cy, R, Math.PI + a, Math.PI - a, false);
        g.lineTo(x0, cy + ns);
      }
    }

    function outline(g, p) {
      var w = p.w, h = p.h, P = p.protr || 10;
      g.beginPath();
      if (p.male) {
        g.moveTo(0, 0);
        g.lineTo(w, 0);
        connector(g, w, h, p.shape, P);
        g.lineTo(w, h);          /* коннектор заканчивается выше/ниже угла */
        g.lineTo(0, h);
      } else {
        g.moveTo(0, 0);
        connector(g, 0, h, p.shape, P);
        g.lineTo(0, h);
        g.lineTo(w, h);
        g.lineTo(w, 0);
      }
      g.closePath();
    }

    function roundRect(g, x, y, w, h, r) {
      r = Math.min(r, w / 2, h / 2);
      g.beginPath();
      g.moveTo(x + r, y);
      g.arcTo(x + w, y, x + w, y + h, r);
      g.arcTo(x + w, y + h, x, y + h, r);
      g.arcTo(x, y + h, x, y, r);
      g.arcTo(x, y, x + w, y, r);
      g.closePath();
    }

    /* цвет детали в текущей фазе */
    function pieceColor(p, t) {
      if (S.phase === "mix" && S.mixRGB) {
        var k = Math.min(1, (t - S.tPhase) / MIX_MS);
        k = k * k * (3 - 2 * k);
        return lerpCol(p.base, S.mixRGB, k);
      }
      if ((S.phase === "fade" || S.phase === "label") && S.mixRGB) return S.mixRGB;
      return p.base;
    }

    function drawPiece(g, p, alpha, col, glow) {
      if (!p || alpha <= 0.002) return;
      g.save();
      g.globalAlpha = Math.min(1, alpha);
      g.translate(p.x + p.w / 2, p.y + p.h / 2);
      g.rotate(p.angle * Math.PI / 180);
      g.translate(-p.w / 2, -p.h / 2);
      outline(g, p);
      g.fillStyle = css(col, 0);
      g.fill();
      g.lineJoin = "round";
      // Золотая подсветка: пойманный стык виден сразу, без белых вспышек.
      g.lineWidth = glow ? 1.7 : 1;
      g.strokeStyle = glow ? "rgba(255,206,110,0.95)" : css(col, 0.42);
      if (glow) {
        g.shadowColor = "rgba(255,190,70,0.6)";
        g.shadowBlur = 12;
      }
      g.stroke();
      g.restore();
    }

    /* ---------- события ---------- */
    function evXY(e) {
      var r = canvas.getBoundingClientRect();
      return {
        x: (e.clientX - r.left) / (r.width / VW),
        y: (e.clientY - r.top) / (r.height / VH)
      };
    }

    function onDown(e) {
      if (S.phase !== "idle" || !S.moving) return;
      var pt = evXY(e);
      if (!hit(S.moving, pt.x, pt.y)) return;
      e.preventDefault();
      S.drag = true;
      S.dragOff = { x: pt.x - S.moving.x, y: pt.y - S.moving.y };
      try { canvas.setPointerCapture(e.pointerId); } catch (err) {}
      canvas.style.cursor = "grabbing";
    }

    function onMove(e) {
      if (!S.moving) return;
      var pt = evXY(e);
      if (!S.drag) {
        canvas.style.cursor = (S.phase === "idle" && hit(S.moving, pt.x, pt.y)) ? "grab" : "default";
        return;
      }
      e.preventDefault();
      S.moving.x = Math.max(-4, Math.min(VW - S.moving.w + 4, pt.x - S.dragOff.x));
      S.moving.y = Math.max(-4, Math.min(VH - S.moving.h + 4, pt.y - S.dragOff.y));
      // Взятую деталь ведём и выпрямляем: без поворота наклон 30/45°
      // не давал соединить детали вообще.
      S.moving.angle *= 0.55;
    }

    function onUp(e) {
      if (!S.drag) return;
      S.drag = false;
      canvas.style.cursor = "grab";
      try { canvas.releasePointerCapture(e.pointerId); } catch (err) {}
      if (S.phase !== "idle") return;

      var mouth = socketMouth();
      var d = Math.hypot(mouth.x - S.seam.x, mouth.y - S.seam.y);
      /* Угол — декоративный: деталь выпрямляется при переносе, и требовать
         остаточный угол ≤12° при быстром жесте значило не дать соединить вовсе. */
      if (d <= TOL_DIST) join();
      else fail();
    }

    function join() {
      if (!S.moving) return false;
      S.moving.x = S.target.x;
      S.moving.y = S.target.y;
      S.moving.angle = 0;
      S.joined++;
      S.streak = 0;
      S.hint = false;
      S.mixRGB = mixCols(S.colors[0], S.colors[1]);
      S.tPhase = now();
      clickSound();

      if (reduced()) {
        /* без растворения: цвет меняется мгновенно, детали остаются на месте */
        S.moving.base = S.mixRGB;
        S.anchor.base = S.mixRGB;
        S.phase = "fade";
      } else {
        S.phase = "joined";
      }
      updateAria();
      return true;
    }

    function fail() {
      S.failures++;
      S.streak++;
      if (S.streak >= 3) S.hint = true;
      S.phase = "returning";
      S.tPhase = now();
      updateAria();
    }

    canvas.addEventListener("pointerdown", onDown);
    canvas.addEventListener("pointermove", onMove);
    canvas.addEventListener("pointerup", onUp);
    canvas.addEventListener("pointercancel", onUp);
    canvas.addEventListener("pointerleave", function () {
      if (!S.drag) canvas.style.cursor = "default";
    });

    /* ---------- кадр ---------- */
    function update(t, dt) {
      if (S.drag && S.moving) {
        /* при переносе деталь выравнивается: угол в допуск попадает не сразу */
        var k = 1 - Math.exp(-9 * dt);
        S.moving.angle += (0 - S.moving.angle) * k;
        if (Math.abs(S.moving.angle) < 0.2) S.moving.angle = 0;
      }
      if (S.phase === "joined" && t - S.tPhase >= FLASH_MS) {
        S.phase = "mix";
        S.tPhase = t;
      } else if (S.phase === "mix" && t - S.tPhase >= MIX_MS) {
        S.phase = "fade";
        S.tPhase = t;
      } else if (S.phase === "fade" && t - S.tPhase >= FADE_MS) {
        /* фейд закончился — сразу новая пара; иначе фаза зацикливается и детали мигают */
        spawn();
      } else if (S.phase === "returning" && t - S.tPhase >= RET_MS) {
        S.phase = "idle";
      }
    }

    function drawDots(g) {
      g.save();
      g.fillStyle = "rgba(255,255,255,0.045)";
      for (var x = 8; x < VW; x += 16) {
        for (var y = 9; y < VH; y += 14) g.fillRect(x, y, 1, 1);
      }
      g.restore();
    }

    function drawFlash(g, t) {
      var k = Math.min(1, (t - S.tPhase) / FLASH_MS);
      var R = 5 + 20 * k;
      var c = S.mixRGB || [255, 255, 255];
      var cx = S.seam.x, cy = S.seam.y;
      g.save();
      var grad = g.createRadialGradient(cx, cy, 0, cx, cy, R);
      grad.addColorStop(0, "rgba(255,222,150," + (0.95 * (1 - k)) + ")");
      grad.addColorStop(0.45, "rgba(" + Math.round(c[0]) + "," + Math.round(c[1]) + "," +
        Math.round(c[2]) + "," + (0.55 * (1 - k)) + ")");
      grad.addColorStop(1, "rgba(255,255,255,0)");
      g.fillStyle = grad;
      g.beginPath();
      g.arc(cx, cy, R, 0, Math.PI * 2);
      g.fill();
      g.globalAlpha = 1 - k;
      g.strokeStyle = "rgba(255,206,110,0.9)";
      g.lineWidth = 1.4;
      g.beginPath();
      g.arc(cx, cy, 3 + 16 * k, 0, Math.PI * 2);
      g.stroke();
      g.restore();
    }



    function drawHint(g, t) {
      if (!S.moving) return;
      var pulse = 0.5 + 0.5 * Math.sin(t / 160);
      var P = S.moving.protr || 10;
      g.save();
      g.globalAlpha = 0.35 + 0.45 * pulse;
      g.strokeStyle = ACCENT;
      g.lineWidth = 1.4 + 1.2 * pulse;
      g.setLineDash([3, 2]);
      g.lineDashOffset = -(t / 34) % 40;
      roundRect(g, S.target.x - 5, S.target.y + 3, P + 12, S.moving.h - 6, 4);
      g.stroke();
      g.restore();
    }

    function draw(t) {
      var g = ctx;
      g.clearRect(0, 0, VW, VH);
      g.save();

      /* подложка */
      roundRect(g, 0.5, 0.5, VW - 1, VH - 1, 8);
      g.fillStyle = "rgba(255,255,255,0.022)";
      g.fill();
      g.strokeStyle = "rgba(255,255,255,0.06)";
      g.lineWidth = 1;
      g.stroke();
      drawDots(g);

      /* призрак цели */
      if (S.moving && (S.phase === "idle" || S.phase === "returning")) {
        g.save();
        g.globalAlpha = S.hint ? 0.28 : 0.11;
        g.setLineDash([3, 3]);
        g.strokeStyle = S.hint ? ACCENT : INK;
        g.lineWidth = 1;
        g.translate(S.target.x, S.target.y);
        outline(g, S.moving);
        g.stroke();
        g.restore();
      }

      var alpha = 1, glow = false;
      if (S.phase === "joined" || S.phase === "mix") {
        glow = true;
      } else if (S.phase === "fade") {
        alpha = 1 - Math.min(1, (t - S.tPhase) / FADE_MS);
        glow = true;
      } else if (false) {
      } else if (S.born && t - S.born < BORN_MS && S.phase === "idle") {
        alpha = Math.min(1, (t - S.born) / BORN_MS);
      }

      /* возврат на место */
      if (S.phase === "returning" && S.moving) {
        var k = Math.min(1, (t - S.tPhase) / RET_MS);
        var e = 1 - Math.pow(1 - k, 3);
        S.moving.x = S.moving.x + (S.start.x - S.moving.x) * Math.min(1, 0.35 + e);
        S.moving.y = S.moving.y + (S.start.y - S.moving.y) * Math.min(1, 0.35 + e);
        if (k >= 1) {
          S.moving.x = S.start.x;
          S.moving.y = S.start.y;
          S.moving.angle = S.start.angle;
        }
      }

      var ca = S.anchor ? pieceColor(S.anchor, t) : [0, 0, 0];
      var cm = S.moving ? pieceColor(S.moving, t) : [0, 0, 0];

      /* шов */
      if ((S.phase === "joined" || S.phase === "mix") && S.anchor) {
        g.save();
        g.globalAlpha = 0.55;
        g.strokeStyle = "rgba(255,255,255,0.6)";
        g.lineWidth = 1.2;
        g.beginPath();
        g.moveTo(S.seam.x, S.seam.y - S.anchor.h * 0.3);
        g.lineTo(S.seam.x, S.seam.y + S.anchor.h * 0.3);
        g.stroke();
        g.restore();
      }

      drawPiece(g, S.anchor, alpha, ca, glow);
      drawPiece(g, S.moving, alpha, cm, glow);

      if (S.phase === "joined") drawFlash(g, t);
      if (S.hint && (S.phase === "idle" || S.phase === "returning")) drawHint(g, t);

      g.restore();
    }

    function frame(t) {
      S.raf = 0;
      if (paused()) { S.last = 0; return; }
      if (!S.last) S.last = t;
      var dt = Math.min(0.06, (t - S.last) / 1000);
      S.last = t;
      update(t, dt);
      draw(t);
      lastDraw = t;
      wake();
    }

    /* сторож: если браузер притормозил rAF, состояние всё равно продвигается
       по таймеру. В скрытой вкладке, под reduce и на паузе сторожа нет —
       иначе он и был тем самым фоном, который жёг ядро. */
    var wd = setInterval(function () {
      if (paused()) return;
      var t = now();
      if (t - S.last > 140) {
        var dt = Math.min(0.06, (t - S.last) / 1000);
        S.last = t;
        update(t, dt);
        draw(t);
        lastDraw = t;
        wake();
      }
    }, 120);

    /* Сигналы, после которых спящий цикл надо разбудить. */
    var resume = function () {
      S.last = 0;
      lastDraw = 0;
      if (paused()) { draw(S.last || now()); return; }
      wake();
    };
    document.addEventListener("visibilitychange", resume, false);
    if (mq) {
      if (mq.addEventListener) mq.addEventListener("change", resume);
      else if (mq.addListener) mq.addListener(resume);
    }
    if (window.MutationObserver) {
      try {
        var pmo = new MutationObserver(resume);
        pmo.observe(canvas, { attributes: true, attributeFilter: ["data-paused"] });
      } catch (e) {}
    }

    function snapshot() {
      var p = S.moving, a = S.anchor;
      return {
        joined: S.joined,
        failures: S.failures,
        streak: S.streak,
        hint: S.hint,
        phase: S.phase,
        counter: S.counter,
        shape: S.shape,
        shapeRu: SHAPE_RU[S.shape] || S.shape,
        colors: [hexOf(S.colors[0]), hexOf(S.colors[1])],
        mix: S.mixRGB ? hexOf(S.mixRGB) : null,
        mixRgb: S.mixRGB ? [Math.round(S.mixRGB[0]), Math.round(S.mixRGB[1]), Math.round(S.mixRGB[2])] : null,
        sound: soundEnabled(),
        reducedMotion: reduced(),
        anchor: a ? { x: a.x, y: a.y, w: a.w, h: a.h, color: hexOf(a.base), shape: a.shape } : null,
        moving: p ? { x: p.x, y: p.y, w: p.w, h: p.h, angle: p.angle, color: hexOf(p.base), shape: p.shape } : null,
        start: { x: S.start.x, y: S.start.y, angle: S.start.angle },
        target: { x: S.target.x, y: S.target.y },
        seam: { x: S.seam.x, y: S.seam.y },
        slotMouth: p ? socketMouth() : null,
        tolerance: { dist: TOL_DIST, angle: TOL_ANG },
        pieces: 2,
        size: { w: VW, h: VH }
      };
    }

    /* пересчёт логической ширины под пропорции зоны */
    function reflow() {
      var vw = measure();
      if (vw !== VW) {
        /* Деталь размечается при spawn от логической ширины: масштабировать
           только x мало — на широкой зоне (шапка) она остаётся 7 % ширины.
           Пока ход не начат, размечаем заново под новую ширину. */
        if (S.phase === "idle" && !S.drag) {
          VW = vw;
          spawn();
          try { draw(now()); } catch (e) {}
          return;
        }
        var k = vw / VW;
        var pts = [S.anchor, S.moving, S.start, S.target, S.seam];
        for (var i = 0; i < pts.length; i++) {
          if (pts[i] && typeof pts[i].x === "number") pts[i].x *= k;
        }
        VW = vw;
      }
    }

    VW = measure();
    spawn();

    /* первый кадр синхронно: в скрытой вкладке rAF не тикает */
    try { measure(); draw(S.last || now()); } catch (e) {}

    wake();

    var ro = null;
    if (window.ResizeObserver) {
      ro = new ResizeObserver(function () { try { reflow(); draw(now()); } catch (e) {} });
      try { ro.observe(canvas); } catch (e) {}
    } else {
      window.addEventListener("resize", reflow);
    }

    var api = {
      state: snapshot,
      init: init,
      /* программное соединение/промах — для проверок и автотестов */
      autoJoin: function () {
        if (S.phase !== "idle" || !S.moving) return false;
        return join();
      },
      autoFail: function () {
        if (S.phase !== "idle") return false;
        fail();
        return true;
      },
      destroy: function () {
        cancelAnimationFrame(S.raf);
        if (timer) clearTimeout(timer);
        clearInterval(wd);
        if (ro) ro.disconnect();
        canvas.removeEventListener("pointerdown", onDown);
        canvas.removeEventListener("pointermove", onMove);
        canvas.removeEventListener("pointerup", onUp);
        canvas.removeEventListener("pointercancel", onUp);
        try { delete canvas.__knimeFidget; } catch (e) { canvas.__knimeFidget = null; }
      }
    };
    canvas.__knimeFidget = api;
    lastApi = api;
    return api;
  }

  var NS = window.ATLAS_FIDGETS = window.ATLAS_FIDGETS || {};
  NS.knime = {
    init: init,
    state: function () { return lastApi ? lastApi.state() : null; }
  };

  function scan() {
    var nodes = document.querySelectorAll(".fidget-knime canvas");
    for (var i = 0; i < nodes.length; i++) {
      var c = nodes[i];
      if (!c.__knimeFidget) { try { init(c); } catch (e) {} }
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", scan);
  } else {
    scan();
  }
  try {
    var mo = new MutationObserver(function () { scan(); });
    mo.observe(document.documentElement, { childList: true, subtree: true });
  } catch (e) {}
})();
