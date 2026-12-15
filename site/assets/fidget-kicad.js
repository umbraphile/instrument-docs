/* Атлас: безделушка KiCad — сетка-трейл с перекатом.
   Контейнер .fidget-kicad, холст 128x64 (CSS), буфер по devicePixelRatio.
   Сетка 8x4 по 16 px: pointerdown тянет линию, pointerup скатывает её
   от конца к началу и испаряет. API: window.ATLAS_FIDGETS.kicad =
   { init(canvas), scan(), state(idx) }. Без библиотек, работает по file://. */
(function () {
  "use strict";

  var NS = (window.ATLAS_FIDGETS = window.ATLAS_FIDGETS || {});
  if (NS.kicad && NS.kicad.__built) return;

  var W = 128, H = 64, COLS = 8, ROWS = 4, CELL = 16;
  var INSET = 1, RADIUS = 3;
  var ROLL_MS = 560;       /* перекат от конца к началу */
  var EVAP_MS = 140;       /* испарение остатка */
  var FALLBACK_MESH = "#7ee787";
  var FALLBACK_DATA = "#d2a8ff";
  var FALLBACK_PANEL = "#161b22";
  var FALLBACK_ACCENT = "#2f81f7";
  var FRAME_MS = 1000 / 30;   /* потолок переката: не чаще 30 кадров в секунду */

  var instances = [];
  var uid = 0;
  var mq = null;
  try {
    mq = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
  } catch (e) { mq = null; }

  function reducedNow() {
    return !!(mq && mq.matches);
  }

  function pageHidden() {
    return document.hidden === true || document.visibilityState === "hidden";
  }

  /* data-paused="1" ставит пауза фиджетов из app.js: канвас ушёл из вида. */
  function canvasPaused(c) {
    var d = c && c.dataset;
    return !!(d && d.paused === "1");
  }

  /* ------------------------------------------------------------------ */
  /* Цвета из CSS-переменных                                             */
  /* ------------------------------------------------------------------ */
  function parseColor(raw, fallback) {
    if (!raw) return fallback;
    var s = String(raw).trim();
    var m;
    if (s.charAt(0) === "#") {
      if (s.length === 4) {
        return [parseInt(s.charAt(1) + s.charAt(1), 16),
                parseInt(s.charAt(2) + s.charAt(2), 16),
                parseInt(s.charAt(3) + s.charAt(3), 16), 1];
      }
      if (s.length === 7) {
        return [parseInt(s.slice(1, 3), 16),
                parseInt(s.slice(3, 5), 16),
                parseInt(s.slice(5, 7), 16), 1];
      }
      return fallback;
    }
    m = s.match(/^rgba?\(([^)]+)\)$/i);
    if (m) {
      var p = m[1].split(/[,\s/]+/).filter(function (x) { return x !== ""; });
      if (p.length >= 3) {
        return [Math.round(parseFloat(p[0])),
                Math.round(parseFloat(p[1])),
                Math.round(parseFloat(p[2])),
                p.length > 3 ? parseFloat(p[3]) : 1];
      }
    }
    return fallback;
  }

  function cssVar(name, fallback) {
    try {
      var v = getComputedStyle(document.documentElement).getPropertyValue(name);
      if (v && v.trim()) return v.trim();
    } catch (e) {}
    return fallback;
  }

  function palette() {
    return {
      mesh: parseColor(cssVar("--fx-mesh", FALLBACK_MESH), [126, 231, 135, 1]),
      data: parseColor(cssVar("--fx-data", FALLBACK_DATA), [210, 168, 255, 1]),
      panel: parseColor(cssVar("--panel", FALLBACK_PANEL), [22, 27, 34, 1]),
      accent: parseColor(cssVar("--accent", FALLBACK_ACCENT), [47, 129, 247, 1])
    };
  }

  function mix(a, b, t) {
    t = t < 0 ? 0 : t > 1 ? 1 : t;
    return "rgba(" + Math.round(a[0] + (b[0] - a[0]) * t) + "," +
                    Math.round(a[1] + (b[1] - a[1]) * t) + "," +
                    Math.round(a[2] + (b[2] - a[2]) * t) + ",";
  }

  function rgba(c, alpha) {
    return "rgba(" + c[0] + "," + c[1] + "," + c[2] + "," + alpha + ")";
  }

  /* ------------------------------------------------------------------ */
  /* Геометрия сетки                                                     */
  /* ------------------------------------------------------------------ */
  function clampCell(c, r) {
    return {
      c: c < 0 ? 0 : c >= COLS ? COLS - 1 : c,
      r: r < 0 ? 0 : r >= ROWS ? ROWS - 1 : r
    };
  }

  function inside(c, r) {
    return c >= 0 && c < COLS && r >= 0 && r < ROWS;
  }

  /* Все ячейки между двумя (суперобложная линия), без повторов подряд. */
  function lineCells(a, b) {
    var out = [];
    var x0 = a.c, y0 = a.r, x1 = b.c, y1 = b.r;
    var dx = Math.abs(x1 - x0), sx = x0 < x1 ? 1 : -1;
    var dy = -Math.abs(y1 - y0), sy = y0 < y1 ? 1 : -1;
    var err = dx + dy;
    var guard = 0;
    while (guard++ < 256) {
      out.push({ c: x0, r: y0 });
      if (x0 === x1 && y0 === y1) break;
      var e2 = 2 * err;
      if (e2 >= dy) { err += dy; x0 += sx; }
      if (e2 <= dx) { err += dx; y0 += sy; }
    }
    return out;
  }

  function cellAt(inst, clientX, clientY) {
    var rect = inst.canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    var x = (clientX - rect.left) * W / rect.width;
    var y = (clientY - rect.top) * H / rect.height;
    var c = Math.floor(x / CELL);
    var r = Math.floor(y / CELL);
    if (!inside(c, r)) return null;
    return { c: c, r: r };
  }

  function roundRect(ctx, x, y, w, h, rad) {
    if (w <= 0 || h <= 0) return;
    var r = Math.min(rad, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  /* ------------------------------------------------------------------ */
  /* Экземпляр                                                           */
  /* ------------------------------------------------------------------ */
  function Fidget(canvas) {
    this.canvas = canvas;
    this.idx = uid++;
    this.ctx = canvas.getContext("2d");
    this.dpr = 1;
    this.pal = palette();
    this.trail = [];
    this.pressed = false;
    this.phase = "idle";
    this.roll = null;         /* {start, cells, mesh, data} */
    this.raf = 0;
    this.focused = false;
    this.cursor = { c: 0, r: 0 };
    this.keyHeld = false;
    this.lastKeyCell = null;

    canvas.setAttribute("tabindex", "0");
    if (!canvas.getAttribute("role")) canvas.setAttribute("role", "application");
    if (!canvas.getAttribute("aria-label")) {
      canvas.setAttribute("aria-label",
        "Дорожка по сетке 8 на 4: стрелки двигают курсор, пробел тянет дорожку");
    }
    try { canvas.style.touchAction = "none"; } catch (e) {}

    this.bind();
    this.resize();
    this.watchDpr();
    this.watchPause();
    this.draw();
  }

  /* Смена devicePixelRatio (перетащили окно на другой монитор, зум). */
  Fidget.prototype.watchDpr = function () {
    var self = this;
    if (!window.matchMedia) return;
    var dpr = window.devicePixelRatio || 1;
    var m = null;
    try { m = window.matchMedia("(resolution: " + dpr + "dppx)"); } catch (e) { return; }
    var onChange = function () {
      if (m.removeEventListener) m.removeEventListener("change", onChange);
      self.resize();
      self.draw();
      self.watchDpr();
    };
    if (m.addEventListener) m.addEventListener("change", onChange);
  };

  Fidget.prototype.bind = function () {
    var self = this;
    var canvas = this.canvas;

    canvas.addEventListener("pointerdown", function (e) {
      if (e.pointerType === "mouse" && e.button !== 0) return;
      var cell = cellAt(self, e.clientX, e.clientY);
      if (!cell) return;
      e.preventDefault();
      try { canvas.setPointerCapture(e.pointerId); } catch (err) {}
      self.cancelRoll();
      self.trail = [cell];
      self.pressed = true;
      self.phase = "draw";
      self.cursor = { c: cell.c, r: cell.r };
      self.pal = palette();
      self.draw();
    }, false);

    canvas.addEventListener("pointermove", function (e) {
      if (!self.pressed) return;
      var cell = cellAt(self, e.clientX, e.clientY);
      if (!cell) return;
      e.preventDefault();
      self.extend(cell);
    }, false);

    function release(e) {
      if (!self.pressed) return;
      self.pressed = false;
      self.releaseTrail();
    }
    canvas.addEventListener("pointerup", release, false);
    canvas.addEventListener("pointercancel", release, false);
    canvas.addEventListener("lostpointercapture", function () {
      if (self.pressed) { self.pressed = false; self.releaseTrail(); }
    }, false);

    canvas.addEventListener("keydown", function (e) {
      var k = e.key;
      var move = false;
      var c = self.cursor.c, r = self.cursor.r;
      if (k === "ArrowLeft") { c -= 1; move = true; }
      else if (k === "ArrowRight") { c += 1; move = true; }
      else if (k === "ArrowUp") { r -= 1; move = true; }
      else if (k === "ArrowDown") { r += 1; move = true; }
      if (move) {
        e.preventDefault();
        var nc = clampCell(c, r);
        self.cursor = nc;
        if (self.keyHeld) self.extend(nc);
        else self.draw();
        return;
      }
      if (k === " " || k === "Spacebar" || k === "Enter") {
        e.preventDefault();
        if (e.repeat) return;
        if (!self.keyHeld) {
          self.cancelRoll();
          self.keyHeld = true;
          self.trail = [{ c: self.cursor.c, r: self.cursor.r }];
          self.phase = "draw";
          self.pal = palette();
        }
        self.draw();
        return;
      }
      if (k === "Escape" && (self.keyHeld || self.pressed)) {
        self.keyHeld = false;
        self.pressed = false;
        self.trail = [];
        self.phase = "idle";
        self.draw();
      }
    }, false);

    canvas.addEventListener("keyup", function (e) {
      var k = e.key;
      if (k === " " || k === "Spacebar" || k === "Enter") {
        e.preventDefault();
        if (self.keyHeld) {
          self.keyHeld = false;
          self.releaseTrail();
        }
      }
    }, false);

    canvas.addEventListener("focus", function () {
      self.focused = true;
      self.draw();
    }, false);
    canvas.addEventListener("blur", function () {
      self.focused = false;
      if (self.keyHeld) {
        self.keyHeld = false;
        self.releaseTrail();
      } else {
        self.draw();
      }
    }, false);

    if (window.ResizeObserver) {
      try {
        this.ro = new ResizeObserver(function () { self.resize(); self.draw(); });
        this.ro.observe(canvas);
      } catch (e) {}
    } else {
      window.addEventListener("resize", function () { self.resize(); self.draw(); }, false);
    }
  };

  Fidget.prototype.resize = function () {
    var rect = this.canvas.getBoundingClientRect();
    // Шапка теперь широкая: сетка считается по фактическому размеру, иначе
    // восемь ячеек растягиваются в полосы и холст читается как тёмное пятно.
    var cssW = Math.max(96, Math.round(rect.width) || W);
    var cssH = Math.max(36, Math.round(rect.height) || H);
    var inStrip = !!(this.canvas.closest && this.canvas.closest(".fid-strip"));
    var cell = Math.round(cssH / (inStrip ? 3 : 4));
    cell = Math.max(inStrip ? 12 : 10, Math.min(24, cell));
    CELL = cell;
    COLS = Math.max(6, Math.round(cssW / cell));
    ROWS = Math.max(3, Math.round(cssH / cell));
    W = COLS * cell;
    H = ROWS * cell;
    var dpr = window.devicePixelRatio || 1;
    if (dpr < 1) dpr = 1;
    if (dpr > 3) dpr = 3;
    var bw = Math.max(1, Math.round((rect.width || W) * dpr));
    var bh = Math.max(1, Math.round((rect.height || H) * dpr));
    if (this.canvas.width !== bw) this.canvas.width = bw;
    if (this.canvas.height !== bh) this.canvas.height = bh;
    this.dpr = dpr;
    /* Растягиваем систему W x H на буфер: рамка контейнера съедает пару
       пикселей, из-за чего правый/нижний край иначе обрезался. */
    this.sx = bw / W;
    this.sy = bh / H;
    this.ctx = this.canvas.getContext("2d");
    this.ctx.setTransform(this.sx, 0, 0, this.sy, 0, 0);
  };

  Fidget.prototype.lastCell = function () {
    return this.trail.length ? this.trail[this.trail.length - 1] : null;
  };

  Fidget.prototype.extend = function (cell) {
    var last = this.lastCell();
    if (!last) { this.trail.push(cell); this.draw(); return; }
    if (last.c === cell.c && last.r === cell.r) return;
    var seg = lineCells(last, cell);
    for (var i = 1; i < seg.length; i++) {
      var s = seg[i];
      var prev = this.trail[this.trail.length - 1];
      if (prev && prev.c === s.c && prev.r === s.r) continue;
      this.trail.push({ c: s.c, r: s.r });
    }
    this.cursor = { c: cell.c, r: cell.r };
    this.draw();
  };

  Fidget.prototype.releaseTrail = function () {
    if (!this.trail.length) { this.phase = "idle"; this.draw(); return; }
    if (reducedNow()) {
      this.trail = [];
      this.phase = "idle";
      this.roll = null;
      this.draw();
      return;
    }
    this.roll = {
      start: this.now(),
      cells: this.trail.slice(),
      mesh: this.pal.mesh,
      data: this.pal.data
    };
    this.trail = [];
    this.phase = "roll";
    this.tick();
  };

  Fidget.prototype.cancelRoll = function () {
    if (this.roll) { this.roll = null; }
    if (this.raf) {
      try { cancelAnimationFrame(this.raf); } catch (e) {}
      this.raf = 0;
    }
    if (this.holdTimer) {
      try { clearTimeout(this.holdTimer); } catch (e) {}
      this.holdTimer = 0;
    }
    this.holdAt = 0;
    this.phase = "idle";
  };

  Fidget.prototype.now = function () {
    return (window.performance && performance.now) ? performance.now() : Date.now();
  };

  /* Перекат не крутится, пока вкладка скрыта, включён reduce или канвас
     помечен data-paused="1": останавливаемся и запоминаем момент замирания,
     чтобы после возврата перекат продолжился с того же места. */
  Fidget.prototype.blocked = function () {
    return pageHidden() || reducedNow() || canvasPaused(this.canvas);
  };

  Fidget.prototype.tick = function () {
    var self = this;
    this.raf = 0;
    if (!this.roll) return;
    if (this.blocked()) {
      if (!this.holdAt) this.holdAt = this.now();
      return;
    }
    var now = this.now();
    if (this.holdAt) {
      this.roll.start += now - this.holdAt;
      this.holdAt = 0;
    }
    if (this.lastDraw && now - this.lastDraw < FRAME_MS - 1) {
      this.holdTimer = setTimeout(function () { self.holdTimer = 0; self.tick(); }, FRAME_MS);
      return;
    }
    var el = now - this.roll.start;
    if (el >= ROLL_MS + EVAP_MS) {
      this.roll = null;
      this.phase = "idle";
      this.lastDraw = 0;
      this.draw();
      return;
    }
    this.phase = el < ROLL_MS ? "roll" : "evaporate";
    this.draw();
    this.lastDraw = now;
    this.raf = requestAnimationFrame(function () { self.tick(); });
  };

  /* Сигналы, после которых замерший перекат надо продолжить. */
  Fidget.prototype.watchPause = function () {
    var self = this;
    if (this._pauseWatched) return;
    this._pauseWatched = true;
    var resume = function () {
      self.lastDraw = 0;
      if (self.blocked()) return;
      if (self.roll) self.tick();
      else self.draw();
    };
    document.addEventListener("visibilitychange", resume, false);
    if (mq) {
      if (mq.addEventListener) mq.addEventListener("change", resume);
      else if (mq.addListener) mq.addListener(resume);
    }
    if (window.MutationObserver) {
      try {
        this._mo = new MutationObserver(resume);
        this._mo.observe(this.canvas, { attributes: true, attributeFilter: ["data-paused"] });
      } catch (e) { this._mo = null; }
    }
  };

  /* ------------------------------------------------------------------ */
  /* Отрисовка                                                           */
  /* ------------------------------------------------------------------ */
  Fidget.prototype.cellRect = function (c, r, shrink) {
    var s = shrink || 0;
    var size = CELL - INSET * 2 - s * 2;
    return {
      x: c * CELL + INSET + s,
      y: r * CELL + INSET + s,
      w: size,
      h: size
    };
  };

  Fidget.prototype.draw = function () {
    var ctx = this.ctx;
    if (!ctx) return;
    /* reduce анимацию выключает, но статичный кадр рисовать надо;
       скрытая вкладка и пауза канваса не рисуют вовсе. */
    if (pageHidden() || canvasPaused(this.canvas)) return;
    ctx.setTransform(this.sx || 1, 0, 0, this.sy || 1, 0, 0);
    ctx.clearRect(0, 0, W, H);

    var pal = this.pal;
    ctx.fillStyle = rgba(pal.panel, 1);
    ctx.fillRect(0, 0, W, H);

    /* Фон: 32 квадрата с лёгкой обводкой. */
    ctx.lineWidth = 1;
    for (var r = 0; r < ROWS; r++) {
      for (var c = 0; c < COLS; c++) {
        var b = this.cellRect(c, r, 0);
        roundRect(ctx, b.x + 0.5, b.y + 0.5, b.w - 1, b.h - 1, RADIUS - 0.5);
        ctx.fillStyle = "rgba(140,160,190,0.16)";
        ctx.fill();
        ctx.strokeStyle = "rgba(127,127,127,0.16)";
        ctx.stroke();
      }
    }

    if (this.roll) this.drawRoll(ctx);
    else if (this.trail.length) this.drawTrail(ctx, this.trail, pal.mesh, pal.data, 1, 0);
    else if (this.focused) this.drawCursor(ctx, pal.accent);

    if (this.focused && this.trail.length) this.drawCursor(ctx, pal.accent);
  };

  Fidget.prototype.drawCursor = function (ctx, accent) {
    var b = this.cellRect(this.cursor.c, this.cursor.r, 0);
    ctx.save();
    ctx.lineWidth = 2;
    ctx.strokeStyle = rgba(accent, 0.9);
    roundRect(ctx, b.x + 1, b.y + 1, b.w - 2, b.h - 2, RADIUS);
    ctx.stroke();
    ctx.restore();
  };

  /* cells: [{c,r}], mesh/data: цвета, alpha: общая, shift: усадка */
  Fidget.prototype.drawTrail = function (ctx, cells, mesh, data, alpha, shift) {
    var n = cells.length;
    if (!n) return;
    var i, cell, t;

    /* Трасса под ячейками: тонкая линия через центры. */
    if (n > 1 && alpha > 0.2) {
      ctx.save();
      ctx.lineWidth = 3;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      for (i = 0; i < n - 1; i++) {
        var a = cells[i], z = cells[i + 1];
        ctx.strokeStyle = mix(mesh, data, n > 1 ? i / (n - 1) : 0) + (0.38 * alpha) + ")";
        ctx.beginPath();
        ctx.moveTo(a.c * CELL + CELL / 2, a.r * CELL + CELL / 2);
        ctx.lineTo(z.c * CELL + CELL / 2, z.r * CELL + CELL / 2);
        ctx.stroke();
      }
      ctx.restore();
    }

    for (i = 0; i < n; i++) {
      cell = cells[i];
      t = n > 1 ? i / (n - 1) : 0;
      var b = this.cellRect(cell.c, cell.r, shift || 0);
      if (b.w <= 1 || b.h <= 1) continue;
      var col = mix(mesh, data, t);
      ctx.save();
      roundRect(ctx, b.x, b.y, b.w, b.h, RADIUS - (shift || 0) * 0.12);
      ctx.fillStyle = col + (0.92 * alpha) + ")";
      ctx.fill();
      ctx.lineWidth = 1;
      ctx.strokeStyle = col + (0.55 * alpha) + ")";
      ctx.stroke();
      ctx.restore();
    }
  };

  /* Перекат: ячейки гаснут по одной от конца к началу, остаток испаряется. */
  Fidget.prototype.drawRoll = function (ctx) {
    var roll = this.roll;
    var cells = roll.cells;
    var n = cells.length;
    var el = this.now() - roll.start;
    if (n === 0) return;

    var S = ROLL_MS / n;
    var evapT = el <= ROLL_MS ? 1 : Math.max(0, 1 - (el - ROLL_MS) / EVAP_MS);
    if (evapT <= 0) return;

    /* Рисуем в обратном порядке (последняя ячейка — первой), чтобы
       первая оставалась поверх и гасла последней. */
    for (var k = 0; k < n; k++) {
      var i = n - 1 - k;                    /* индекс ячейки в линии */
      var offset = k * S * 0.92;
      var span = Math.max(48, Math.min(S * 1.35, ROLL_MS - offset));
      var t = (el - offset) / span;
      var tt = t < 0 ? 0 : t > 1 ? 1 : t;
      /* Хвост гаснет в своём слоте; первая ячейка держится до конца
         переката и затем испаряется множителем evapT. */
      var a, shrinkT;
      if (i === 0) {
        a = evapT;
        shrinkT = 1 - evapT;
      } else {
        a = 1 - tt;
        shrinkT = tt;
      }
      if (a <= 0.01) continue;
      var cell = cells[i];
      var col = mix(roll.mesh, roll.data, n > 1 ? i / (n - 1) : 0);
      var shrink = (CELL / 2 - INSET - 2) * shrinkT * 0.55;

      var b = this.cellRect(cell.c, cell.r, shrink);
      ctx.save();
      roundRect(ctx, b.x, b.y, b.w, b.h, Math.max(1, RADIUS - shrinkT * 2));
      ctx.fillStyle = col + (0.92 * a) + ")";
      ctx.fill();
      ctx.lineWidth = 1;
      ctx.strokeStyle = col + (0.55 * a) + ")";
      ctx.stroke();
      ctx.restore();
    }
  };

  Fidget.prototype.state = function () {
    var n = this.roll ? this.roll.cells.length : this.trail.length;
    return {
      cols: COLS,
      rows: ROWS,
      cells: COLS * ROWS,
      cell: CELL,
      width: W,
      height: H,
      dpr: this.dpr,
      lit: n,
      trail: (this.roll ? this.roll.cells : this.trail).map(function (p) {
        return [p.c, p.r];
      }),
      phase: this.phase,
      pressed: this.pressed,
      reduced: reducedNow(),
      colors: {
        mesh: rgba(this.pal.mesh, 1),
        data: rgba(this.pal.data, 1)
      }
    };
  };

  /* ------------------------------------------------------------------ */
  /* Регистрация                                                         */
  /* ------------------------------------------------------------------ */
  function init(canvas) {
    if (!canvas || canvas.__fidgetKicad) return canvas && canvas.__fidgetKicad;
    if (!canvas.getContext) return null;
    var inst = new Fidget(canvas);
    canvas.__fidgetKicad = inst;
    instances.push(inst);
    // Первый кадр синхронно: в скрытой вкладке requestAnimationFrame не тикает,
    // и без этого холст остаётся пустой рамкой до переключения вкладки.
    try { inst.draw(); } catch (e) {}
    return inst;
  }

  function scan() {
    var list = document.querySelectorAll(".fidget-kicad canvas");
    for (var i = 0; i < list.length; i++) init(list[i]);
  }

  function state(idx) {
    var inst = instances[idx || 0];
    if (!inst) {
      return {
        cols: COLS, rows: ROWS, cells: COLS * ROWS, cell: CELL,
        width: W, height: H, dpr: 1, lit: 0, trail: [],
        phase: "idle", pressed: false, reduced: reducedNow(),
        colors: { mesh: FALLBACK_MESH, data: FALLBACK_DATA }
      };
    }
    return inst.state();
  }

  NS.kicad = { __built: true, init: init, scan: scan, state: state };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", scan, false);
  } else {
    scan();
  }

  try {
    var pending = false;
    var mo = new MutationObserver(function () {
      if (pending) return;
      pending = true;
      requestAnimationFrame(function () { pending = false; scan(); });
    });
    mo.observe(document.documentElement, { childList: true, subtree: true });
  } catch (e) {}
})();
