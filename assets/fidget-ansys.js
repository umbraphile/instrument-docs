/* Атлас: безделушка ANSYS — аквариум с рыбками.
   Широкий холст (HTML 384x96, CSS растягивает до 560x52).
   Логическая система координат подстраивается под соотношение сторон:
   высота всегда 48 единиц, ширина = 48 * (w/h), поэтому рыбок не плющит.

   Механика: клик поднимает agitation (затухание 0,12/с) — рыбки бесятся;
   каждые 3 клика при agitation > 0.5 дают трещину (всего 3), ещё 2 клика —
   взрыв: стекло осколками, вода уходит, рыбки водопадом за нижний край,
   2 с сухого аквариума, затем новый с заливкой воды за 700 мс.

   API: window.ATLAS_FIDGETS.ansys = { init(canvas), state(), scare(x,y), burst() }.
   Без библиотек, работает по file://. */
(function () {
  "use strict";

  var NS = (window.ATLAS_FIDGETS = window.ATLAS_FIDGETS || {});
  if (NS.ansys && NS.ansys.__built) return;

  /* --- константы механики ------------------------------------------- */
  var AH = 48;                 /* логическая высота аквариума */
  var AG_DECAY = 0.12;         /* затухание азарта, ед/с */
  var AG_CLICK = 0.13;         /* прибавка за клик */
  var NEED_CRACK = 3;          /* кликов на трещину */
  var NEED_BURST = 2;          /* кликов после третьей трещины */
  var BURST_TIME = 1.3;        /* с: стекло/водопад до сухого */
  var DRAIN_TIME = 0.55;       /* с: вода уходит */
  var DRY_TIME = 2.0;          /* с: пустой аквариум */
  var REFILL_TIME = 0.7;       /* с: заливка воды */
  var GRAV = 170;              /* ускорение падения: водопад читается ~1 с, а не 0.3 */
  var FRAME_MS = 1000 / 30;    /* потолок цикла: не чаще 30 кадров в секунду */

  var COLORS = [
    "#ff7b72", "#ffd166", "#7ee787", "#79c0ff", "#d2a8ff", "#56d4dd",
    "#ffa657", "#f78fb3", "#9ae6b4", "#e2c08d", "#8fd3ff", "#ffb4a2",
    "#c0a9ff", "#7ee0c8", "#ffcf70", "#f4a3c8"
  ];

  var instances = [];
  var mq = null;
  try {
    mq = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
  } catch (e) { mq = null; }

  function reducedNow() {
    return !!(mq && mq.matches);
  }

  /* --- общий тормоз: вкладка скрыта, reduce или data-paused="1" ------- */
  function pageHidden() {
    return document.hidden === true || document.visibilityState === "hidden";
  }

  /* data-paused="1" ставит пауза фиджетов из app.js: канвас ушёл из вида. */
  function canvasPaused(c) {
    var d = c && c.dataset;
    return !!(d && d.paused === "1");
  }

  function perfNow() {
    return (window.performance && performance.now) ? performance.now() : Date.now();
  }

  /* Смена видимости вкладки и настройки reduce — одна подписка на файл,
     она будит или усыпляет цикл каждого экземпляра. */
  var docHooks = [];
  function hookDoc(fn) {
    docHooks.push(fn);
    if (docHooks.length > 1) return;
    var fire = function () {
      for (var i = 0; i < docHooks.length; i++) {
        try { docHooks[i](); } catch (e) {}
      }
    };
    document.addEventListener("visibilitychange", fire, false);
    if (mq) {
      if (mq.addEventListener) mq.addEventListener("change", fire);
      else if (mq.addListener) mq.addListener(fire);
    }
  }

  function clamp(v, a, b) { return v < a ? a : (v > b ? b : v); }

  function shade(hex, k) {
    var n = parseInt(hex.slice(1), 16);
    var r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
    r = clamp(Math.round(r + 255 * k), 0, 255);
    g = clamp(Math.round(g + 255 * k), 0, 255);
    b = clamp(Math.round(b + 255 * k), 0, 255);
    return "rgb(" + r + "," + g + "," + b + ")";
  }

  function easeOut(x) { return 1 - Math.pow(1 - clamp(x, 0, 1), 3); }

  /* Число рыбок по ширине холста: clamp(6, width/40, 16). */
  function fishCount(w) {
    return Math.round(clamp(w / 40, 6, 16));
  }

  /* ------------------------------------------------------------------ */
  /* Рыбка                                                              */
  /* ------------------------------------------------------------------ */
  function Fish(o) {
    this.color = o.color;
    this.tail = shade(o.color, -0.35);
    this.p = o.p;
    this.scale = o.scale || 1;
    this.hx = o.hx;          /* дом: доля ширины */
    this.hy = o.hy;          /* дом: доля высоты */
    this.f = o.f;            /* частота базовых колебаний */
    this.ax = o.ax;          /* амплитуда по X, доля ширины */
    this.ay = o.ay;          /* амплитуда по Y, доля высоты */
    this.spd = o.spd;

    this.x = 0; this.y = 0;
    this.vx = 0; this.vy = 0;
    this.tx = 0; this.ty = 0;
    this.angle = 0;
    this.spin = 0;           /* yaw: 0 — анфас, ±π/2 — в профиль, ±π — разворот */
    this.yawGoal = 0;
    this.yawPhase = 0;       /* 0 покой, 1 разворот к цели, 2 возврат к 0 */
    this.yawDir = 1;
    this.ph = o.p;
    this.wag = o.p;
    this.mode = "enter";     /* enter | swim | fall | gone */
    this.next = 0;
    this.dir = Math.random() < 0.5 ? -1 : 1;
    this.boost = 1;
  }

  Fish.prototype.dart = function (px, py, ag) {
    var d = Math.sqrt((this.x - px) * (this.x - px) + (this.y - py) * (this.y - py));
    var a = d < 1 ? Math.random() * Math.PI * 2
      : Math.atan2(this.y - py, this.x - px) + (Math.random() - 0.5) * 1.0;
    var sp = 55 + 70 * ag;
    this.vx = Math.cos(a) * sp;
    this.vy = Math.sin(a) * sp;
  };

  Fish.prototype.fall = function (dt, H) {
    this.vy += GRAV * dt;
    this.vx *= (1 - Math.min(0.5, 1.1 * dt));
    this.x += this.vx * dt;
    this.y += this.vy * dt;
    this.angle += dt * 5.5 * this.dir;
    this.wag += dt * 22;
    if (this.y > H + 120) this.mode = "gone";
  };

  /* Клик по рыбке: плавный 3D-разворот. Цель ±π, затем сходящийся
     возврат к 0 — рыба не остаётся вывернутой наизнанку. */
  Fish.prototype.turn = function () {
    if (this.mode !== "swim" && this.mode !== "enter") return false;
    this.yawDir = this.yawDir > 0 ? -1 : 1;
    this.yawGoal = Math.PI * this.yawDir;
    this.yawPhase = 1;
    return true;
  };

  /* Явная скорость сходимости задана в 1/с, поэтому поведение одинаково
     при 30, 60 и 120 fps — порог сброса абсолютный, не покадровый. */
  Fish.prototype._updateYaw = function (dt) {
    if (this.yawPhase === 1) {
      this.spin += (this.yawGoal - this.spin) * Math.min(1, dt * 9);
      if (Math.abs(this.yawGoal - this.spin) < 0.02) {
        this.spin = this.yawGoal;
        this.yawPhase = 2;
      }
    } else {
      this.spin += -this.spin * Math.min(1, dt * 6);
      if (Math.abs(this.spin) < 0.01) {
        this.spin = 0;
        this.yawPhase = 0;
        this.yawGoal = 0;
      }
    }
  };

  Fish.prototype.update = function (t, dt, W, H, ag, canSwim) {
    if (this.mode === "fall") { this.fall(dt, H); return; }
    if (this.mode === "gone") return;

    var boost = 1 + 2.2 * ag;
    this.boost = boost;
    this.ph += dt * this.f * boost;
    this.wag += dt * (6 + 9 * boost);

    var tx, ty;
    if (this.mode === "enter") {
      tx = this.hx * W;
      ty = this.hy * H;
      if (Math.abs(this.x - tx) < 5 && Math.abs(this.y - ty) < 4) this.mode = "swim";
    } else if (ag > 0.35 && canSwim) {
      /* Метания: случайные цели, при сильном азарте — у стенок. */
      if (t >= this.next) {
        if (ag > 0.7) {
          this.ty = Math.random() < 0.5 ? 2 + Math.random() * 4 : H - 3 - Math.random() * 4;
          this.tx = Math.random() < 0.5 ? 2 + Math.random() * (W * 0.25)
            : W * 0.75 + Math.random() * (W * 0.25);
        } else {
          this.tx = 4 + Math.random() * (W - 8);
          this.ty = 3 + Math.random() * (H - 6);
        }
        this.next = t + (0.14 + Math.random() * 0.34) / (0.45 + ag);
      }
      tx = this.tx;
      ty = this.ty;
    } else {
      tx = this.hx * W + Math.sin(this.ph + this.p) * this.ax * W * boost;
      ty = this.hy * H + Math.sin(this.ph * 1.37 + this.p * 1.7) * this.ay * H * boost;
      this.tx = tx;
      this.ty = ty;
    }

    var S = this.spd * boost;
    var dx = tx - this.x, dy = ty - this.y;
    var d = Math.sqrt(dx * dx + dy * dy) || 1;
    /* У цели притормаживаем, иначе дёргаемся вокруг неё. */
    var sEff = Math.min(S, d * 5 + 2);
    var k = 1 - Math.exp(-dt * (3.2 + ag * 4));
    this.vx += ((dx / d) * sEff - this.vx) * k;
    this.vy += ((dy / d) * sEff - this.vy) * k;

    this.x += this.vx * dt;
    this.y += this.vy * dt;

    var m = 3.5;
    if (this.x < m) { this.x = m; this.vx = Math.abs(this.vx) * 0.55; }
    else if (this.x > W - m) { this.x = W - m; this.vx = -Math.abs(this.vx) * 0.55; }
    if (this.y < m) { this.y = m; this.vy = Math.abs(this.vy) * 0.55; }
    else if (this.y > H - m) { this.y = H - m; this.vy = -Math.abs(this.vy) * 0.55; }

    var sp = Math.sqrt(this.vx * this.vx + this.vy * this.vy);
    if (sp > 2) {
      var target = Math.atan2(this.vy, this.vx);
      var diff = target - this.angle;
      while (diff > Math.PI) diff -= Math.PI * 2;
      while (diff < -Math.PI) diff += Math.PI * 2;
      this.angle += diff * Math.min(1, dt * (7 + ag * 6));
    }

    /* Разворот по клику доступен всегда, независимо от agitation. */
    this._updateYaw(dt);
  };

  /* ------------------------------------------------------------------ */
  /* Трещины на стекле                                                   */
  /* ------------------------------------------------------------------ */
  function genCrack(W, H, which) {
    /* Якорь у края: 0 — верх слева, 1 — низ справа, 2 — верх по центру. */
    var edges = [
      [0.18, 0.03, 0.95, 0.55],
      [0.84, 0.97, -1, -0.6],
      [0.58, 0.02, 0.3, 1]
    ];
    var e = edges[which % edges.length];
    var x = e[0] * W, y = e[1] * H;
    var a = Math.atan2(e[3], e[2]);
    var step = Math.min(H * 0.09, W * 0.025);
    var n = 7;
    var pts = [x, y];
    for (var i = 0; i < n; i++) {
      a += (Math.random() - 0.5) * 0.95;
      var L = step * (0.6 + Math.random() * 0.9);
      x = clamp(x + Math.cos(a) * L, 1, W - 1);
      y = clamp(y + Math.sin(a) * L, 1, H - 1);
      pts.push(x, y);
    }
    var lines = [pts];
    for (var b = 0; b < 3; b++) {
      var k2 = 2 + Math.floor(Math.random() * (n - 3));
      var bx = pts[k2 * 2], by = pts[k2 * 2 + 1];
      var ba = a + (Math.random() - 0.5) * 2.4;
      var bp = [bx, by];
      var m = 2 + Math.floor(Math.random() * 2);
      for (var j = 0; j < m; j++) {
        ba += (Math.random() - 0.5) * 1.2;
        var bl = step * (0.45 + Math.random() * 0.75);
        bx = clamp(bx + Math.cos(ba) * bl, 1, W - 1);
        by = clamp(by + Math.sin(ba) * bl, 1, H - 1);
        bp.push(bx, by);
      }
      lines.push(bp);
    }
    return { lines: lines };
  }

  /* ------------------------------------------------------------------ */
  /* Экземпляр фиджета                                                   */
  /* ------------------------------------------------------------------ */
  function Fidget(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.reduced = reducedNow();

    this.aw = 384;
    this.ah = AH;
    this.sx = 1;
    this.sy = 1;

    this.t = 0;            /* анимационное время (стоит при reduced-motion) */
    this.last = 0;
    this.running = false;
    this.cssW = 384;
    this.cssH = 96;

    this.fish = [];
    this.phase = "alive";  /* alive | burst | dry | refill */
    this.agitation = 0;
    this.damage = 0;
    this.hits = 0;
    this.level = 1;        /* уровень воды 0..1 */
    this.cracks = [];
    this.shards = [];
    this.flash = 0;
    this.shake = 0;
    this.shakeAmp = 0;
    this.bt = 0;
    this.dryT = 0;
    this.rt = 0;
    this.burstFlag = false;
    this.clicks = 0;
    this.scares = 0;

    this._frame = this._frame.bind(this);
    this.ready = false;
    this._resize();
    this._spawn(fishCount(this.cssW), true);
    this.ready = true;
    this._label();
    this._bind();
    this._resize();
    this._draw();
    this.running = true;
    this.rafId = 0;
    this.timerId = 0;
    this.lastDraw = 0;
    this._watch();
    this._wake();
  }

  /* --- рыбы --------------------------------------------------------- */
  Fidget.prototype._makeFish = function (i, n, atHome) {
    var row = i % 3;
    var hx = 0.05 + 0.9 * ((i + 0.5) / n) + (Math.random() - 0.5) * 0.035;
    var hy = [0.3, 0.5, 0.7][row] + (Math.random() - 0.5) * 0.1;
    var f = new Fish({
      color: COLORS[i % COLORS.length],
      p: Math.random() * Math.PI * 2,
      f: 0.55 + Math.random() * 0.55,
      ax: 0.022 + Math.random() * 0.02,
      ay: 0.05 + Math.random() * 0.06,
      spd: 13 + Math.random() * 7,
      scale: 0.78 + Math.random() * 0.35,
      hx: clamp(hx, 0.05, 0.95),
      hy: clamp(hy, 0.14, 0.86)
    });
    if (atHome) {
      f.x = clamp(f.hx * this.aw, 4, Math.max(5, this.aw - 4));
      f.y = clamp(f.hy * this.ah, 4, this.ah - 4);
      f.mode = "swim";
    } else {
      /* Заплывают снизу при заливке. */
      f.x = this.aw * (0.06 + Math.random() * 0.88);
      f.y = this.ah + 4 + Math.random() * 12;
      f.mode = "enter";
      f.vy = -30;
      f.angle = -Math.PI / 2;
    }
    return f;
  };

  Fidget.prototype._spawn = function (n, atHome) {
    this.fish = [];
    for (var i = 0; i < n; i++) this.fish.push(this._makeFish(i, n, atHome));
  };

  /* Холст сузился/расширился — приводим число рыб к clamp(6, w/40, 16). */
  Fidget.prototype._fitCount = function (n) {
    if (n === this.fish.length) return;
    while (this.fish.length > n) this.fish.pop();
    var i = this.fish.length;
    while (this.fish.length < n) {
      this.fish.push(this._makeFish(i++, n, true));
    }
  };

  /* --- подпись для скринридера -------------------------------------- */
  Fidget.prototype._label = function () {
    var text = "Аквариум ANSYS: " + this.clicks + " кликов, трещин " + this.damage +
      ". Щёлкайте чаще — стекло треснет.";
    try {
      this.canvas.setAttribute("title", text);
      this.canvas.setAttribute("aria-label", text);
      this.canvas.setAttribute("role", "img");
      if (!this.canvas.hasAttribute("tabindex")) this.canvas.setAttribute("tabindex", "0");
      var box = this.canvas.closest ? this.canvas.closest(".fidget-ansys") : null;
      if (box) box.setAttribute("title", text);
    } catch (e) {}
  };

  Fidget.prototype._bind = function () {
    var self = this;
    this.canvas.addEventListener("pointerdown", function (ev) {
      var pt = self._point(ev);
      if (pt) self._tap(pt.x, pt.y);
      self._nudge();
      if (ev.cancelable) ev.preventDefault();
    }, false);
    this.canvas.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter" || ev.key === " " || ev.key === "Spacebar") {
        ev.preventDefault();
        self._tap(self.aw / 2, self.ah / 2);
        self._nudge();
      }
    }, false);
    this.canvas.style.touchAction = "none";
  };

  Fidget.prototype._point = function (ev) {
    var r = this.canvas.getBoundingClientRect();
    if (!r.width || !r.height) return null;
    return {
      x: (ev.clientX - r.left) * (this.aw / r.width),
      y: (ev.clientY - r.top) * (this.ah / r.height)
    };
  };

  /* --- клик --------------------------------------------------------- */
  Fidget.prototype._tap = function (px, py) {
    if (this.phase === "dry") {
      /* «аквариум пуст — кликните»: клик сокращает паузу. */
      this.dryT = Math.max(this.dryT, DRY_TIME - 0.25);
      return 0;
    }
    if (this.phase !== "alive") return 0;

    this.clicks++;
    this.agitation = Math.min(1, this.agitation + AG_CLICK);

    var hit = 0;
    var R = this.ah * 0.55;
    /* Ближайшая рыбка под курсором разворачивается; радиус попадания —
       по её телу, а не по всему аквариуму. */
    var turnIdx = -1, turnD = 1e9;
    for (var i = 0; i < this.fish.length; i++) {
      var f = this.fish[i];
      if (f.mode !== "swim" && f.mode !== "enter") continue;
      var d = Math.sqrt((f.x - px) * (f.x - px) + (f.y - py) * (f.y - py));
      var hr = Math.max(8, 9.5 * f.scale);
      if (d <= hr && d < turnD) { turnD = d; turnIdx = i; }
      if (d <= R) {
        f.dart(px, py, this.agitation);
        hit++;
      }
    }
    if (turnIdx >= 0) {
      this.fish[turnIdx].turn();
      this.turns = (this.turns || 0) + 1;
    }
    if (hit) this.scares++;

    this._damage();
    this._label();
    return hit;
  };

  Fidget.prototype._damage = function () {
    if (this.phase !== "alive") return;
    if (this.damage < 3) {
      /* До порога азарта клики копятся, но не больше, чем нужно на трещину:
         иначе первая же серия выбивает сразу три. */
      if (this.agitation > 0.5) this.hits++;
      else this.hits = Math.min(this.hits + 1, NEED_CRACK);
      if (this.hits >= NEED_CRACK && this.agitation > 0.5) {
        this.hits -= NEED_CRACK;
        this.damage++;
        this.cracks.push(genCrack(this.aw, this.ah, this.damage - 1));
        this.flash = 0.18;
        if (!this.reduced) { this.shake = 0.12; this.shakeAmp = 1.7; }
        if (this.damage === 3) this.hits = 0;
      }
    } else {
      /* damage = 3: ещё два клика — и стекло не выдержит. */
      this.hits++;
      if (this.hits >= NEED_BURST) {
        this.hits = 0;
        this._burst();
      }
    }
  };

  /* --- взрыв -------------------------------------------------------- */
  Fidget.prototype._burst = function () {
    if (this.phase === "burst") return;
    this.damage = 3;
    this.hits = 0;
    this.phase = "burst";
    this.burstFlag = true;
    this.bt = 0;
    this.flash = 0.2;
    this.shake = 0.16;
    this.shakeAmp = 2;
    this.cracks = [];

    /* Осколки стекла: 10–14 треугольников. */
    this.shards = [];
    var n = 10 + Math.floor(Math.random() * 5);
    var W = this.aw, H = this.ah;
    for (var i = 0; i < n; i++) {
      var cx = Math.random() * W;
      var cy = Math.random() * H;
      var r = 3 + Math.random() * 7;
      var a0 = Math.random() * Math.PI * 2;
      var pts = [];
      for (var k = 0; k < 3; k++) {
        var a = a0 + (k * 2 * Math.PI) / 3 + (Math.random() - 0.5) * 0.7;
        var rr = r * (0.6 + Math.random() * 0.8);
        pts.push(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr);
      }
      var out = (cx - W / 2) / W;
      this.shards.push({
        x: cx, y: cy, pts: pts,
        vx: out * 95 + (Math.random() - 0.5) * 40,
        vy: -35 + Math.random() * 75,
        rot: 0,
        vr: (Math.random() - 0.5) * 7
      });
    }

    for (var j = 0; j < this.fish.length; j++) {
      var f = this.fish[j];
      if (f.mode === "gone") continue;
      f.mode = "fall";
      f.vy = 8 + Math.random() * 45;
      f.vx = (f.x - W / 2) * 0.5 + (Math.random() - 0.5) * 25;
      f.dir = Math.random() < 0.5 ? -1 : 1;
      f.spin = 0; f.yawPhase = 0; f.yawGoal = 0;
    }

    this._label();
    if (this.reduced) {
      /* Без анимации: сразу сухо. */
      this._toDry();
    }
  };

  Fidget.prototype._toDry = function () {
    this.phase = "dry";
    this.dryT = 0;
    this.level = 0;
    this.shards = [];
    this.fish = [];
    this.agitation = 0;
    this._cursor();
  };

  Fidget.prototype._toRefill = function () {
    this.phase = "refill";
    this.rt = 0;
    this.level = 0;
    this.damage = 0;
    this.hits = 0;
    this.cracks = [];
    this.agitation = 0;
    this._spawn(fishCount(this.cssW), false);
    this._cursor();
  };

  Fidget.prototype._toAlive = function () {
    this.phase = "alive";
    this.level = 1;
    this.damage = 0;
    this.hits = 0;
    this.cracks = [];
    this.agitation = 0;
    this.burstFlag = false;
    for (var i = 0; i < this.fish.length; i++) {
      if (this.fish[i].mode === "enter") this.fish[i].mode = "swim";
    }
    this._label();
    this._cursor();
  };

  Fidget.prototype._cursor = function () {
    try {
      this.canvas.style.cursor = this.phase === "dry" ? "pointer" : "";
    } catch (e) {}
  };

  /* --- размеры ------------------------------------------------------ */
  Fidget.prototype._resize = function () {
    var c = this.canvas;
    var r = c.getBoundingClientRect();
    var w = Math.max(96, Math.round(r.width || 384));
    var h = Math.max(20, Math.round(r.height || 96));
    var dpr = window.devicePixelRatio || 1;
    var bw = Math.round(w * dpr);
    var bh = Math.round(h * dpr);
    if (c.width !== bw || c.height !== bh) {
      c.width = bw;
      c.height = bh;
    }
    this.cssW = w;
    this.cssH = h;
    this.ah = AH;
    this.aw = AH * (w / h);
    this.sx = bw / this.aw;
    this.sy = bh / this.ah;
    if (this.ready && this.phase === "alive") this._fitCount(fishCount(w));
  };

  /* --- кадр --------------------------------------------------------- */
  /* Цикл спит, пока страница скрыта, включён reduce или на канвасе стоит
     data-paused="1"; в остальное время рисует не чаще 30 раз в секунду. */
  Fidget.prototype._allowed = function () {
    return !pageHidden() && !reducedNow() && !canvasPaused(this.canvas);
  };

  Fidget.prototype._wake = function () {
    if (!this.running || this.rafId || this.timerId) return;
    if (!this._allowed()) return;
    var self = this;
    var wait = 0;
    if (this.lastDraw) {
      wait = FRAME_MS - (perfNow() - this.lastDraw);
      if (wait < 1) wait = 0;
    }
    if (wait) {
      this.timerId = setTimeout(function () { self.timerId = 0; self._wake(); }, wait);
    } else {
      this.rafId = requestAnimationFrame(this._frame);
    }
  };

  Fidget.prototype._frame = function (now) {
    this.rafId = 0;
    if (!this.running) return;
    if (this.canvas.isConnected === false) {
      this.running = false;
      this._unwatch();
      return;
    }
    if (!this._allowed()) { this.last = 0; return; }
    var dt = this.last ? (now - this.last) / 1000 : 0;
    this.last = now;
    if (dt > 0.05) dt = 0.05;
    if (dt < 0) dt = 0;
    this.reduced = reducedNow();
    this._update(dt);
    this._draw();
    this.lastDraw = now;
    this._wake();
  };

  /* --- пробуждение -------------------------------------------------- */
  /* Размер берём из ResizeObserver, а не из getBoundingClientRect в каждом
     кадре: тот дёргал раскладку всей страницы 60 раз в секунду. */
  Fidget.prototype._watch = function () {
    var self = this;
    if (this._watched) return;
    this._watched = true;
    var kick = function () {
      self.last = 0;
      self.lastDraw = 0;
      self._wake();
    };
    this._nudgeHook = kick;
    hookDoc(kick);

    if (window.ResizeObserver) {
      try {
        this._ro = new ResizeObserver(function () {
          if (!self.running) return;
          self._resize();
          self.last = 0;
          self.lastDraw = 0;
          self._draw();
          self._wake();
        });
        this._ro.observe(this.canvas);
      } catch (e) { this._ro = null; }
    }
    if (!this._ro) {
      this._onResize = function () {
        if (!self.running) return;
        self._resize();
        self._draw();
      };
      window.addEventListener("resize", this._onResize, false);
    }
    if (window.MutationObserver) {
      try {
        this._mo = new MutationObserver(kick);
        this._mo.observe(this.canvas, { attributes: true, attributeFilter: ["data-paused"] });
      } catch (e) { this._mo = null; }
    }
  };

  Fidget.prototype._unwatch = function () {
    try { if (this._ro) this._ro.disconnect(); } catch (e) {}
    try { if (this._mo) this._mo.disconnect(); } catch (e) {}
    if (this._onResize) {
      window.removeEventListener("resize", this._onResize, false);
      this._onResize = null;
    }
  };

  /* Отклик на клик, когда цикл спит: под reduce прокручиваем сцену шагами и
     рисуем один кадр, в остальных случаях просто будим цикл. */
  Fidget.prototype._nudge = function () {
    if (pageHidden() || canvasPaused(this.canvas)) return;
    if (reducedNow()) {
      for (var i = 0; i < 6; i++) this._update(1 / 30);
      this._draw();
      return;
    }
    this.last = 0;
    this.lastDraw = 0;
    this._wake();
  };

  Fidget.prototype._update = function (dt) {
    if (!this.reduced) this.t += dt;
    if (this.flash > 0) this.flash = Math.max(0, this.flash - dt);
    if (this.shake > 0) this.shake = Math.max(0, this.shake - dt);

    if (this.phase === "alive" || this.phase === "refill") {
      this.agitation = Math.max(0, this.agitation - AG_DECAY * dt);
    }

    if (this.phase === "alive") {
      for (var i = 0; i < this.fish.length; i++) {
        this.fish[i].update(this.t, dt, this.aw, this.ah, this.agitation, true);
      }
    } else if (this.phase === "burst") {
      this.bt += dt;
      this.level = 1 - easeOut(this.bt / DRAIN_TIME);
      for (var j = 0; j < this.fish.length; j++) {
        this.fish[j].update(this.t, dt, this.aw, this.ah, 1, false);
      }
      for (var s = 0; s < this.shards.length; s++) {
        var sh = this.shards[s];
        sh.vy += 620 * dt;
        sh.x += sh.vx * dt;
        sh.y += sh.vy * dt;
        sh.rot += sh.vr * dt;
      }
      if (this.bt >= BURST_TIME) this._toDry();
    } else if (this.phase === "dry") {
      this.dryT += dt;
      if (this.dryT >= DRY_TIME) this._toRefill();
    } else if (this.phase === "refill") {
      this.rt += dt;
      this.level = easeOut(this.rt / REFILL_TIME);
      for (var k = 0; k < this.fish.length; k++) {
        this.fish[k].update(this.t, dt, this.aw, this.ah, 0, false);
      }
      if (this.rt >= REFILL_TIME) this._toAlive();
    }
  };

  /* --- рисование ---------------------------------------------------- */
  Fidget.prototype._water = function (ctx) {
    var W = this.aw, H = this.ah, lv = this.level;
    if (lv <= 0.002) return;
    var top = H * (1 - lv);          /* поверхность: вода заливается снизу */
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, top, W, H - top);
    ctx.clip();

    var g = ctx.createLinearGradient(0, top, 0, H);
    g.addColorStop(0, "#175166");
    g.addColorStop(0.55, "#0e3546");
    g.addColorStop(1, "#071c26");
    ctx.fillStyle = g;
    ctx.fillRect(0, top - 1, W, H - top + 1);

    var glow = ctx.createRadialGradient(W * 0.22, top - 6, 2, W * 0.22, top - 6, H * 1.5);
    glow.addColorStop(0, "rgba(190,240,255,0.16)");
    glow.addColorStop(1, "rgba(190,240,255,0)");
    ctx.fillStyle = glow;
    ctx.fillRect(0, top, W, H - top);

    /* Поверхность воды. */
    var sy = top;
    ctx.beginPath();
    ctx.moveTo(0, sy);
    for (var x = 0; x <= W; x += 6) {
      ctx.lineTo(x, sy + Math.sin(x * 0.05 + this.t * 1.6) * 0.7);
    }
    ctx.strokeStyle = "rgba(205,245,255,0.8)";
    ctx.lineWidth = 1.1;
    ctx.stroke();

    /* Светлая полоса под поверхностью — чтобы уровень читался при заливке. */
    var sg = ctx.createLinearGradient(0, sy, 0, sy + 3.2);
    sg.addColorStop(0, "rgba(205,245,255,0.22)");
    sg.addColorStop(1, "rgba(205,245,255,0)");
    ctx.fillStyle = sg;
    ctx.fillRect(0, sy, W, 3.2);
    ctx.restore();
  };

  Fidget.prototype._bubbles = function (ctx) {
    if (this.level <= 0.05) return;
    var W = this.aw, H = this.ah, lv = this.level;
    var t = this.t;
    var top = H * (1 - lv);
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, top, W, H - top);
    ctx.clip();
    for (var i = 0; i < 4; i++) {
      var off = i * 17.3;
      var span = H * 0.95;
      var y = H - 3 - ((t * (7 + i * 2.2) + off * 3) % span);
      var x = W * (0.1 + i * 0.27) + Math.sin(t * 1.4 + off) * 2.2;
      var r = 1.1 + (i % 3) * 0.5;
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(190,240,255,0.12)";
      ctx.fill();
      ctx.strokeStyle = "rgba(190,240,255,0.5)";
      ctx.lineWidth = 0.5;
      ctx.stroke();
    }
    ctx.restore();
  };

  Fidget.prototype._sand = function (ctx) {
    var W = this.aw, H = this.ah;
    ctx.beginPath();
    ctx.moveTo(0, H);
    ctx.lineTo(0, H - 4.5);
    ctx.bezierCurveTo(W * 0.16, H - 7.2, W * 0.33, H - 3.9, W * 0.5, H - 5.4);
    ctx.bezierCurveTo(W * 0.67, H - 6.9, W * 0.84, H - 3.5, W, H - 5.0);
    ctx.lineTo(W, H);
    ctx.closePath();
    ctx.fillStyle = this.level > 0.05 ? "rgba(24,58,62,0.9)" : "rgba(46,44,38,0.95)";
    ctx.fill();
    ctx.strokeStyle = "rgba(140,220,210,0.18)";
    ctx.lineWidth = 0.5;
    ctx.stroke();

    /* Водоросли — только когда есть вода. */
    if (this.level > 0.25) {
      ctx.strokeStyle = "rgba(90,200,150,0.5)";
      ctx.lineCap = "round";
      var t = this.t;
      for (var i = 0; i < 4; i++) {
        var bx = i === 3 ? W * 0.93 : W * (0.045 + i * 0.032);
        ctx.lineWidth = 1.05;
        ctx.beginPath();
        ctx.moveTo(bx, H - 4);
        for (var k = 1; k <= 5; k++) {
          var yy = H - 4 - k * 3.1;
          var xx = bx + Math.sin(t * 1.2 + i + k * 0.7) * (0.5 + k * 0.35) * (this.reduced ? 0.2 : 1);
          ctx.lineTo(xx, yy);
        }
        ctx.stroke();
      }
    }
  };

  Fidget.prototype._dryBits = function (ctx) {
    var W = this.aw, H = this.ah;
    /* Пыль и камешки на сухом дне. */
    ctx.fillStyle = "rgba(120,130,125,0.35)";
    for (var i = 0; i < 7; i++) {
      ctx.beginPath();
      ctx.arc(W * (0.1 + ((i * 0.13) % 0.85)), H - 4.4 - (i % 3) * 0.5,
        0.6 + (i % 3) * 0.25, 0, Math.PI * 2);
      ctx.fill();
    }
    /* Пара пузырей. */
    var t = this.reduced ? 0 : this.t;
    for (var b = 0; b < 2; b++) {
      var yy = H - 5 - ((t * 5 + b * 9) % (H * 0.45));
      var xx = W * (0.33 + b * 0.3) + Math.sin(t * 1.1 + b) * 1.4;
      ctx.beginPath();
      ctx.arc(xx, yy, 1.5, 0, Math.PI * 2);
      ctx.strokeStyle = "rgba(190,240,255,0.35)";
      ctx.lineWidth = 0.5;
      ctx.stroke();
    }
    /* Надпись. */
    ctx.font = "500 6px ui-sans-serif, system-ui, 'Segoe UI', sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillStyle = "rgba(200,226,236,0.55)";
    ctx.fillText("аквариум пуст — кликните", W / 2, H * 0.46);
  };

  Fidget.prototype._drawFish = function (ctx, f) {
    var boost = f.boost || 1;
    var wag = this.reduced ? 0 : Math.sin(f.wag) * 0.5;
    ctx.save();
    ctx.translate(f.x, f.y);
    var left = Math.cos(f.angle) < 0;
    ctx.rotate(left ? f.angle + Math.PI : f.angle);
    /* 3D-разворот: длина тела L·|cos yaw|, высота постоянна. За π/2
       профиль зеркалится, силуэт подкашивается, глаз уходит в сторону. */
    var yaw = f.mode === "fall" ? 0 : f.spin;
    var cyaw = Math.cos(yaw), syaw = Math.sin(yaw);
    var sxBody = Math.abs(cyaw);
    if (sxBody < 0.06) sxBody = 0.06;
    ctx.scale(f.scale * sxBody, f.scale);
    if (cyaw < 0) ctx.scale(-1, 1);
    ctx.transform(1, 0, 0.18 * syaw, 1, 0, 0);
    if (left) ctx.scale(1, -1);

    /* Хвост. */
    ctx.beginPath();
    ctx.moveTo(-3.9, 0);
    ctx.lineTo(-9.2, -3.2 + wag * 2.2);
    ctx.lineTo(-9.2, 3.2 + wag * 2.2);
    ctx.closePath();
    ctx.fillStyle = f.tail;
    ctx.fill();

    /* Тело. */
    ctx.beginPath();
    ctx.ellipse(0, 0, 5.4, 3.0, 0, 0, Math.PI * 2);
    ctx.fillStyle = f.color;
    ctx.fill();
    ctx.strokeStyle = "rgba(4,16,22,0.35)";
    ctx.lineWidth = 0.5;
    ctx.stroke();

    /* Блик. */
    ctx.beginPath();
    ctx.ellipse(-0.4, -1.0, 3.3, 1.0, -0.12, 0, Math.PI * 2);
    ctx.fillStyle = "rgba(255,255,255,0.2)";
    ctx.fill();

    /* Глаз (при кувырке зрачок гуляет — «безумие»; при развороте
       смещается к ближней стороне). */
    var ez = boost > 1.4 ? Math.sin(f.wag * 1.7) * 0.5 : 0;
    var ex = 2.6 + 0.9 * syaw;
    ctx.beginPath();
    ctx.arc(ex, -0.9, 1.2, 0, Math.PI * 2);
    ctx.fillStyle = "#f7fbff";
    ctx.fill();
    ctx.beginPath();
    ctx.arc(ex + 0.3 + ez + 0.4 * syaw, -0.9, 0.6, 0, Math.PI * 2);
    ctx.fillStyle = "#08141c";
    ctx.fill();

    ctx.restore();
  };

  Fidget.prototype._drawCracks = function (ctx) {
    if (!this.cracks.length) return;
    ctx.save();
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    for (var c = 0; c < this.cracks.length; c++) {
      var lines = this.cracks[c].lines;
      for (var li = 0; li < lines.length; li++) {
        var p = lines[li];
        if (p.length < 4) continue;
        ctx.beginPath();
        ctx.moveTo(p[0], p[1]);
        for (var i = 2; i < p.length; i += 2) ctx.lineTo(p[i], p[i + 1]);
        ctx.strokeStyle = "rgba(180,230,255,0.16)";
        ctx.lineWidth = 2.6;
        ctx.stroke();
        ctx.strokeStyle = "rgba(245,252,255,0.72)";
        ctx.lineWidth = 0.75;
        ctx.stroke();
      }
    }
    ctx.restore();
  };

  Fidget.prototype._drawShards = function (ctx) {
    if (!this.shards.length) return;
    ctx.save();
    for (var i = 0; i < this.shards.length; i++) {
      var s = this.shards[i];
      ctx.save();
      ctx.translate(s.x, s.y);
      ctx.rotate(s.rot);
      ctx.beginPath();
      ctx.moveTo(s.pts[0] - s.x, s.pts[1] - s.y);
      ctx.lineTo(s.pts[2] - s.x, s.pts[3] - s.y);
      ctx.lineTo(s.pts[4] - s.x, s.pts[5] - s.y);
      ctx.closePath();
      ctx.fillStyle = "rgba(190,235,255,0.13)";
      ctx.fill();
      ctx.strokeStyle = "rgba(245,252,255,0.55)";
      ctx.lineWidth = 0.6;
      ctx.stroke();
      ctx.restore();
    }
    ctx.restore();
  };

  Fidget.prototype._draw = function () {
    var ctx = this.ctx;
    var W = this.aw, H = this.ah;

    var ox = 0, oy = 0;
    if (this.shake > 0 && !this.reduced) {
      ox = (Math.random() * 2 - 1) * this.shakeAmp;
      oy = (Math.random() * 2 - 1) * this.shakeAmp * 0.6;
    }
    ctx.setTransform(this.sx, 0, 0, this.sy, ox * this.sx, oy * this.sy);

    ctx.clearRect(-ox - 4, -oy - 4, W + 8, H + 8);
    /* Пустое стекло — тёмное и обесцвеченное, чтобы уровень воды читался. */
    var bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, "#0b1218");
    bg.addColorStop(1, "#05090c");
    ctx.fillStyle = bg;
    ctx.fillRect(-ox - 4, -oy - 4, W + 8, H + 8);

    this._water(ctx);
    this._bubbles(ctx);
    this._sand(ctx);

    if (this.phase === "dry") this._dryBits(ctx);

    for (var i = 0; i < this.fish.length; i++) {
      var f = this.fish[i];
      if (f.mode === "gone") continue;
      this._drawFish(ctx, f);
    }

    this._drawCracks(ctx);
    this._drawShards(ctx);

    /* Стекло: рамка + блик. */
    ctx.strokeStyle = "rgba(190,240,255,0.10)";
    ctx.lineWidth = 0.8;
    ctx.strokeRect(0.5, 0.5, W - 1, H - 1);
    if (this.phase !== "dry") {
      var gl = ctx.createLinearGradient(0, 0, W * 0.35, H);
      gl.addColorStop(0, "rgba(220,250,255,0.07)");
      gl.addColorStop(0.5, "rgba(220,250,255,0)");
      gl.addColorStop(1, "rgba(220,250,255,0.03)");
      ctx.fillStyle = gl;
      ctx.fillRect(0, 0, W, H);
    }

    if (this.flash > 0) {
      ctx.fillStyle = "rgba(235,250,255," + Math.min(0.85, this.flash * 2.2) + ")";
      ctx.fillRect(0, 0, W, H);
    }
  };

  /* ------------------------------------------------------------------ */
  /* Состояние и API                                                     */
  /* ------------------------------------------------------------------ */
  Fidget.prototype.state = function () {
    var out = [];
    for (var i = 0; i < this.fish.length; i++) {
      var f = this.fish[i];
      if (f.mode === "gone") continue;
      out.push({
        x: Math.round(f.x * 100) / 100,
        y: Math.round(f.y * 100) / 100,
        vx: Math.round(f.vx * 100) / 100,
        vy: Math.round(f.vy * 100) / 100,
        tx: Math.round(f.tx * 100) / 100,
        ty: Math.round(f.ty * 100) / 100,
        angle: Math.round(f.angle * 1000) / 1000,
        yaw: Math.round(f.spin * 1000) / 1000,
        spin: Math.round(f.spin * 1000) / 1000,
        yawPhase: f.yawPhase,
        bodyScaleX: Math.round(Math.max(0.06, Math.abs(Math.cos(f.spin))) * 1000) / 1000,
        color: f.color,
        mode: f.mode,
        belowFloor: f.y > this.ah,
        fleeing: f.mode !== "swim"
      });
    }
    return {
      fish: out,
      count: this.fish.length,
      agitation: Math.round(this.agitation * 1000) / 1000,
      damage: this.damage,
      phase: this.phase,
      burst: this.burstFlag,
      clicks: this.clicks,
      scares: this.scares,
      turns: this.turns || 0,
      reduced: this.reduced,
      level: Math.round(this.level * 1000) / 1000,
      shards: this.shards.length,
      width: Math.round(this.aw * 10) / 10,
      height: this.ah,
      cssWidth: this.cssW,
      cssHeight: this.cssH
    };
  };

  Fidget.prototype.scare = function (px, py) { return this._tap(px, py); };

  Fidget.prototype.burst = function () {
    if (this.phase === "alive") {
      this._burst();
      return true;
    }
    if (this.phase === "refill") {
      this.level = 1;
      this._toAlive();
      this._burst();
      return true;
    }
    if (this.phase === "dry") {
      this._toRefill();
      this.level = 1;
      this._toAlive();
      this._burst();
      return true;
    }
    return this.phase === "burst";
  };

  function init(canvas) {
    if (!canvas || canvas.__fidgetAnsys) return canvas && canvas.__fidgetAnsys;
    if (!canvas.getContext) return null;
    var inst = new Fidget(canvas);
    canvas.__fidgetAnsys = inst;
    instances.push(inst);
    try { inst._resize(); inst._draw(); } catch (e) {}
    return inst;
  }

  function scan() {
    var list = document.querySelectorAll(".fidget-ansys canvas");
    for (var i = 0; i < list.length; i++) init(list[i]);
  }

  function emptyState() {
    return {
      fish: [], count: 0, agitation: 0, damage: 0, phase: "alive", burst: false,
      clicks: 0, scares: 0, reduced: reducedNow(), level: 0,
      shards: 0, width: 384, height: AH, cssWidth: 384, cssHeight: 96
    };
  }

  function state(idx) {
    var inst = instances[idx || 0];
    if (!inst) return emptyState();
    return inst.state();
  }

  function scare(x, y, idx) {
    var inst = instances[idx || 0];
    if (!inst) return 0;
    return inst.scare(
      typeof x === "number" ? x : inst.aw / 2,
      typeof y === "number" ? y : inst.ah / 2
    );
  }

  function burst(idx) {
    var inst = instances[idx || 0];
    if (!inst) return false;
    return inst.burst();
  }

  NS.ansys = {
    __built: true,
    init: init,
    scan: scan,
    state: state,
    scare: scare,
    burst: burst,
    instances: instances
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", scan, false);
  } else {
    scan();
  }

  /* Холсты, добавленные позже (шапка собирается скриптом). */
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
