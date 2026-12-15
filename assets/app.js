/* Атлас: поиск, тема, звук, якоря смысла, схемы, перетаскивание карточек. */
(function () {
  "use strict";

  var doc = document;
  var root = doc.documentElement;
  var BASE = (doc.body && doc.body.getAttribute("data-base")) || "";

  var REDUCED = false;
  try {
    REDUCED = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  } catch (e) { REDUCED = false; }

  function on(el, type, fn, opts) {
    try { if (el) el.addEventListener(type, fn, opts || false); } catch (e) {}
  }

  /* ------------------------------------------------------------------ */
  /* 0. Стили эффектов (app.css правит другой агент, здесь только своё) */
  /* ------------------------------------------------------------------ */
  var FX_CSS = [
    ":root{--fx-stress:#ff7b72;--fx-temp:#ffa657;--fx-current:#79c0ff;--fx-mesh:#7ee787;--fx-flow:#56d4dd;--fx-data:#d2a8ff}",
    '[data-theme="light"]{--fx-stress:#b42318;--fx-temp:#b54708;--fx-current:#175cd3;--fx-mesh:#067647;--fx-flow:#0e7090;--fx-data:#6941c6}',
    ".fx{padding-bottom:1px;border-radius:3px;background-repeat:no-repeat;background-position:0 100%;background-size:100% 2px;cursor:help;transition:background-size .2s ease}",
    ".fx:hover,.fx:focus-visible{background-size:100% 100%;border-radius:3px;background-image:linear-gradient(color-mix(in srgb,var(--fx-c,currentColor) 20%,transparent),color-mix(in srgb,var(--fx-c,currentColor) 20%,transparent));box-shadow:inset 0 -2px 0 color-mix(in srgb,var(--fx-c,currentColor) 72%,transparent)}",
    "@media (prefers-reduced-motion:reduce){.fx{transition:none}.fx:hover,.fx:focus-visible{transition:none}}",
    ".fx-stress{background-image:linear-gradient(90deg,var(--fx-stress),#ffb71b)}",
    ".fx-temp{background-image:linear-gradient(90deg,var(--fx-temp),#ffd166)}",
    ".fx-current{background-image:linear-gradient(90deg,var(--fx-current),#58a6ff)}",
    ".fx-mesh{background-image:linear-gradient(90deg,var(--fx-mesh),#3fb950)}",
    ".fx-flow{background-image:linear-gradient(90deg,var(--fx-flow),#39c5cf)}",
    ".fx-data{background-image:linear-gradient(90deg,var(--fx-data),#a371f7)}",
    "#theme-toggle{position:relative;display:inline-flex;align-items:center;justify-content:center;overflow:hidden}",
    "#theme-toggle svg{position:absolute;top:50%;left:50%;width:16px;height:16px;margin:-8px 0 0 -8px;transition:transform .26s cubic-bezier(.3,.8,.3,1),opacity .22s ease}",
    "#theme-toggle .t-sun{opacity:1;transform:rotate(0deg) scale(1)}",
    "#theme-toggle .t-moon{opacity:0;transform:rotate(-70deg) scale(.35)}",
    '[data-theme="light"] #theme-toggle .t-sun{opacity:0;transform:rotate(70deg) scale(.35)}',
    '[data-theme="light"] #theme-toggle .t-moon{opacity:1;transform:rotate(0deg) scale(1)}',
    "html.theme-morph #theme-toggle{box-shadow:0 0 0 2px var(--accent-soft)}",
    "html.theme-morph .brand-mark{animation:atlas-morph .26s ease both}",
    "@keyframes atlas-morph{0%{transform:scale(1)}50%{transform:scale(1.08)}100%{transform:scale(1)}}",
    "h1 .letter{display:inline-block;opacity:0;transform:translateY(.35em) rotate(2deg);transition:opacity .26s ease,transform .34s cubic-bezier(.2,.8,.25,1);transition-delay:calc(var(--i,0) * 8ms)}",
    "h1 .letter.letter-sp{display:inline;white-space:normal}",
    "h1.in .letter{opacity:1;transform:none}",
    ".icon-btn.muted{opacity:.45}",
    "figure.diagram,figure.shot{cursor:zoom-in}",
    "figure.shot img{transition:filter .18s ease,transform .18s ease}",
    "figure.shot:hover img{filter:brightness(1.06)}",
    ".dg-acc{margin:-8px 0 22px;display:grid;gap:8px}",
    ".dg-item{border:1px solid var(--line);border-radius:10px;background:var(--panel);overflow:hidden;transition:border-color .2s ease}",
    ".dg-item.open{border-color:color-mix(in srgb,var(--accent) 35%,var(--line))}",
    ".dg-head{display:flex;align-items:center;gap:9px;width:100%;padding:10px 13px;background:transparent;border:0;color:var(--text);font:12.5px/1.35 var(--sans);text-align:left;cursor:pointer}",
    ".dg-head:hover{background:var(--panel-2)}",
    ".dg-head:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}",
    ".dg-chev{width:0;height:0;border-left:5px solid currentColor;border-top:4px solid transparent;border-bottom:4px solid transparent;color:var(--dim);flex:none;transition:transform .24s ease}",
    ".dg-item.open .dg-chev{transform:rotate(90deg);color:var(--accent)}",
    ".dg-ht{font-weight:600}",
    ".dg-n{margin-left:auto;font-size:11px;color:var(--dim);font-variant-numeric:tabular-nums;white-space:nowrap}",
    ".dg-panel{max-height:0;overflow:hidden;opacity:0;contain:layout paint;transition:max-height .22s cubic-bezier(.2,.8,.3,1),opacity .18s ease}",
    ".dg-item.open .dg-panel{opacity:1}",
    ".dg-body{padding:2px 14px 12px;border-top:1px solid var(--line-soft)}",
    ".dg-list{margin:9px 0 0;padding-left:20px;font-size:12.5px;line-height:1.5;color:var(--muted)}",
    ".dg-list li{margin:2px 0}",
    ".dg-list li::marker{color:var(--dim);font-size:11px}",
    ".dg-cap{margin:10px 0 0;font-size:12.5px;line-height:1.5;color:var(--muted)}",
    ".dg-note{margin:8px 0 0;font-size:12.5px;line-height:1.5;color:var(--muted)}",
    ".diagram-modal{position:fixed;inset:0;z-index:9500;display:none;background:rgba(6,9,14,.9);-webkit-backdrop-filter:blur(7px);backdrop-filter:blur(7px)}",
    ".diagram-modal.on{display:flex;flex-direction:column}",
    "html.dm-open,html.dm-open body{overflow:hidden}",
    ".diagram-modal .dm-bar{display:flex;align-items:center;gap:10px;padding:9px 14px;border-bottom:1px solid var(--line);background:var(--panel)}",
    ".diagram-modal .dm-title{flex:1;min-width:0;font-size:13px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}",
    ".diagram-modal .dm-tools{display:flex;gap:6px}",
    ".diagram-modal .dm-btn{width:32px;height:32px;border-radius:8px;border:1px solid var(--line);background:var(--panel-2);color:var(--text);font:17px/1 var(--sans);cursor:pointer}",
    ".diagram-modal .dm-btn:hover{border-color:var(--accent);color:var(--accent)}",
    ".diagram-modal .dm-stage{flex:1;min-height:0;display:grid;place-items:center;padding:22px;overflow:auto;transition:transform .28s cubic-bezier(.2,.8,.3,1)}",
    ".diagram-modal .dm-stage svg{width:auto !important;height:auto !important;max-width:min(1180px,94vw) !important;max-height:80vh;background:var(--panel);border-radius:10px}",
    ".diagram-modal .dm-stage img{display:block;width:auto;height:auto;max-width:min(1280px,94vw);max-height:78vh;background:var(--panel);border-radius:10px;transform-origin:center center;transition:transform .28s cubic-bezier(.2,.8,.3,1)}",
    ".diagram-modal.zoomed .dm-stage img{transform:scale(1.6)}",
    ".diagram-modal .dm-cap{padding:8px 14px 12px;font-size:12.5px;color:var(--muted);text-align:center}",
    ".diagram-modal.zoomed .dm-stage{transform:scale(1.55)}",
    ".card.dragging{transition:none !important;cursor:grabbing;z-index:40;box-shadow:0 16px 36px rgba(0,0,0,.42);will-change:transform}",
    ".card.snap-back{transition:transform .5s cubic-bezier(.34,1.56,.64,1) !important}",
    ".winmock{position:relative;transition:box-shadow .3s ease,border-color .3s ease}",
    ".winmock.is-located{box-shadow:0 0 0 2px var(--accent),0 0 0 7px var(--accent-soft);border-color:var(--accent)}",
    ".winmock .rb-btn{transition:opacity .12s ease,filter .12s ease}",
    ".winmock.is-located .rb-btn{transition:opacity .18s ease,filter .18s ease}",
    ".rb-btn.is-target{opacity:1 !important;background:var(--accent-soft) !important;color:var(--text) !important;outline:2px solid var(--accent);outline-offset:-2px;transition:opacity .18s ease .06s,filter .18s ease .06s;animation:atlas-target-pulse .5s ease 1}",
    ".rb-btn.is-neighbor{opacity:.32 !important;filter:grayscale(.7)}",
    ".winmock.is-located .rb-btn:not(.is-target):not(.is-neighbor){opacity:.2 !important;filter:grayscale(.85)}",
    "@keyframes atlas-target-pulse{0%,100%{box-shadow:0 0 0 0 var(--accent-soft)}50%{box-shadow:0 0 0 7px var(--accent-soft)}}",
    "html.theme-swap,html.theme-swap *:not(.theme-fade),html.theme-swap *::before,html.theme-swap *::after{transition:none !important;animation:none !important}",
    ".theme-fade{position:fixed;inset:0;z-index:9999;pointer-events:none;will-change:opacity}",
    ".fx-num{font-variant-numeric:tabular-nums}",
    "@media (prefers-reduced-motion: no-preference){.fx-num[data-to]:empty{animation-duration:.52s}}",
    "@media (prefers-reduced-motion: reduce){",
    "  h1 .letter{opacity:1 !important;transform:none !important;transition:none !important}",
    "  .card.dragging,.card.snap-back{transition:none !important}",
    "  .diagram-modal .dm-stage{transition:none}",
    "  .rb-btn.is-target{animation:none}",
    "  html.theme-morph .brand-mark{animation:none}",
    "  #theme-toggle svg{transition:none}",
    "  .theme-fade{display:none}",
    "  .fx-num[data-to]:empty{animation:none !important}",
    "  .dg-panel{transition:none !important}",
    "}",
    "@media print{",
    "  .dg-panel{max-height:none !important;overflow:visible !important;opacity:1 !important;transition:none !important}",
    "  .dg-head{cursor:default}",
    "  .dg-chev{display:none}",
    "  .dg-acc{gap:4px;margin:6px 0 14px}",
    "  .dg-item{break-inside:avoid}",
    "}"
  ].join("\n");

  function injectCss() {
    try {
      if (doc.getElementById("atlas-fx-style")) return;
      var st = doc.createElement("style");
      st.id = "atlas-fx-style";
      st.textContent = FX_CSS;
      (doc.head || root).appendChild(st);
    } catch (e) {}
  }
  injectCss();

  /* иконка вкладки: без неё браузер просит /favicon.ico и пишет 404 в консоль */
  function injectFavicon() {
    try {
      if (doc.querySelector('link[rel~="icon"]')) return;
      var l = doc.createElement("link");
      l.rel = "icon";
      l.type = "image/svg+xml";
      l.href = "data:image/svg+xml," + encodeURIComponent(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">' +
        '<rect width="32" height="32" rx="7" fill="#0d1117"/>' +
        '<path d="M16 6.5 25.5 25.5h-19z" fill="#ffb71b"/>' +
        '<circle cx="16" cy="19" r="2.6" fill="#0d1117"/></svg>');
      (doc.head || root).appendChild(l);
    } catch (e) {}
  }
  injectFavicon();

  /* ------------------------------------------------------------------ */
  /* 1. Звук на всех интерактивных элементах                             */
  /* ------------------------------------------------------------------ */
  var soundOn = true;
  try { soundOn = localStorage.getItem("atlas-sound") !== "off"; } catch (e) {}

  var actx = null;
  var TONES = {
    link: [620, 0.045, 0.085],
    side: [660, 0.05, 0.08],
    button: [520, 0.055, 0.095],
    chip: [580, 0.05, 0.085],
    card: [462, 0.062, 0.105],
    toggle: [700, 0.05, 0.09],
    send: [440, 0.06, 0.1],
    hover: [880, 0.028, 0.04]
  };

  /* Один контекст на страницу; держим в window.__atlasAudio для проверок/отладки. */
  function ensureAudio() {
    if (actx) return actx;
    try {
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      actx = new AC();
      window.__atlasAudio = actx;
    } catch (e) { actx = null; }
    return actx;
  }

  /* Прогрев: первый pointerdown (capture, once) разблокирует звук на этой странице.
     Без него после каждой навигации первый клик тихий — контекст ещё suspended,
     а планирование идёт от замороженных currentTime. */
  var warming = false;
  function warmAudio() {
    if (warming) return;
    warming = true;
    var ctx = ensureAudio();
    if (!ctx) { warming = false; return; }
    function playSilent() {
      try {
        var buf = ctx.createBuffer(1, 1, 22050);
        var src = ctx.createBufferSource();
        src.buffer = buf;
        src.connect(ctx.destination);
        src.start(0);
      } catch (e) {}
    }
    try {
      if (ctx.state === "running") { playSilent(); warming = false; return; }
      var p = ctx.resume ? ctx.resume() : null;
      if (p && p.then) {
        p.then(function () { playSilent(); warming = false; },
               function () { warming = false; });
      } else { playSilent(); warming = false; }
    } catch (e) { warming = false; }
  }
  on(doc, "pointerdown", warmAudio, { capture: true, once: true, passive: true });

  function tone(kind) {
    if (!soundOn) return;
    var spec = TONES[kind] || TONES.button;
    var ctx = ensureAudio();
    if (!ctx) return;
    try {
      /* приостановленный контекст: сначала resume(), затем планируем */
      if (ctx.state !== "running" && ctx.resume) { try { ctx.resume(); } catch (e) {} }
      var t0 = (ctx.currentTime || 0) + 0.02;
      var dur = spec[1];
      /* Громкость пика намеренно тихая: 0.06 сверху, чтобы звук подсказки не перекрывал речь. */
      var peak = Math.min(spec[2] * 0.55, 0.06);
      var osc = ctx.createOscillator();
      var g = ctx.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(spec[0], t0);
      g.gain.setValueAtTime(0.0001, t0);
      g.gain.linearRampToValueAtTime(peak, t0 + 0.006);
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
      osc.connect(g);
      g.connect(ctx.destination);
      osc.start(t0);
      osc.stop(t0 + dur + 0.02);
    } catch (e) {}
  }


  var SOUNDABLE = "a, button, .card, .chip, .side-link, summary, figure.diagram, figure.shot, .wb-cell, .rb-where, .rb-btn, input[type=checkbox], input[type=radio], [data-hermes-send]";

  function soundKind(el) {
    try {
      if (!el || el.id === "sound-toggle") return null;
      if (el.matches("input[type=checkbox], input[type=radio], summary")) return "toggle";
      if (el.matches(".card")) return "card";
      if (el.matches(".chip")) return "chip";
      if (el.matches("figure.diagram, .rb-btn, .rb-where")) return "card";
      if (el.matches(".wb-cell")) return "side";
      if (el.matches(".side-link")) return "side";
      if (el.matches("[data-hermes-send]")) return "send";
      if (el.matches("button")) return "button";
      if (el.matches("a")) return "link";
    } catch (e) {}
    return "button";
  }

  var suppressUntil = 0;

  function fireSound(target) {
    try {
      if (!target || !target.closest) return;
      var el = target.closest(SOUNDABLE);
      if (!el) return;
      var kind = soundKind(el);
      if (!kind) return;
      tone(kind);
    } catch (e) {}
  }

  /* клик после перетаскивания не должен ни звучать, ни открывать ссылку */
  on(doc, "click", function (e) {
    if (Date.now() < suppressUntil) {
      suppressUntil = 0;
      e.preventDefault();
      e.stopPropagation();
      try { e.stopImmediatePropagation(); } catch (err) {}
    }
  }, true);

  on(doc, "click", function (e) { fireSound(e.target); }, true);

  on(doc, "keydown", function (e) {
    if (e.key !== "Enter" && e.key !== " " && e.key !== "Spacebar") return;
    if (e.repeat) return;
    try {
      var el = e.target && e.target.closest && e.target.closest(SOUNDABLE);
      if (!el) return;
      /* у нативных контролов звук уже даст click; дублим только кастомные */
      if (el.matches("a, button, summary, input")) return;
      fireSound(el);
    } catch (err) {}
  }, true);

  var soundBtn = doc.getElementById("sound-toggle");
  function paintSound() {
    if (!soundBtn) return;
    soundBtn.classList.toggle("muted", !soundOn);
    soundBtn.title = soundOn ? "Звук включён" : "Звук выключен";
    soundBtn.setAttribute("aria-pressed", soundOn ? "true" : "false");
  }
  if (soundBtn) {
    paintSound();
    on(soundBtn, "click", function () {
      tone("toggle");  // тон до переключения: при выключении звук тоже слышен
      soundOn = !soundOn;
      try { localStorage.setItem("atlas-sound", soundOn ? "on" : "off"); } catch (e) {}
      paintSound();
    });
  }

  /* ------------------------------------------------------------------ */
  /* 2. Тема: солнце/месяц с морфингом                                   */
  /* ------------------------------------------------------------------ */
  var SUN = '<svg class="t-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" aria-hidden="true">' +
    '<circle cx="12" cy="12" r="4.1"/><path d="M12 2.6v2.1M12 19.3v2.1M2.6 12h2.1M19.3 12h2.1M5.4 5.4l1.5 1.5M17.1 17.1l1.5 1.5M18.6 5.4l-1.5 1.5M6.9 17.1l-1.5 1.5"/></svg>';
  var MOON = '<svg class="t-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M20 14.6A8.3 8.3 0 0 1 9.4 4a8.3 8.3 0 1 0 10.6 10.6z"/></svg>';

  var themeToggle = doc.getElementById("theme-toggle");
  var fadeTimer = 0;
  var swapTimer = 0;

  function applyTheme(v) {
    root.setAttribute("data-theme", v);
    if (themeToggle) {
      themeToggle.setAttribute("aria-label", v === "light" ? "Тёмная тема" : "Светлая тема");
      themeToggle.title = v === "light" ? "Тёмная тема" : "Светлая тема";
      themeToggle.setAttribute("aria-pressed", v === "light" ? "true" : "false");
    }
  }

  /* Смена темы: переменные меняются одним кадром без переходов на 450+ элементах,
     видимый переход даёт один оверлей-кроссфейд 180 мс (одна анимация вместо сотен).
     Под reduce — сразу, без оверлея. */
  function switchTheme(next) {
    var oldBg = "";
    try { oldBg = getComputedStyle(doc.body).backgroundColor; } catch (e) { oldBg = ""; }
    if (REDUCED) {
      try { root.classList.remove("theme-swap"); } catch (e) {}
      applyTheme(next);
      return;
    }
    /* переходы выключены на всё время кроссфейда, иначе быстрый повторный
       клик успевает включить их обратно и рождает сотни transition сразу */
    try { root.classList.add("theme-swap"); } catch (e) {}
    applyTheme(next);
    void root.offsetHeight;
    clearTimeout(swapTimer);
    swapTimer = setTimeout(function () {
      try { root.classList.remove("theme-swap"); } catch (e) {}
    }, 240);
    if (!oldBg || oldBg === "rgba(0, 0, 0, 0)" || oldBg === "transparent") return;
    try {
      var prev = doc.querySelector(".theme-fade");
      if (prev && prev.parentNode) prev.parentNode.removeChild(prev);
      var ov = doc.createElement("div");
      ov.className = "theme-fade";
      ov.setAttribute("aria-hidden", "true");
      ov.style.backgroundColor = oldBg;
      doc.body.appendChild(ov);
      void ov.offsetHeight;
      ov.style.transition = "opacity 180ms ease";
      requestAnimationFrame(function () { ov.style.opacity = "0"; });
      clearTimeout(fadeTimer);
      fadeTimer = setTimeout(function () {
        try { if (ov.parentNode) ov.parentNode.removeChild(ov); } catch (e) {}
      }, 240);
    } catch (e) {}
  }

  (function initTheme() {
    var saved = null;
    try { saved = localStorage.getItem("atlas-theme"); } catch (e) {}
    if (saved === "light" || saved === "dark") applyTheme(saved);
    if (!themeToggle) return;
    if (!themeToggle.querySelector("svg")) themeToggle.innerHTML = SUN + MOON;
    applyTheme(root.getAttribute("data-theme") === "light" ? "light" : "dark");
    on(themeToggle, "click", function () {
      var next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
      switchTheme(next);
      try { localStorage.setItem("atlas-theme", next); } catch (e) {}
    });
  })();

  /* ------------------------------------------------------------------ */
  /* 3. Якоря смысла: 52 слова в шести категориях                       */
  /* ------------------------------------------------------------------ */
  var ANCHOR_LABELS = {
    stress: "напряжения и деформации",
    temp: "температура",
    current: "ток и поле",
    mesh: "сетка",
    flow: "поток",
    data: "данные"
  };
  /* [основа, категория, хвост] — хвост 0 значит слово целиком */
  var ANCHOR_WORDS = [
    ["напряжени", "stress", 3], ["деформаци", "stress", 3], ["прочност", "stress", 3],
    ["усталост", "stress", 3], ["жёсткост", "stress", 3], ["перемещени", "stress", 3],
    ["трещин", "stress", 3], ["податливост", "stress", 3], ["концентрац", "stress", 3],
    ["запас прочност", "stress", 0],

    ["температур", "temp", 3], ["нагрев", "temp", 3], ["теплот", "temp", 3],
    ["перегрев", "temp", 3], ["охлаждени", "temp", 3], ["теплопередач", "temp", 3],
    ["изотерм", "temp", 3], ["тепловыделен", "temp", 3],

    ["ток", "current", 3], ["напряжённост", "current", 3], ["индукци", "current", 3],
    ["импеданс", "current", 3], ["сопротивлени", "current", 3], ["ёмкост", "current", 3],
    ["поле", "current", 0], ["поля", "current", 0], ["полем", "current", 0],
    ["проводимост", "current", 3],

    ["сетк", "mesh", 3], ["ячейк", "mesh", 3], ["элемент", "mesh", 3], ["узел", "mesh", 3],
    ["сгущени", "mesh", 3], ["адаптаци", "mesh", 3], ["топологи", "mesh", 3],
    ["размер элемент", "mesh", 0],

    ["расход", "flow", 3], ["скорост", "flow", 3], ["давлени", "flow", 3],
    ["турбулентн", "flow", 3], ["вязкост", "flow", 3], ["течени", "flow", 3],
    ["ламинарн", "flow", 3], ["гидродинамик", "flow", 3],

    ["данн", "data", 3], ["поток данных", "data", 0], ["узел knime", "data", 0],
    ["таблиц", "data", 3], ["модел", "data", 3], ["выборк", "data", 3],
    ["признак", "data", 3], ["кластеризаци", "data", 3], ["визуализаци", "data", 3],
    ["датасет", "data", 3]
  ];
  var ANCHOR_UNITS = [
    ["МПа", "stress"], ["Тл", "current"], ["В", "current"], ["А", "current"],
    ["К", "temp"], ["°C", "temp"], ["°С", "temp"]
  ];

  function escRe(s) {
    return String(s).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  var anchorRe = null;
  var anchorMap = null;

  function buildAnchorRe() {
    if (anchorRe) return;
    var sorted = ANCHOR_WORDS.slice().sort(function (a, b) { return b[0].length - a[0].length; });
    var parts = [];
    anchorMap = [];
    for (var i = 0; i < sorted.length; i++) {
      var w = sorted[i];
      parts.push("(" + escRe(w[0]) + "[а-яёА-ЯЁ]{0," + (w[2] == null ? 3 : w[2]) + "})");
      anchorMap.push(w);
    }
    try {
      anchorRe = new RegExp("(?<![\\p{L}\\d])" + parts.join("|") + "(?![\\p{L}\\d])", "giu");
    } catch (e) {
      anchorRe = new RegExp("(?<![A-Za-zА-Яа-яЁё0-9])" + parts.join("|") + "(?![A-Za-zА-Яа-яЁё0-9])", "gi");
    }
  }

  function applySpans(node, text, spans) {
    try {
      var parent = node.parentNode;
      if (!parent) return;
      var frag = doc.createDocumentFragment();
      var pos = 0;
      for (var i = 0; i < spans.length; i++) {
        var sp = spans[i];
        if (sp.s < pos) continue;
        if (sp.s > pos) frag.appendChild(doc.createTextNode(text.slice(pos, sp.s)));
        var span = doc.createElement("span");
        span.className = "fx fx-" + sp.cat;
        span.setAttribute("data-fx", sp.cat);
        var label = ANCHOR_LABELS[sp.cat] || "";
        if (label) {
          span.title = label;
          span.setAttribute("aria-label", label);
        }
        span.textContent = text.slice(sp.s, sp.e);
        frag.appendChild(span);
        pos = sp.e;
      }
      if (pos < text.length) frag.appendChild(doc.createTextNode(text.slice(pos)));
      parent.replaceChild(frag, node);
    } catch (e) {}
  }

  /* Серверная разметка уже стоит: не пересобираем, а дописываем подсказку категории
     (title + aria-label) на существующие .fx, не дублируя уже проставленное. */
  var FX_CAT_RE = /(?:^|\s)fx-(stress|temp|current|mesh|flow|data)(?:\s|$)/;
  function decorateExisting(scope) {
    var spans = scope.querySelectorAll(".fx");
    for (var i = 0; i < spans.length; i++) {
      var sp = spans[i];
      var cat = sp.getAttribute("data-fx");
      if (!cat) {
        var cls = sp.getAttribute("class") || "";
        var mm = FX_CAT_RE.exec(cls);
        if (mm) { cat = mm[1]; sp.setAttribute("data-fx", cat); }
      }
      if (!cat) continue;
      var label = ANCHOR_LABELS[cat];
      if (!label) continue;
      if (!sp.getAttribute("title")) sp.setAttribute("title", label);
      if (!sp.getAttribute("aria-label")) sp.setAttribute("aria-label", label);
    }
    return spans.length;
  }

  function markAnchors() {
    var scope = doc.querySelector("main") || doc.body;
    if (!scope || !doc.createTreeWalker) return 0;
    var pre = scope.querySelectorAll(".fx").length;
    if (pre > 0) { decorateExisting(scope); return pre; }
    buildAnchorRe();

    var SKIP = "pre,code,script,style,noscript,textarea,select,option,a,button,summary,h1,h2,h3," +
      ".fx,.chip,.badge,.diagram-modal,.search-overlay,.winmock,svg,math,template";
    var walker = doc.createTreeWalker(scope, 4, null);
    var nodes = [];
    var n;
    while ((n = walker.nextNode())) {
      var v = n.nodeValue;
      if (!v || v.length < 3 || !/\S/.test(v)) continue;
      var pe = n.parentElement;
      if (!pe) continue;
      try { if (pe.closest(SKIP)) continue; } catch (e) { continue; }
      nodes.push(n);
    }

    var unitAlt = ANCHOR_UNITS.map(function (u) { return escRe(u[0]); }).join("|");
    var ure = null;
    try { ure = new RegExp("(\\d(?:[.,]\\d+)?)(\\s*)(" + unitAlt + ")(?![A-Za-zА-Яа-яЁё0-9])", "g"); } catch (e) {}

    var paraUsed = new WeakMap();
    var total = 0;
    var MAX_TOTAL = 600;

    for (var i = 0; i < nodes.length && total < MAX_TOTAL; i++) {
      var node = nodes[i];
      var text = node.nodeValue;
      var host = null;
      try {
        host = node.parentElement.closest("p,li,td,dd,blockquote,figcaption,.card,.panel,section") || node.parentElement;
      } catch (e) { host = node.parentElement || null; }
      var used = host ? paraUsed.get(host) : null;
      if (!used) { used = {}; if (host) paraUsed.set(host, used); }

      var spans = [];
      var m;
      if (anchorRe) {
        anchorRe.lastIndex = 0;
        while ((m = anchorRe.exec(text))) {
          if (!m[0]) { anchorRe.lastIndex++; continue; }
          var idx = -1;
          for (var g = 1; g < m.length; g++) { if (m[g] != null) { idx = g - 1; break; } }
          if (idx < 0) continue;
          var key = "w" + idx;
          if (used[key]) continue;
          var s0 = m.index;
          var e0 = s0 + m[0].length;
          if (spans.length && s0 < spans[spans.length - 1].e) continue;
          used[key] = 1;
          spans.push({ s: s0, e: e0, cat: anchorMap[idx][1] });
          if (spans.length >= 4) break;
        }
      }

      if (ure) {
        ure.lastIndex = 0;
        while ((m = ure.exec(text))) {
          var unitTxt = m[3];
          var cat = "temp";
          for (var u = 0; u < ANCHOR_UNITS.length; u++) {
            if (ANCHOR_UNITS[u][0] === unitTxt) { cat = ANCHOR_UNITS[u][1]; break; }
          }
          var us = m.index + m[1].length + m[2].length;
          var ue = us + unitTxt.length;
          var key2 = "u:" + unitTxt;
          if (used[key2]) continue;
          var bad = false;
          for (var k = 0; k < spans.length; k++) {
            if (us < spans[k].e && ue > spans[k].s) { bad = true; break; }
          }
          if (bad) continue;
          used[key2] = 1;
          spans.push({ s: us, e: ue, cat: cat });
          if (spans.length >= 6) break;
        }
      }

      if (!spans.length) continue;
      spans.sort(function (a, b) { return a.s - b.s; });
      applySpans(node, text, spans);
      total += spans.length;
    }
    return total;
  }

  var anchorCount = 0;
  try { anchorCount = markAnchors(); } catch (e) { anchorCount = 0; }

  /* ------------------------------------------------------------------ */
  /* 4. Модалка схем                                                    */
  /* ------------------------------------------------------------------ */
  var modal = null;
  var modalOpener = null;

  function ensureModal() {
    if (modal) return modal;
    modal = doc.createElement("div");
    modal.className = "diagram-modal";
    modal.setAttribute("role", "dialog");
    modal.setAttribute("aria-modal", "true");
    /* Имя диалога — настоящий заголовок схемы, а не общая фраза: 306 схем
       иначе звучали одинаково (m9). aria-label не ставим вовсе. */
    modal.setAttribute("aria-labelledby", "dm-title");
    modal.tabIndex = -1;
    modal.innerHTML =
      '<div class="dm-bar"><span class="dm-title" id="dm-title"></span><div class="dm-tools">' +
      '<button type="button" class="dm-btn" data-dm="out" title="Уменьшить" aria-label="Уменьшить">−</button>' +
      '<button type="button" class="dm-btn" data-dm="in" title="Увеличить" aria-label="Увеличить">+</button>' +
      '<button type="button" class="dm-btn dm-close" data-dm="close" title="Закрыть" aria-label="Закрыть">×</button>' +
      '</div></div><div class="dm-stage"></div><div class="dm-cap"></div>';
    doc.body.appendChild(modal);

    on(modal, "click", function (e) {
      var b = e.target.closest ? e.target.closest("[data-dm]") : null;
      if (b) {
        var act = b.getAttribute("data-dm");
        if (act === "close") closeModal();
        else if (act === "in") { modal.classList.add("zoomed"); b.blur(); }
        else if (act === "out") { modal.classList.remove("zoomed"); b.blur(); }
        return;
      }
      if (e.target === modal || (e.target.classList && e.target.classList.contains("dm-stage"))) {
        closeModal();
      }
    });
    return modal;
  }

  function openDiagram(fig) {
    try {
      ensureModal();
      var svg = fig.querySelector("svg");
      var img = svg ? null : fig.querySelector("img");
      if (!svg && !img) return;
      var title = fig.getAttribute("data-title") || "";
      if (!title) {
        var cap = fig.querySelector("figcaption");
        title = cap ? cap.textContent.trim() : (img ? (img.getAttribute("alt") || "Снимок") : "Схема");
      }
      modal.querySelector(".dm-title").textContent = title || "Схема";
      /* Полная подпись (с источником и лицензией) — отдельной строкой под полем:
         в заголовке она обрезается по ширине бара. */
      var capEl = modal.querySelector(".dm-cap");
      var capSrc = fig.querySelector("figcaption");
      var capText = capSrc ? capSrc.textContent.replace(/\s+/g, " ").trim() : "";
      if (capEl) {
        capEl.textContent = (capText && capText !== title) ? capText : "";
        capEl.style.display = capEl.textContent ? "" : "none";
      }
      var stage = modal.querySelector(".dm-stage");
      stage.innerHTML = "";
      if (svg) {
        stage.appendChild(svg.cloneNode(true));
      } else {
        var im = img.cloneNode(true);
        im.removeAttribute("width");
        im.removeAttribute("height");
        im.removeAttribute("loading");
        im.removeAttribute("style");
        stage.appendChild(im);
      }
      modal.classList.add("on");
      modal.classList.remove("zoomed");
      root.classList.add("dm-open");
      modalOpener = fig;
      try { modal.focus(); } catch (e) {}
    } catch (e) {}
  }

  function closeModal() {
    if (!modal || !modal.classList.contains("on")) return;
    modal.classList.remove("on");
    modal.classList.remove("zoomed");
    root.classList.remove("dm-open");
    try { modal.querySelector(".dm-stage").innerHTML = ""; } catch (e) {}
    if (modalOpener && modalOpener.focus) { try { modalOpener.focus(); } catch (e) {} }
    modalOpener = null;
  }

  on(doc, "click", function (e) {
    var fig = e.target.closest ? e.target.closest("figure.diagram, figure.shot") : null;
    if (!fig) return;
    if (modal && modal.contains(e.target)) return;
    openDiagram(fig);
  }, true);

  on(doc, "keydown", function (e) {
    if (e.key === "Escape" && modal && modal.classList.contains("on")) {
      e.preventDefault();
      closeModal();
    }
  }, true);

  /* B1. Фигуры схем — кнопки: доступны по Tab, открываются Enter/Space.
     Разметку 306 фигур печатает build_site, поэтому атрибуты ставим на месте. */
  function figureLabel(fig) {
    var t = fig.getAttribute("data-title");
    if (t) return t.trim();
    var cap = fig.querySelector("figcaption");
    if (cap && cap.textContent.trim()) return cap.textContent.replace(/\s+/g, " ").trim();
    var svg = fig.querySelector("svg");
    if (svg && svg.getAttribute("aria-label")) return svg.getAttribute("aria-label").trim();
    return "схема";
  }

  function makeFiguresOperable() {
    var figs = doc.querySelectorAll("figure.diagram, figure.shot");
    for (var i = 0; i < figs.length; i++) {
      var fig = figs[i];
      if (fig.hasAttribute("tabindex") && fig.hasAttribute("role")) continue;
      /* Вложенные элементы управления (кнопка «увеличить», ссылка) внутри
         role=button ловятся axe как nested-interactive. У таких фигур
         клавиатурный путь даёт вложенный контрол, атрибуты не ставим. */
      if (fig.querySelector("button, a[href], input, select, textarea, [role=button]")) continue;
      fig.setAttribute("tabindex", "0");
      fig.setAttribute("role", "button");
      if (!fig.getAttribute("aria-label")) {
        fig.setAttribute("aria-label", "Открыть схему крупно: " + figureLabel(fig));
      }
    }
  }
  if (doc.readyState === "loading") doc.addEventListener("DOMContentLoaded", makeFiguresOperable);
  else makeFiguresOperable();

  on(doc, "keydown", function (e) {
    if (e.key !== "Enter" && e.key !== " " && e.key !== "Spacebar") return;
    var fig = e.target && e.target.closest ? e.target.closest("figure.diagram, figure.shot") : null;
    if (!fig) return;
    if (modal && modal.contains(e.target)) return;
    /* Внутри фигуры может стоять настоящий контрол — его Enter не перехватываем. */
    if (e.target !== fig && e.target.closest("a, button, input, select, textarea, summary")) return;
    e.preventDefault();
    openDiagram(fig);
  }, true);

  /* ------------------------------------------------------------------ */
  /* 4b. Аккордеон под схемой: «Что на схеме» и «Как читать»            */
  /* ------------------------------------------------------------------ */
  function accPanel(btn) {
    var id = btn && btn.getAttribute("aria-controls");
    return id ? doc.getElementById(id) : null;
  }

  function accSet(btn, open, instant) {
    try {
      var item = btn.closest(".dg-item");
      var panel = accPanel(btn);
      if (!item || !panel) return;
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      item.classList.toggle("open", !!open);
      if (instant) {
        panel.style.maxHeight = open ? "none" : "0px";
        return;
      }
      if (open) {
        panel.style.maxHeight = panel.scrollHeight + "px";
        var done = function (ev) {
          if (ev && ev.target !== panel) return;
          if (item.classList.contains("open")) panel.style.maxHeight = "none";
          panel.removeEventListener("transitionend", done);
        };
        panel.addEventListener("transitionend", done);
        /* страховка, если transitionend не пришёл */
        setTimeout(function () {
          if (item.classList.contains("open")) panel.style.maxHeight = "none";
        }, 260);
      } else {
        panel.style.maxHeight = panel.scrollHeight + "px";
        void panel.offsetHeight;
        panel.style.maxHeight = "0px";
      }
    } catch (e) {}
  }

  function accToggle(btn) {
    accSet(btn, btn.getAttribute("aria-expanded") !== "true");
  }

  function accCloseAll(focusFirst) {
    var heads = doc.querySelectorAll(".dg-head[aria-expanded='true']");
    var first = null;
    for (var i = 0; i < heads.length; i++) {
      accSet(heads[i], false);
      if (!first) first = heads[i];
    }
    if (focusFirst && first) { try { first.focus(); } catch (e) {} }
    return heads.length;
  }

  var accHeads = doc.querySelectorAll(".dg-head");
  for (var ah = 0; ah < accHeads.length; ah++) {
    (function (btn) {
      /* нативный button сам даёт Enter/Space; клик мыши и клавиатуры — один путь */
      on(btn, "click", function (e) {
        e.preventDefault();
        accToggle(btn);
      });
    })(accHeads[ah]);
  }

  on(doc, "keydown", function (e) {
    if (e.key !== "Escape") return;
    if (modal && modal.classList.contains("on")) return; /* модалка забирает Esc */
    accCloseAll(true);
  }, true);

  /* ------------------------------------------------------------------ */
  /* 5. Перетаскивание карточек с пружинным возвратом                   */
  /* ------------------------------------------------------------------ */
  var drag = null;

  on(doc, "dragstart", function (e) {
    try { if (e.target.closest && e.target.closest("a.card, .card")) e.preventDefault(); } catch (err) {}
  }, true);

  on(doc, "pointerdown", function (e) {
    try {
      if (e.pointerType === "mouse" && e.button !== 0) return;
      if (!e.target || !e.target.closest) return;
      if (e.target.closest("input,textarea,select,label,pre,code,.diagram-modal")) return;
      var card = e.target.closest(".card");
      if (!card) return;
      var inner = e.target.closest("a,button");
      if (inner && inner !== card) return;
      drag = { card: card, id: e.pointerId, x: e.clientX, y: e.clientY, moved: false };
    } catch (err) { drag = null; }
  }, true);

  on(doc, "pointermove", function (e) {
    if (!drag || e.pointerId !== drag.id) return;
    var dx = e.clientX - drag.x;
    var dy = e.clientY - drag.y;
    if (!drag.moved) {
      if (Math.sqrt(dx * dx + dy * dy) < 6) return;
      drag.moved = true;
      drag.card.classList.add("dragging");
      try { drag.card.setPointerCapture(e.pointerId); } catch (err) {}
    }
    drag.card.style.transform = "translate(" + dx + "px," + dy + "px)";
  }, { passive: true });

  function endDrag(e) {
    if (!drag) return;
    var d = drag;
    drag = null;
    try {
      if (!d.moved) return;
      if (e && e.type !== "pointercancel") suppressUntil = Date.now() + 400;
      var card = d.card;
      card.classList.remove("dragging");
      card.classList.add("snap-back");
      void card.offsetWidth;
      card.style.transform = "translate(0px,0px)";
      var done = function (ev) {
        if (ev && ev.type === "transitionend" && ev.propertyName !== "transform") return;
        card.classList.remove("snap-back");
        card.style.transform = "";
        card.removeEventListener("transitionend", done);
      };
      card.addEventListener("transitionend", done);
      setTimeout(done, 620);
    } catch (err) {}
  }

  on(doc, "pointerup", endDrag);
  on(doc, "pointercancel", endDrag);
  on(window, "blur", function () { endDrag(null); });

  /* ------------------------------------------------------------------ */
  /* 5b. Одна прокрутка вместо набора плавных scrollIntoView            */
  /* ------------------------------------------------------------------ */
  var scrollRAF = 0;

  function pageY() {
    return window.pageYOffset || (root && root.scrollTop) || 0;
  }

  /* Один проход 420 мс своим rAF: браузерный smooth не даёт контроля
     длительности, а CSS scroll-behavior:smooth делает даже behavior:"auto"
     плавным (под reduce это давало 110 разных scrollY). */
  function scrollToY(y, dur) {
    try {
      var maxY = Math.max(0, (doc.documentElement.scrollHeight || 0) - (window.innerHeight || 0));
      y = Math.max(0, Math.min(maxY, Math.round(y)));
      if (scrollRAF) { try { cancelAnimationFrame(scrollRAF); } catch (e) {} scrollRAF = 0; }
      var prevBehavior = root.style.scrollBehavior;
      root.style.scrollBehavior = "auto";
      if (REDUCED || !window.requestAnimationFrame) {
        window.scrollTo(0, y);
        root.style.scrollBehavior = prevBehavior;
        return;
      }
      var from = pageY();
      var dist = y - from;
      if (Math.abs(dist) < 2) { root.style.scrollBehavior = prevBehavior; return; }
      var d = dur || 420;
      var t0 = 0;
      var step = function (ts) {
        if (!t0) t0 = ts;
        var p = Math.min(1, (ts - t0) / d);
        var e = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
        window.scrollTo(0, Math.round(from + dist * e));
        if (p < 1) {
          scrollRAF = requestAnimationFrame(step);
        } else {
          scrollRAF = 0;
          root.style.scrollBehavior = prevBehavior;
        }
      };
      scrollRAF = requestAnimationFrame(step);
    } catch (e) {}
  }

  /* Прокрутка к элементу (не к числу): цель пересчитывается каждый кадр.
     Причина — подгрузка изображений выше цели меняет высоту документа:
     адрес, снятый один раз, приводил к недолёту на 127 px (замер 10.12).
     После анимации одна добивка через 260 мс, если ушло больше 8 px. */
  function scrollToEl(el, dur, offset) {
    if (!el) return;
    var off = (typeof offset === "number" ? offset : 70);
    if (REDUCED || !window.requestAnimationFrame) {
      window.scrollTo(0, Math.max(0, Math.round(pageY() + el.getBoundingClientRect().top - off)));
      return;
    }
    if (scrollRAF) { try { cancelAnimationFrame(scrollRAF); } catch (e) {} scrollRAF = 0; }
    /* На html стоит scroll-behavior:smooth: без этого кадры анимации запускают
       каждый свою плавную прокрутку, и позиция отстаёт от расчётной. */
    var prevBehavior = root.style.scrollBehavior;
    root.style.scrollBehavior = "auto";
    var from = pageY();
    var t0 = 0;
    var d = dur || 380;
    var step = function (ts) {
      if (!t0) t0 = ts;
      var p = Math.min(1, (ts - t0) / d);
      var e = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
      var target = pageY() + el.getBoundingClientRect().top - off;
      window.scrollTo(0, Math.max(0, Math.round(from + (target - from) * e)));
      if (p < 1) {
        scrollRAF = requestAnimationFrame(step);
      } else {
        scrollRAF = 0;
        root.style.scrollBehavior = prevBehavior;
        settleEl(el, off);
      }
    };
    scrollRAF = requestAnimationFrame(step);
  }

  /* Доводка после анимации: картинки макета грузятся лениво и меняют высоту
     документа уже после прокрутки (замер 10.12: pcbnew не дотянул 332 px).
     Доводим замерами, пока положение не станет устойчивым два раза подряд
     (lazy-картинки выше цели добавляют высоту партиями), но уважаем ручную прокрутку. */
  var settleTimer = 0;
  function settleEl(el, off) {
    var tries = 0;
    var stable = 0;
    var stop = function () { if (settleTimer) { clearTimeout(settleTimer); settleTimer = 0; } };
    ["wheel", "touchstart", "keydown"].forEach(function (ev) {
      window.addEventListener(ev, stop, { passive: true, once: true });
    });
    var tick = function () {
      var dy = el.getBoundingClientRect().top - off;
      if (Math.abs(dy) > 4) {
        window.scrollTo(0, Math.max(0, Math.round(pageY() + dy)));
        stable = 0;
      } else {
        stable++;
      }
      tries++;
      if (tries < 20 && stable < 2) settleTimer = setTimeout(tick, 170); else settleTimer = 0;
    };
    settleTimer = setTimeout(tick, 200);
  }

  /* ------------------------------------------------------------------ */
  /* 6. «Где это в программе»                                           */
  /* ------------------------------------------------------------------ */
  on(doc, "click", function (e) {
    try {
      var btn = e.target.closest ? e.target.closest(".rb-where") : null;
      if (!btn) return;
      var wm = btn.closest(".winmock") || doc.querySelector(".winmock");
      if (!wm) return;
      var marks = wm.querySelectorAll(".rb-btn.is-target, .rb-btn.is-neighbor");
      for (var i = 0; i < marks.length; i++) {
        marks[i].classList.remove("is-target");
        marks[i].classList.remove("is-neighbor");
      }
      var onNow = !wm.classList.contains("is-located");
      wm.classList.toggle("is-located", onNow);
      btn.setAttribute("aria-pressed", onNow ? "true" : "false");
      if (onNow) {
        var target = wm.querySelector('.rb-btn[data-target="1"]');
        if (target) {
          target.classList.add("is-target");
          var group = target.closest(".rb-group") || target.parentElement;
          if (group) {
            var sibs = group.querySelectorAll(".rb-btn");
            for (var j = 0; j < sibs.length; j++) {
              if (sibs[j] !== target) sibs[j].classList.add("is-neighbor");
            }
          }
        }
        /* inline-стиль opacity в разметке сильнее классов, поэтому гасим и поднимаем явно */
        var all = wm.querySelectorAll('.rb-btn');
        for (var k = 0; k < all.length; k++) {
          all[k].style.setProperty("opacity", all[k] === target ? "1" : "0.2", "important");
        }
      } else {
        var back = wm.querySelectorAll('.rb-btn');
        for (var m = 0; m < back.length; m++) {
          var isT = back[m].getAttribute("data-target") === "1";
          back[m].style.setProperty("opacity", isT ? "1" : "0.4", "important");
        }
      }
      /* один проход 420 мс; если окно уже видно целиком — не двигаем страницу */
      try {
        var rc = wm.getBoundingClientRect();
        var vh = window.innerHeight || 0;
        if (rc.top < 8 || rc.bottom > vh - 8) {
          var margin = (vh - rc.height) / 2;
          if (!(margin > 0)) margin = 12;
          scrollToY(pageY() + rc.top - Math.min(80, Math.max(12, margin)), 420);
        }
      } catch (err) {}
    } catch (err) {}
  }, true);

  /* ------------------------------------------------------------------ */
  /* 7. Появление букв заголовка                                        */
  /* ------------------------------------------------------------------ */
  function initLetters() {
    if (REDUCED) return;
    var heads = doc.querySelectorAll("main h1, .hero h1, h1");
    for (var h = 0; h < heads.length; h++) {
      (function (h1) {
        try {
          if (h1.getAttribute("data-letters") === "1") return;
          h1.setAttribute("data-letters", "1");
          var walker = doc.createTreeWalker(h1, 4, null);
          var texts = [];
          var t;
          while ((t = walker.nextNode())) {
            if (t.nodeValue && t.nodeValue.length) texts.push(t);
          }
          var k = 0;
          for (var i = 0; i < texts.length; i++) {
            var node = texts[i];
            var chars = Array.from ? Array.from(node.nodeValue) : node.nodeValue.split("");
            var frag = doc.createDocumentFragment();
            for (var c = 0; c < chars.length; c++) {
              var ch = chars[c];
              var span = doc.createElement("span");
              span.className = "letter" + (/\s/.test(ch) ? " letter-sp" : "");
              span.style.setProperty("--i", String(Math.min(k++, 31)));
              span.textContent = ch;
              frag.appendChild(span);
            }
            if (node.parentNode) node.parentNode.replaceChild(frag, node);
          }
          var run = function () { h1.classList.add("in"); };
          if (window.requestAnimationFrame) requestAnimationFrame(function () { requestAnimationFrame(run); });
          else setTimeout(run, 40);
        } catch (e) {}
      })(heads[h]);
    }
  }

  function boot() {
    try { initLetters(); } catch (e) {}
  }
  if (doc.readyState === "loading") on(doc, "DOMContentLoaded", boot);
  else boot();

  /* ------------------------------------------------------------------ */
  /* 8. Поиск, подбор по задаче, фильтр таблицы (как было)              */
  /* ------------------------------------------------------------------ */
  var overlay = doc.getElementById("search-overlay");
  var input = doc.getElementById("search-input");
  var results = doc.getElementById("search-results");
  var idx = window.ATLAS_INDEX || [];
  var sel = 0;

  function norm(s) { return (s || "").toLowerCase().replace(/ё/g, "е"); }

  function render(q) {
    var query = norm(q).trim();
    var found = idx;
    if (query && idx.length) {
      var words = query.split(/\s+/);
      // Синонимы задач: инженер пишет «кручение», атлас называет это «торсия».
      var syn = window.ATLAS_SYNONYMS || {};
      var expanded = [];
      words.forEach(function (w) {
        expanded.push({ w: w, group: [w] });
        if (syn[w] && syn[w].length) expanded[expanded.length - 1].group = [w].concat(syn[w]);
      });
      words = expanded;
      found = idx.map(function (m) {
        var hay = norm(m.t + " " + m.g + " " + m.p + " " + (m.k || "") + " " + (m.s || "") + " " + (m.x || ""));
        var score = 0;
        for (var i = 0; i < words.length; i++) {
          var group = words[i].group || [words[i].w];
          var best = 0;
          for (var g = 0; g < group.length; g++) {
            var w = norm(group[g]);
            var stem = w.length > 6 ? w.slice(0, 6) : w;
            var s = 0;
            if (norm(m.t).indexOf(w) === 0) s = 6;
            else if (norm(m.t).indexOf(w) > 0) s = 4;
            else if (hay.indexOf(w) >= 0) s = 2;
            else if (stem.length >= 4 && hay.indexOf(stem) >= 0) s = 1;
            if (s > best) best = s;
          }
          if (!best) return null;
          score += best;
        }
        // Тип результата важнее случайного совпадения: страница модуля отвечает
        // на вопрос «где это в программе», игра — нет (проба n43: Enter сразу
        // после ввода открывал play/ansys.html вместо модуля).
        if (m.y === "module") score += 1;
        else if (m.y === "play") score -= 1;
        return { m: m, s: score };
      }).filter(Boolean).sort(function (a, b) { return b.s - a.s; }).slice(0, 24).map(function (x) { return x.m; });
    } else {
      found = idx.slice(0, 12);
    }
    sel = 0;
    if (!results) return;
    results.innerHTML = found.map(function (m, i) {
      var href = BASE + m.u;
      /* M1: дети listbox — настоящие опции со состоянием выбора. */
      return '<a class="sr' + (i === 0 ? " sel" : "") + '" id="sr-opt-' + i + '" role="option"' +
        ' aria-selected="' + (i === 0 ? "true" : "false") + '" href="' + href + '">' +
        (m.i ? '<img src="' + BASE + m.i + '" alt="">' : '') +
        '<span><span class="sr-t">' + m.t + '</span><br><span class="sr-s">' + m.g + '</span></span>' +
        '<span class="sr-p">' + m.p + '</span></a>';
    }).join("") || '<div style="padding:16px;color:var(--muted)">Ничего не найдено</div>';
    syncSearchAria();
  }

  /* M1/M2: одно место, где состояние списка переводится в ARIA.
     Выбранная строка — aria-selected, она же aria-activedescendant у поля.
     Список рисует не только app.js: у страницы есть свой слой поиска
     (search.js из сборки) со своей разметкой, поэтому role/aria-selected
     доставляем любому .sr внутри #search-results, а не только своим. */
  function syncSearchAria() {
    if (!input) return;
    var items = results ? results.querySelectorAll(".sr") : [];
    for (var i = 0; i < items.length; i++) {
      if (!items[i].id) items[i].id = "sr-opt-" + i;
      if (items[i].getAttribute("role") !== "option") items[i].setAttribute("role", "option");
      items[i].setAttribute("aria-selected", i === sel ? "true" : "false");
    }
    var open = !!(overlay && overlay.classList.contains("on"));
    var cur = items[sel];
    input.setAttribute("aria-expanded", (open && cur) ? "true" : "false");
    if (open && cur) input.setAttribute("aria-activedescendant", cur.id);
    else input.removeAttribute("aria-activedescendant");
  }
  if (results && window.MutationObserver) {
    try {
      new MutationObserver(function () { syncSearchAria(); })
        .observe(results, { childList: true, subtree: true });
    } catch (e) {}
  }

  // Индекс поиска (233 КБ) нужен только при открытии окна: грузим его по первому вызову,
  // иначе он висит на каждой из 195 страниц и удваивает вес первой отрисовки.
  var indexLoading = false, indexPending = null;
  function indexUrl() {
    var s = doc.querySelector('script[src*="app.js"]');
    if (!s) return "assets/search.js";
    return s.getAttribute("src").replace(/app\.js(\?.*)?$/, "search.js$1");
  }
  function ensureIndex(cb) {
    if (window.ATLAS_INDEX) { cb(); return; }
    if (indexLoading) { indexPending = cb; return; }
    indexLoading = true;
    indexPending = cb;
    var sc = doc.createElement("script");
    sc.src = indexUrl();
    sc.onload = function () {
      idx = window.ATLAS_INDEX || [];  // render() держит ссылку на idx, её нужно обновить
      var f = indexPending; indexPending = null; indexLoading = false;
      if (typeof f === "function") f();
    };
    sc.onerror = function () {
      indexLoading = false;
      var f = indexPending; indexPending = null;
      var err = doc.getElementById("search-error");
      if (err) err.hidden = false;
      if (typeof f === "function") f();  // окно покажет «Ничего не найдено» вместо пустоты
    };
    doc.head.appendChild(sc);
  }
  /* M7: запоминаем, откуда открыли поиск (Ctrl+K), чтобы вернуть фокус туда,
     а не всегда на кнопку в шапке. Последний осмысленный фокус — на случай
     открытия с body. */
  var lastFocus = null;
  on(doc, "focusin", function (e) {
    var t = e.target;
    if (t && t !== doc.body && t !== doc.documentElement) lastFocus = t;
  }, true);

  var searchOpener = null;
  function openSearch() {
    if (!overlay) return;
    var a = doc.activeElement;
    if (a && a !== doc.body && a !== doc.documentElement) searchOpener = a;
    else if (lastFocus && doc.contains(lastFocus)) searchOpener = lastFocus;
    else searchOpener = doc.getElementById("search-open");
    overlay.classList.add("on");
    if (input) {
      input.value = "";
      input.setAttribute("aria-expanded", "false");
      try { input.focus(); } catch (e) {}
    }
    ensureIndex(function () { render(input ? input.value : ""); });
    setTimeout(function () {
      try { input.focus(); } catch (e) {}
      syncSearchAria();
    }, 10);
  }
  function closeSearch() {
    if (!overlay) return;
    overlay.classList.remove("on");
    if (input) {
      input.setAttribute("aria-expanded", "false");
      input.removeAttribute("aria-activedescendant");
    }
    var back = (searchOpener && doc.contains(searchOpener) && searchOpener.focus) ? searchOpener
      : doc.getElementById("search-open");
    if (back && typeof back.focus === "function") { try { back.focus(); } catch (e) {} }
    searchOpener = null;
  }

  // Повторить загрузку индекса: кнопка в окне поиска
  var retryBtn = doc.getElementById("search-retry");
  if (retryBtn) on(retryBtn, "click", function () {
    var err = doc.getElementById("search-error");
    if (err) err.hidden = true;
    ensureIndex(function () { render(input ? input.value : ""); });
  });

  /* Ловушка фокуса — одна на окно поиска и на модалку схемы (B2).
     Раньше перехват Tab проверял только overlay, и из модалки фокус уходил
     на страницу под оверлеем. */
  function visibleFocusables(box) {
    if (!box) return [];
    return Array.prototype.slice.call(
      box.querySelectorAll('a[href], button:not([disabled]), input, [tabindex]:not([tabindex="-1"])'))
      .filter(function (el) { return el.getClientRects().length > 0; });
  }
  on(doc, "keydown", function (e) {
    if (e.key !== "Tab") return;
    var box = (modal && modal.classList.contains("on")) ? modal
      : (overlay && overlay.classList.contains("on")) ? overlay : null;
    if (!box) return;
    var list = visibleFocusables(box);
    e.preventDefault();
    if (!list.length) return;
    var i = list.indexOf(doc.activeElement);
    var next = e.shiftKey ? (i <= 0 ? list.length - 1 : i - 1) : (i + 1) % list.length;
    try { list[next].focus(); } catch (err) {}
  }, true);

  var searchBtn = doc.getElementById("search-open");
  /* M3: на ≤760px текст кнопки скрыт display:none, и имя становится пустым. */
  if (searchBtn && !searchBtn.getAttribute("aria-label")) {
    searchBtn.setAttribute("aria-label", "Поиск по атласу");
  }
  if (input) {
    /* M2: связь «поле → список» и состояние раскрытия для AT. */
    if (!input.getAttribute("role")) input.setAttribute("role", "combobox");
    if (!input.getAttribute("aria-autocomplete")) input.setAttribute("aria-autocomplete", "list");
    if (!input.getAttribute("aria-controls")) input.setAttribute("aria-controls", "search-results");
    if (!input.getAttribute("aria-expanded")) input.setAttribute("aria-expanded", "false");
  }
  if (searchBtn) on(searchBtn, "click", openSearch);
  if (overlay) {
    on(overlay, "click", function (e) { if (e.target === overlay) closeSearch(); });
    on(doc, "keydown", function (e) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openSearch(); }
      if (e.key === "/" && doc.activeElement && doc.activeElement.tagName !== "INPUT") { e.preventDefault(); openSearch(); }
      if (!overlay.classList.contains("on")) return;
      var items = results ? results.querySelectorAll(".sr") : [];
      if (e.key === "Escape") { closeSearch(); }
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        if (!items.length) return;
        if (items[sel]) items[sel].classList.remove("sel");
        sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
        items[sel].classList.add("sel");
        items[sel].scrollIntoView({ block: "nearest" });
        syncSearchAria();
      }
      if (e.key === "Enter" && items[sel]) { window.location.href = items[sel].getAttribute("href"); }
    });
    if (input) on(input, "input", function () { render(input.value); });
  }

  /* Кнопка наверх */
  var topBtn = doc.createElement("button");
  topBtn.className = "icon-btn to-top";
  topBtn.title = "Наверх";
  topBtn.setAttribute("aria-label", "Наверх");
  topBtn.innerHTML = "↑";
  doc.body.appendChild(topBtn);
  on(topBtn, "click", function () { scrollToY(0, 420); });
  on(window, "scroll", function () {
    topBtn.classList.toggle("show", window.scrollY > 700);
  }, { passive: true });

  /* Кнопка «К макету» в крошках текущего модуля: плавный переход к макету
     с отступом под липкую шапку. Под reduce — мгновенный переход. */
  on(doc, "click", function (e) {
    var link = e.target.closest ? e.target.closest(".to-mock") : null;
    if (!link) return;
    var id = String(link.getAttribute("href") || "").replace(/^#/, "");
    var target = id ? doc.getElementById(id) : null;
    if (!target) return;
    e.preventDefault();
    var bar = doc.querySelector("header.topbar");
    var offset = (bar ? bar.getBoundingClientRect().height : 56) + 10;
    scrollToEl(target, 380, offset);
    try { if (history && history.replaceState) history.replaceState(null, "", "#" + id); } catch (err) {}
  }, true);

  /* Появление блоков при прокрутке отключено: скрывать контент до прокрутки —
     значит показывать пустую страницу, если скрипт не успел или упал.
     Блоки видны сразу, без анимации проявления. */
  var io = null;
  /* Страховка: если наблюдатель не успел (программная прокрутка, печать,
     отключённый IO), блоки всё равно проявляются по геометрии. */


  /* Подбор по задаче: панели собраны статически, скрипт только переключает их.
     Индекс поиска грузится лениво, и опираться на него здесь нельзя. */
  var wizard = doc.getElementById("wizard");
  if (wizard) {
    var qbox = wizard.querySelector(".wizard-q");
    var panes = wizard.querySelectorAll(".wizard-pane");
    var show = function (key) {
      qbox.querySelectorAll("button").forEach(function (b) {
        var on_ = b.dataset.k === key;
        b.classList.toggle("on", on_);
        b.setAttribute("aria-pressed", on_ ? "true" : "false");
      });
      panes.forEach(function (p) { p.hidden = p.dataset.k !== key; });
    };
    qbox.querySelectorAll("button").forEach(function (b) {
      on(b, "click", function () { show(b.dataset.k); });
    });
    var firstBtn = qbox.querySelector("button");
    if (firstBtn) show(firstBtn.dataset.k);
  }

  /* Фильтр таблицы модулей */
  var table = doc.getElementById("modules-table");
  if (table) {
    var chips = doc.querySelectorAll("[data-filter]");
    chips.forEach(function (c) {
      on(c, "click", function () {
        chips.forEach(function (x) { x.classList.remove("on"); });
        c.classList.add("on");
        var f = c.dataset.filter;
        table.querySelectorAll("tbody tr").forEach(function (tr) {
          tr.style.display = (f === "all" || tr.dataset.g === f) ? "" : "none";
        });
      });
    });
    var box = doc.getElementById("table-search");
    if (box) on(box, "input", function () {
      var q = norm(box.value);
      table.querySelectorAll("tbody tr").forEach(function (tr) {
        tr.style.display = norm(tr.textContent).indexOf(q) >= 0 ? "" : "none";
      });
    });
  }

  /* ------------------------------------------------------------------ */
  /* Публичный минимум для проверок (только ATLAS_*)                    */
  /* ------------------------------------------------------------------ */
  try {
    window.ATLAS_UI = {
      anchors: ANCHOR_WORDS.length + ANCHOR_UNITS.length,
      anchorSpans: anchorCount,
      soundOn: function () { return soundOn; },
      openDiagram: openDiagram,
      closeDiagram: closeModal
    };
  } catch (e) {}
})();

/* Макет Workbench: клик по ячейке открывает боковую панель с объяснением. */
(function () {
  "use strict";
  var mock = document.getElementById("wb-mock");
  var side = document.getElementById("wb-side");
  var data = window.ATLAS_WB_CELLS;
  if (!mock || !side || !data) return;
  var titleEl = side.querySelector(".wb-side-title");
  var bodyEl = side.querySelector(".wb-side-body");
  var closeEl = side.querySelector(".wb-side-close");

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  // панель — регион с именем, ячейки объявляют состояние; фокус уходит в панель и возвращается
  var lastBtn = null;
  side.setAttribute("role", "region");
  if (titleEl && !titleEl.id) titleEl.id = "wb-side-title";
  if (titleEl) side.setAttribute("aria-labelledby", titleEl.id);
  Array.prototype.forEach.call(mock.querySelectorAll(".wb-cell"), function (b) {
    b.setAttribute("aria-expanded", "false");
    b.setAttribute("aria-controls", "wb-side");
  });
  function syncExpanded(activeId) {
    Array.prototype.forEach.call(mock.querySelectorAll(".wb-cell"), function (b) {
      b.setAttribute("aria-expanded", String(b.getAttribute("data-cell") === activeId));
    });
  }

  function open(cid) {
    var c = data[cid];
    if (!c) return;
    titleEl.textContent = c.name + (c.state ? " · " + c.state : "");
    var checks = (c.check || []).map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("");
    bodyEl.innerHTML = '<p class="small">' + esc(c.what) + "</p>" +
      (checks ? '<div class="small muted" style="margin-top:8px">Что проверять</div>' +
        '<ul class="clean ok small">' + checks + "</ul>" : "");
    side.hidden = false;
    mock.classList.add("has-side");
    Array.prototype.forEach.call(mock.querySelectorAll(".wb-cell"), function (b) {
      b.classList.toggle("is-active", b.getAttribute("data-cell") === cid);
    });
    syncExpanded(cid);
    if (closeEl) { try { closeEl.focus(); } catch (e) {} }
  }

  function close() {
    side.hidden = true;
    mock.classList.remove("has-side");
    Array.prototype.forEach.call(mock.querySelectorAll(".wb-cell"), function (b) {
      b.classList.remove("is-active");
    });
    syncExpanded(null);
    if (lastBtn && lastBtn.isConnected) { try { lastBtn.focus(); } catch (e) {} }
  }

  Array.prototype.forEach.call(mock.querySelectorAll(".wb-cell"), function (btn) {
    btn.addEventListener("click", function () {
      var cid = btn.getAttribute("data-cell");
      lastBtn = btn;
      if (side.hidden || !btn.classList.contains("is-active")) open(cid);
      else close();
    });
  });
  if (closeEl) closeEl.addEventListener("click", close);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !side.hidden) close();
  });
})();

/* ------------------------------------------------------------------ */
/* Режим «Коротко / Полностью»                                        */
/* Коротко = сводка, входы/выходы и ограничения; физика, схемы,       */
/* пошаговый гайд и примеры скрыты. Работает только на страницах      */
/* модулей (body[data-product]), общие страницы не задевает.          */
/* ------------------------------------------------------------------ */
(function () {
  "use strict";

  var KEY = "atlas-brief";
  var ROOT = document.documentElement;
  var body = document.body;
  if (!body) return;

  /* В разметке модулей body[data-product] не проставлен — выводим продукт
     из пути /modules/<product>/..., чтобы правила не срабатывали на
     index.html, products/, practice.html и прочих общих страницах. */
  try {
    if (!body.getAttribute("data-product")) {
      var mm = (location.pathname || "").replace(/\\/g, "/").match(/\/modules\/([^\/]+)\//);
      if (mm) body.setAttribute("data-product", mm[1]);
    }
  } catch (e) {}

  var CSS = [
    "html.short-mode body[data-product] .diagram-wrap,",
    "html.short-mode body[data-product] figure.diagram,",
    "html.short-mode body[data-product] .guide,",
    "html.short-mode body[data-product] .ribbon-block,",
    "html.short-mode body[data-product] .winmock,",
    "html.short-mode body[data-product] .rb-route,",
    "html.short-mode body[data-product] .practice-for-module,",
    "html.short-mode body[data-product] .deep-section,",
    "html.short-mode body[data-product] .explain,",
    "html.short-mode body[data-product] .protocols-link,",
    "html.short-mode body[data-product] .brief-orphan,",
    "html.short-mode body[data-product] .brief-hide{display:none!important}",
    /* «Когда нельзя» — критичное предупреждение, в коротком режиме остаётся;
       скрывается только «Когда брать» (good), сетка становится в одну колонку. */
    "html.short-mode body[data-product] .two-col{grid-template-columns:1fr}",
    "html.short-mode body[data-product] .two-col .panel.good{display:none}"
  ].join("\n");

  /* Блоки «Практика» и «Пример» (разбор с числами) помечаются классом
     brief-hide: своего класса в разметке у них нет, только H2. */
  function tagPractice() {
    try {
      var main = document.querySelector("main");
      if (!main) return;
      var kids = Array.prototype.slice.call(main.children);
      var hide = false;
      for (var i = 0; i < kids.length; i++) {
        var el = kids[i];
        if (el.tagName === "H2") {
          hide = /^(практика|пример)$/i.test((el.textContent || "").trim()) && el.id !== "fit";
          if (hide) el.classList.add("brief-hide");
          continue;
        }
        if (hide && el.tagName !== "SCRIPT") el.classList.add("brief-hide");
      }
    } catch (e) {}
  }

  function ensureStyle() {
    try {
      if (document.getElementById("short-mode-css")) return;
      var st = document.createElement("style");
      st.id = "short-mode-css";
      st.appendChild(document.createTextNode(CSS));
      (document.head || ROOT).appendChild(st);
    } catch (e) {}
  }

  var btn = null;

  function paintBtn(on) {
    if (!btn) return;
    btn.setAttribute("aria-pressed", on ? "true" : "false");
    btn.setAttribute("data-mode", on ? "short" : "full");
    btn.textContent = on ? "Коротко" : "Полностью";
  }

  function apply(on) {
    try {
      if (on) ROOT.classList.add("short-mode");
      else ROOT.classList.remove("short-mode");
    } catch (e) {}
    paintBtn(on);
    sweepHeadings();
  }

  /* Заголовки, у которых весь блок оказался скрыт, убираем — иначе в
     коротком режиме висят пункты «Пример» и «Как это выглядит» без тела. */
  function sweepHeadings() {
    try {
      var main = document.querySelector("main");
      if (!main) return;
      var kids = Array.prototype.slice.call(main.children);
      var on = ROOT.classList.contains("short-mode");
      for (var i = 0; i < kids.length; i++) {
        var el = kids[i];
        if (el.tagName !== "H2") continue;
        if (!on) { el.classList.remove("brief-orphan"); continue; }
        var hasVisible = false;
        for (var j = i + 1; j < kids.length; j++) {
          var nx = kids[j];
          if (nx.tagName === "H2") break;
          if (nx.tagName === "SCRIPT" || nx.tagName === "STYLE") continue;
          var d = "";
          try { d = window.getComputedStyle(nx).display; } catch (e2) { d = "block"; }
          if (d !== "none") { hasVisible = true; break; }
        }
        if (hasVisible) el.classList.remove("brief-orphan");
        else el.classList.add("brief-orphan");
      }
    } catch (e) {}
  }

  function saved() {
    try { return localStorage.getItem(KEY) === "1"; } catch (e) { return false; }
  }

  function persist(on) {
    try { localStorage.setItem(KEY, on ? "1" : "0"); } catch (e) {}
  }

  function build() {
    /* переключатель — только там, где есть что сворачивать */
    if (!body.getAttribute("data-product")) return false;
    if (document.getElementById("brief-toggle")) {
      btn = document.getElementById("brief-toggle");
      return true;
    }
    var host = document.querySelector(".top-actions");
    if (!host) return false;
    btn = document.createElement("button");
    btn.type = "button";
    btn.id = "brief-toggle";
    btn.className = "icon-btn brief-toggle";
    btn.title = "Коротко: сводка, входы и ограничения; Полностью: физика и примеры";
    btn.setAttribute("aria-pressed", "false");
    btn.style.cssText = "font-size:12px;padding:0 9px;height:28px;white-space:nowrap";
    btn.addEventListener("click", function () {
      var on = !ROOT.classList.contains("short-mode");
      apply(on);
      persist(on);
    });
    /* первым, перед бейджами */
    host.insertBefore(btn, host.firstChild);
    return true;
  }

  function init() {
    if (!body.getAttribute("data-product")) return false;
    ensureStyle();
    build();
    tagPractice();
    apply(saved());
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
  /* состояние применяем сразу, чтобы не мигало полной страницей */
  if (body.getAttribute("data-product")) {
    ensureStyle();
    if (saved()) apply(true);
  }
})();

/* ------------------------------------------------------------------ */
/* Игра в шапке: ширина считается по фактической геометрии             */
/* ------------------------------------------------------------------ */
(function () {
  "use strict";

  /* Зона игры стоит в шапке абсолютно и занимает ровно промежуток между
     ближайшими к центру интерактивными элементами слева и справа. Ширина
     не задаётся в CSS: её каждый раз даёт getBoundingClientRect, поэтому
     игра не налезает на крошки и не выходит за шапку по высоте. */
  var strip = document.querySelector("[data-fid-strip]");
  if (!strip) return;
  var header = strip.closest("header") || document.querySelector("header.topbar");
  if (!header) return;
  var raf = 0;

  function layout() {
    raf = 0;
    try {
      var hb = header.getBoundingClientRect();
      var cx = hb.left + hb.width / 2;
  /* Левая граница и правая кнопка — снаружи зоны, поэтому берём только те
     элементы, которые видны: скрытый «К макету» (opacity 0, pointer-events
     none) иначе считался бы ближайшим справа и зона схлопывалась в ноль. */
      var nodes = header.querySelectorAll("a, button, input, .crumbs > span, .top-actions > *");
      var left = null, right = null;
      for (var i = 0; i < nodes.length; i++) {
        var el = nodes[i];
        if (strip.contains(el)) continue;
        if (el.closest && el.closest(".to-mock")) continue;
        var cs = window.getComputedStyle(el);
        if (cs.display === "none" || cs.visibility === "hidden") continue;
        if (cs.pointerEvents === "none" || parseFloat(cs.opacity) === 0) continue;
        var b = el.getBoundingClientRect();
        if (!b.width || b.height === 0) continue;
        if (b.bottom < hb.top + 2 || b.top > hb.bottom - 2) continue;
        var mid = b.left + b.width / 2;
        if (mid < cx) {
          if (!left || b.right > left.right) left = b;
        } else {
          if (!right || b.left < right.left) right = b;
        }
      }
      if (!left || !right || hb.width < 900) {
        strip.hidden = true;
        return;
      }
      var x = left.right + 10;
      var w = Math.floor(right.left - 10 - x);
      if (w < 170) { strip.hidden = true; return; }
      strip.hidden = false;
      strip.style.left = Math.round(x - hb.left) + "px";
      strip.style.width = w + "px";
      strip.style.height = "44px";
      /* Канвасу задаём размер явно: смена размера родителя не всегда доходит
         до ResizeObserver холста, и игра остаётся размечанной под 0 px. */
      var cv = strip.querySelector("canvas");
      if (cv) {
        var cw = Math.max(80, w - 2) + "px";
        if (cv.style.width !== cw) cv.style.width = cw;
        if (cv.style.height !== "42px") cv.style.height = "42px";
      }
    } catch (e) { strip.hidden = true; }
  }

  function schedule() {
    if (raf) return;
    raf = window.requestAnimationFrame ? window.requestAnimationFrame(layout) : setTimeout(layout, 16);
    setTimeout(function () { if (raf) layout(); }, 60);
  }

  layout();                 /* сразу: rAF не срабатывает в фоновой вкладке */
  schedule();
  window.addEventListener("resize", schedule, { passive: true });
  window.addEventListener("load", schedule);
  if (document.fonts && document.fonts.ready && document.fonts.ready.then) {
    document.fonts.ready.then(schedule);
  }
  if (window.ResizeObserver) {
    try { new ResizeObserver(schedule).observe(header); } catch (e) {}
  }
})();

/* ------------------------------------------------------------------ */
/* Пауза фиджетов: невидимая вкладка и уход канваса из вида            */
/* ------------------------------------------------------------------ */
(function () {
  "use strict";

  var canvases = [];
  var OPS = ["fillRect", "clearRect", "drawImage", "fill", "stroke", "fillText", "strokeText", "putImageData"];

  /* Фиджет-скрипты (fidget-*.js) крутят собственный rAF без проверки
     видимости. Оборачиваем рисующие методы его же 2d-контекста: пока на
     канвасе стоит data-paused="1", кадр пропускается целиком, а накопления
     путей/таймеров нет — beginPath и прочая геометрия продолжают работать. */
  function guard(canvas) {
    try {
      if (canvas.__atlasPauseGuard) return;
      var ctx = canvas.getContext && canvas.getContext("2d");
      if (!ctx) return;
      canvas.__atlasPauseGuard = true;
      for (var i = 0; i < OPS.length; i++) {
        (function (name) {
          var orig = ctx[name];
          if (typeof orig !== "function") return;
          ctx[name] = function () {
            if (canvas.dataset && canvas.dataset.paused === "1") return;
            return orig.apply(ctx, arguments);
          };
        })(OPS[i]);
      }
    } catch (e) {}
  }

  function collect() {
    var found = document.querySelectorAll(".fid-zone canvas, .fidget canvas, canvas[data-fid]");
    canvases = [];
    for (var i = 0; i < found.length; i++) {
      guard(found[i]);
      canvases.push(found[i]);
    }
  }

  function inView(c) {
    try {
      var r = c.getBoundingClientRect();
      var h = window.innerHeight || 0;
      var w = window.innerWidth || 0;
      return r.bottom > 0 && r.top < h && r.right > 0 && r.left < w;
    } catch (e) { return true; }
  }

  function setPaused(c, on) {
    try {
      var next = on ? "1" : "0";
      if (c.dataset.paused !== next) c.dataset.paused = next;
    } catch (e) {}
  }

  function sync() {
    var hidden = document.hidden === true || document.visibilityState === "hidden";
    for (var i = 0; i < canvases.length; i++) {
      setPaused(canvases[i], hidden ? true : !inView(canvases[i]));
    }
  }

  var lastScroll = 0;
  function onScroll() {
    var t = Date.now();
    if (t - lastScroll < 120) return;
    lastScroll = t;
    sync();
  }

  document.addEventListener("visibilitychange", function () {
    if (document.hidden === true) {
      /* уходя со вкладки — фиксируем паузу всем канвасам */
      for (var i = 0; i < canvases.length; i++) setPaused(canvases[i], true);
    } else {
      sync();
    }
  });
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll, { passive: true });
  window.addEventListener("pageshow", function () { collect(); sync(); });

  collect();
  sync();
})();

/* «Вы недавно смотрели»: запоминаем открытые модули и показываем их на главной.
   Пишем только путь и заголовок — без параметров и данных пользователя. */
(function () {
  var KEY = "atlas-recent";
  var LIMIT = 6;

  function read() {
    try {
      var v = JSON.parse(localStorage.getItem(KEY) || "[]");
      return Array.isArray(v) ? v : [];
    } catch (e) { return []; }
  }

  function write(list) {
    try { localStorage.setItem(KEY, JSON.stringify(list.slice(0, LIMIT))); } catch (e) {}
  }

  var path = location.pathname;
  var m = path.match(/\/modules\/([^/]+)\/([^/]+)\.html$/);
  if (m) {
    var h1 = document.querySelector("h1");
    var entry = {
      href: "modules/" + m[1] + "/" + m[2] + ".html",
      title: (h1 ? h1.textContent : m[2]).trim().slice(0, 80),
      product: m[1],
      ts: Date.now()
    };
    var list = read().filter(function (x) { return x && x.href !== entry.href; });
    list.unshift(entry);
    write(list);
  }

  var host = document.getElementById("recent");
  if (!host) return;
  var items = read().filter(function (x) { return x && x.href; });
  if (!items.length) { host.hidden = true; return; }
  var html = items.slice(0, 4).map(function (x) {
    return '<a class="recent-card" href="' + x.href.replace(/"/g, "") + '">' +
      '<span class="recent-prod">' + (x.product || "") + '</span>' +
      '<span class="recent-title">' + (x.title || "").replace(/[<>&]/g, "") + '</span></a>';
  }).join("");
  host.innerHTML = '<div class="recent-head">Вы недавно смотрели</div><div class="recent-row">' + html + "</div>";
  host.hidden = false;
})();

/* Вкладки на главной: подбор (pk) и макеты (mk) — независимые группы */
(function () {
  function group(el) { return el.hasAttribute("data-pk") ? "pk" : "mk"; }
  function key(el) { return el.getAttribute("data-pk") || el.getAttribute("data-mk"); }
  function show(g, k) {
    var tabs = document.querySelectorAll(".pk-tab");
    for (var i = 0; i < tabs.length; i++) {
      if (group(tabs[i]) !== g) continue;
      var on = key(tabs[i]) === k;
      tabs[i].classList.toggle("on", on);
      tabs[i].setAttribute("aria-selected", on ? "true" : "false");
    }
    var panes = document.querySelectorAll(".pk-pane, .mk-pane");
    for (var j = 0; j < panes.length; j++) {
      if (group(panes[j]) !== g) continue;
      panes[j].hidden = key(panes[j]) !== k;
    }
  }
  var tabs = document.querySelectorAll(".pk-tab");
  for (var i = 0; i < tabs.length; i++) {
    (function (t) {
      t.addEventListener("click", function () { show(group(t), key(t)); });
      t.addEventListener("keydown", function (e) {
        if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
        e.preventDefault();
        var same = [];
        for (var n = 0; n < tabs.length; n++) if (group(tabs[n]) === group(t)) same.push(tabs[n]);
        var idx = same.indexOf(t);
        var next = same[(idx + (e.key === "ArrowRight" ? 1 : -1) + same.length) % same.length];
        next.focus();
        show(group(next), key(next));
      });
    })(tabs[i]);
  }
})();

/* ------------------------------------------------------------------ */
/* Гид по макету: пошаговый тур с прожектором по элементам окна        */
/* ------------------------------------------------------------------ */
(function () {
  "use strict";
  var doc = document;
  var REDUCED = false;
  try { REDUCED = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches); } catch (e) {}

  var STEP_HINT = {
    "uw-tree": ["Дерево модели", "Иерархия расчёта сверху вниз: геометрия, материалы, граничные условия, результаты. Выбор узла меняет панель свойств."],
    "uw-repo": ["Репозиторий узлов", "Библиотека узлов по категориям: поиск сверху, перетаскивание в рабочее поле."],
    "uw-flow": ["Рабочее поле workflow", "Узлы соединены потоками данных. Зелёный огонёк — узел выполнен, жёлтый — настроен, красный — требует настройки."],
    "uw-view": ["Графическое поле", "Модель или результат в объёме: вращение, масштаб, выбор грани или тела."],
    "uw-layers": ["Менеджер слоёв", "Слои платы: медные, шелкография, край платы. Видимость и активный слой переключаются здесь."],
    "uw-details": ["Панель свойств", "Параметры выделенного объекта: размеры, материал, допуски. Правка здесь меняет модель."],
    "uw-console": ["Консоль сообщений", "Что выполнил решатель, где предупреждения и ошибки. Сюда смотрят при расхождении результата."],
    "uw-status": ["Строка состояния", "Готовность, единицы измерения и счётчики: короткий ответ на вопрос, что сейчас с расчётом."],
    "uw-pane": ["Панель проекта", "Состав проекта: схемы, платы, модели. Двойной щелчок открывает файл в рабочем поле."],
    "uw-doctabs": ["Вкладки документов", "Открытые документы окна: у каждого свой крестик закрытия. Активная вкладка подсвечена."],
    "uw-toolrow": ["Строка инструментов", "Быстрые действия документа: фильтр, добавление материала, обновление источника данных."],
    "uw-sheet": ["Таблица данных", "Таблица окна: строки — объекты, столбцы — источник и описание. Ширина столбцов задана по содержимому."],
    "uw-stack": ["Сцена узлов", "Рабочая сцена: узлы расчёта соединены связями, параметры задаются в панели справа."],
    "uw-rtools": ["Инструменты черчения", "Вертикальная панель редактора: дорожка, переходное отверстие, полигон, размер, текст."],
    "uw-layers": ["Менеджер слоёв", "Слои платы: медные, шелкография, край платы. Активный слой подсвечен, видимость переключается здесь."]
  };
  var GROUP_HINT = {
    "file": "Файл: создание, открытие, сохранение, экспорт.",
    "edit": "Правка: отмена, копирование, вставка, поиск.",
    "view": "Вид: масштаб, слои, панели, режимы отображения.",
    "solve": "Решение: запуск расчёта и настройки решателя.",
    "mesh": "Сетка: генерация, размеры, качество.",
    "selection": "Выбор: именованные наборы и фильтры выбора.",
    "results": "Результаты: напряжения, деформации, отчёты.",
    "prepare": "Подготовка: геометрия, материалы, контакты.",
    "define": "Определение: граничные условия и нагрузки.",
    "place": "Размещение: компоненты, дорожки, полигоны.",
    "route": "Трассировка: дорожки и переходные отверстия.",
    "inspect": "Проверка: правила проектирования и отчёты.",
    "run": "Запуск: выполнение workflow и его частей.",
    "help": "Справка и горячие клавиши."
  };

  function vis(el) {
    if (!el) return false;
    var cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden") return false;
    var b = el.getBoundingClientRect();
    return b.width > 8 && b.height > 6;
  }

  function label(el) {
    return (el.textContent || "").replace(/\s+/g, " ").trim();
  }

  function buildSteps(uw) {
    var steps = [];
    var push = function (el, title, text) {
      if (!vis(el)) return;
      if (!title || !text) return;
      steps.push({ el: el, title: title, text: text });
    };
    var title = uw.querySelector(".uw-title");
    if (title) {
      var name = label(title).replace(/\u043c\u0430\u043a\u0435\u0442/ig, "").trim();
      push(title, "\u041e\u043a\u043d\u043e \u043c\u043e\u0434\u0443\u043b\u044f", "\u00ab" + (name || "\u041e\u043a\u043d\u043e \u043f\u0440\u043e\u0433\u0440\u0430\u043c\u043c\u044b") + "\u00bb \u2014 \u0437\u0430\u0433\u043e\u043b\u043e\u0432\u043e\u043a \u043f\u043e\u043a\u0430\u0437\u044b\u0432\u0430\u0435\u0442, \u043a\u0430\u043a\u043e\u0439 \u043f\u0440\u043e\u0434\u0443\u043a\u0442, \u0432\u0435\u0440\u0441\u0438\u044f \u0438 \u0440\u0430\u0437\u0434\u0435\u043b \u043e\u0442\u043a\u0440\u044b\u0442\u044b. \u041f\u043b\u0430\u0448\u043a\u0430 \u00ab\u043c\u0430\u043a\u0435\u0442\u00bb \u043e\u0442\u0434\u0435\u043b\u044f\u0435\u0442 \u0441\u0445\u0435\u043c\u0443 \u043e\u0442 \u0441\u043d\u0438\u043c\u043a\u0430 \u0440\u0435\u0430\u043b\u044c\u043d\u043e\u0433\u043e \u044d\u043a\u0440\u0430\u043d\u0430.");
    }
    var menu = uw.querySelector(".uw-menubar") || uw.querySelector(".uw-tabsline");
    if (menu) push(menu, "\u0421\u0442\u0440\u043e\u043a\u0430 \u043c\u0435\u043d\u044e", "\u041a\u043e\u043c\u0430\u043d\u0434\u044b \u0432\u0435\u0440\u0445\u043d\u0435\u0433\u043e \u0443\u0440\u043e\u0432\u043d\u044f: \u0444\u0430\u0439\u043b, \u043f\u0440\u0430\u0432\u043a\u0430, \u0432\u0438\u0434. \u0422\u043e, \u0447\u0442\u043e \u043d\u0435 \u0432\u044b\u043d\u0435\u0441\u0435\u043d\u043e \u043d\u0430 \u043b\u0435\u043d\u0442\u0443, \u0436\u0438\u0432\u0451\u0442 \u0437\u0434\u0435\u0441\u044c.");
    var tab = uw.querySelector(".uw-tab.on") || uw.querySelector(".uw-tab");
    if (tab) push(tab, "\u041b\u0435\u043d\u0442\u0430: \u0432\u043a\u043b\u0430\u0434\u043a\u0430 \u00ab" + label(tab) + "\u00bb", "\u0412\u043a\u043b\u0430\u0434\u043a\u0438 \u0434\u0435\u043b\u044f\u0442 \u043a\u043e\u043c\u0430\u043d\u0434\u044b \u043f\u043e \u044d\u0442\u0430\u043f\u0430\u043c \u0440\u0430\u0431\u043e\u0442\u044b. \u041e\u0442\u043a\u0440\u044b\u0442\u0430 \u0442\u0430, \u0447\u0442\u043e \u043d\u0443\u0436\u043d\u0430 \u043d\u0430 \u0442\u0435\u043a\u0443\u0449\u0435\u043c \u0448\u0430\u0433\u0435.");
    var groups = uw.querySelectorAll(".uw-groups > .uw-group");
    for (var i = 0; i < groups.length && i < 3; i++) {
      var g = groups[i];
      var gname = label(g.querySelector(".uw-glabel") || g);
      var key = gname.toLowerCase().replace(/[^a-z\u0430-\u044f\u0451 ]/g, "").trim();
      var hint = GROUP_HINT[key] || ("\u041a\u043e\u043c\u0430\u043d\u0434\u044b \u0440\u0430\u0437\u0434\u0435\u043b\u0430 \u00ab" + gname + "\u00bb: \u0442\u043e, \u0447\u0442\u043e \u0434\u0435\u043b\u0430\u044e\u0442 \u043d\u0430 \u044d\u0442\u043e\u043c \u044d\u0442\u0430\u043f\u0435.");
      push(g, "\u0413\u0440\u0443\u043f\u043f\u0430 \u00ab" + gname + "\u00bb", hint);
    }
    /* Панели с заголовком: имя шага берём из самого окна (в Engineering Data это
       «Outline of Schematic A2: Engineering Data», а не общее «Панель проекта»). */
    var paneText = function (h) {
      if (/Outline|Structure|Tree|Toolbox|Nodes|Modules|Wizards/i.test(h)) {
        return "Иерархия модели или каталог элементов: выбор строки меняет состав полей справа.";
      }
      if (/Properties|Details|Options|Selection|Task Page|Layers|Sources|Favorites|Templates/i.test(h)) {
        return "Свойства или списки выделенного: значения, единицы, режимы и видимость.";
      }
      if (/Message|Console|Log/i.test(h)) {
        return "Журнал окна: что выполнилось, где предупреждения.";
      }
      return "Панель окна «" + h + "».";
    };
    var paneNodes = uw.querySelectorAll(
      ".uw-pane, .uw-layers, .uw-toolbox, .uw-repo, .uw-appearance, .uw-details, .uw-flow, .uw-view");
    var paneSeen = 0;
    for (var pi = 0; pi < paneNodes.length && paneSeen < 5; pi++) {
      var pe = paneNodes[pi];
      if (!vis(pe)) continue;
      var hEl = pe.querySelector(":scope > .uw-pane-h");
      var hName = hEl ? label(hEl) : "";
      if (!hName) continue;
      push(pe, "Панель «" + hName + "»", paneText(hName));
      paneSeen++;
    }
    ["uw-doctabs", "uw-toolrow", "uw-rtools", "uw-console", "uw-status"].forEach(function (cls) {
      var el = uw.querySelector("." + cls);
      if (!el) return;
      var h = STEP_HINT[cls];
      if (h) push(el, h[0], h[1]);
    });
    return steps.slice(0, 12);
  }

  function Tour(uw) {
    var steps = buildSteps(uw);
    if (steps.length < 3) return null;
    var spot = doc.createElement("div");
    spot.className = "uw-spot" + (REDUCED ? "" : " pulse");
    var card = doc.createElement("div");
    card.className = "uw-tour-card";
    card.setAttribute("role", "dialog");
    card.setAttribute("aria-live", "polite");
    card.setAttribute("aria-label", "\u0413\u0438\u0434 \u043f\u043e \u043c\u0430\u043a\u0435\u0442\u0443");
    card.innerHTML = "<h4></h4><p></p><div class=\"uw-tour-foot\">" +
      "<span class=\"uw-tour-n\"></span>" +
      "<button type=\"button\" data-prev>\u041d\u0430\u0437\u0430\u0434</button>" +
      "<button type=\"button\" data-next class=\"accent\">\u0414\u0430\u043b\u044c\u0448\u0435</button>" +
      "<button type=\"button\" data-close aria-label=\"\u0417\u0430\u043a\u0440\u044b\u0442\u044c \u0433\u0438\u0434\">\u00d7</button></div>";
    var i = 0, raf = 0, open = false;
    var h4 = card.querySelector("h4"), p = card.querySelector("p"), n = card.querySelector(".uw-tour-n");
    var prev = card.querySelector("[data-prev]"), next = card.querySelector("[data-next]");
    /* Затемнение и рамка — два неподвижных слоя во весь экран. Положение цели
       задаётся clip-path с дыркой/рамкой: ни left/top, ни width/height, ни
       анимация не меняются, поэтому layout shift за тур = 0. */
    var dim = doc.createElement("div");
    dim.className = "uw-dim";
    dim.setAttribute("aria-hidden", "true");

    function place() {
      var st = steps[i];
      if (!st) return;
      var b = st.el.getBoundingClientRect();
      var pad = 6;
      var x = Math.max(0, b.left - pad), y = Math.max(0, b.top - pad);
      var w = b.width + pad * 2, h = b.height + pad * 2;
      var vw = window.innerWidth, vh = window.innerHeight;
      dim.style.clipPath = "polygon(evenodd, 0 0, " + vw + "px 0, " + vw + "px " + vh + "px, 0 " +
        vh + "px, 0 0, " + x + "px " + y + "px, " + (x + w) + "px " + y + "px, " + (x + w) +
        "px " + (y + h) + "px, " + x + "px " + (y + h) + "px, " + x + "px " + y + "px)";
      spot.style.clipPath = "polygon(evenodd, " + x + "px " + y + "px, " + (x + w) + "px " + y +
        "px, " + (x + w) + "px " + (y + h) + "px, " + x + "px " + (y + h) + "px, " + x + "px " + y +
        "px, " + (x + 2) + "px " + (y + 2) + "px, " + (x + 2) + "px " + (y + h - 2) + "px, " +
        (x + w - 2) + "px " + (y + h - 2) + "px, " + (x + w - 2) + "px " + (y + 2) + "px, " +
        (x + 2) + "px " + (y + 2) + "px)";
    }

    /* Прокрутка — только если цель не помещается в окно между липким хедером
       и плашкой гида. Цель во вьюпорте: scrollY не трогаем совсем. */
    function reveal(st) {
      var b = st.el.getBoundingClientRect();
      var head = 64, foot = 128;
      var top = head, bottom = window.innerHeight - foot;
      if (b.top >= top && b.bottom <= bottom) return false;
      var room = Math.max(120, bottom - top);
      var y = window.scrollY + b.top - top - Math.max(0, (room - b.height) / 2);
      y = Math.max(0, y);
      try { window.scrollTo({ top: y, behavior: REDUCED ? "auto" : "smooth" }); }
      catch (e) { window.scrollTo(0, y); }
      return true;
    }

    function show(k) {
      i = Math.max(0, Math.min(steps.length - 1, k));
      var st = steps[i];
      h4.textContent = st.title;
      p.textContent = st.text;
      n.textContent = "\u0448\u0430\u0433 " + (i + 1) + " \u0438\u0437 " + steps.length;
      prev.disabled = i === 0;
      next.textContent = i === steps.length - 1 ? "\u0413\u043e\u0442\u043e\u0432\u043e" : "\u0414\u0430\u043b\u044c\u0448\u0435";
      if (!open) return;
      reveal(st);
      place();
      setTimeout(place, 320);
      setTimeout(place, 640);
    }

    function onScroll() {
      if (!open || raf) return;
      raf = requestAnimationFrame(function () { raf = 0; place(); });
    }

    function close() {
      if (!open) return;
      open = false;
      spot.remove(); card.remove(); dim.remove();
      window.removeEventListener("scroll", onScroll, true);
      window.removeEventListener("resize", onScroll);
      doc.removeEventListener("keydown", onKey, true);
    }

    function onKey(e) {
      if (!open) return;
      if (e.key === "Escape") { e.preventDefault(); close(); }
      else if (e.key === "ArrowRight") { e.preventDefault(); if (i < steps.length - 1) show(i + 1); else close(); }
      else if (e.key === "ArrowLeft") { e.preventDefault(); show(i - 1); }
    }

    function start() {
      if (open) return;
      open = true;
      doc.body.appendChild(dim);
      doc.body.appendChild(spot);
      doc.body.appendChild(card);
      window.addEventListener("scroll", onScroll, true);
      window.addEventListener("resize", onScroll);
      doc.addEventListener("keydown", onKey, true);
      show(0);
      next.focus();
    }

    next.addEventListener("click", function () { if (i < steps.length - 1) show(i + 1); else close(); });
    prev.addEventListener("click", function () { show(i - 1); });
    card.querySelector("[data-close]").addEventListener("click", close);
    doc.addEventListener("visibilitychange", function () { if (doc.hidden) close(); });
    return { start: start, steps: steps.length };
  }

  function mount() {
    var mocks = doc.querySelectorAll(".uw");
    for (var k = 0; k < mocks.length; k++) {
      (function (uw) {
        var title = uw.querySelector(".uw-title");
        if (!title || title.querySelector(".uw-tour-btn")) return;
        var btn = doc.createElement("button");
        btn.type = "button";
        btn.className = "uw-tour-btn";
        btn.textContent = "\u0413\u0438\u0434";
        btn.setAttribute("aria-label", "\u041f\u0440\u043e\u0432\u0435\u0441\u0442\u0438 \u043f\u043e \u044d\u043b\u0435\u043c\u0435\u043d\u0442\u0430\u043c \u043c\u0430\u043a\u0435\u0442\u0430");
        btn.title = "\u041f\u043e\u0448\u0430\u0433\u043e\u0432\u044b\u0439 \u0433\u0438\u0434 \u043f\u043e \u043c\u0430\u043a\u0435\u0442\u0443";
        var badge = title.querySelector(".uw-mock");
        if (badge) title.insertBefore(btn, badge); else title.appendChild(btn);
        btn.addEventListener("click", function () {
          var t = Tour(uw);
          if (!t) {
            btn.disabled = true;
            btn.title = "\u0413\u0438\u0434 \u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\u0435\u043d: \u0432 \u043c\u0430\u043a\u0435\u0442\u0435 \u043c\u0435\u043d\u044c\u0448\u0435 \u0442\u0440\u0451\u0445 \u044d\u043b\u0435\u043c\u0435\u043d\u0442\u043e\u0432";
            return;
          }
          btn.setAttribute("data-steps", String(t.steps));
          t.start();
        });
      })(mocks[k]);
    }
  }

  if (doc.readyState === "loading") doc.addEventListener("DOMContentLoaded", mount);
  else mount();
})();

/* ------------------------------------------------------------------ */
/* Лента макета: вкладки переключают наборы групп                      */
/* Перенос функции старого компонента (tm-tabs) в окно-макет: наборы    */
/* остальных вкладок лежат в <template>, в живом дереве один набор.     */
/* ------------------------------------------------------------------ */
(function () {
  "use strict";
  var doc = document;

  function setTab(ribbon, idx) {
    var tabs = ribbon.querySelectorAll(".uw-tabs .uw-tab");
    var groups = ribbon.querySelector(".uw-groups");
    var tpl = ribbon.querySelector('template[data-uw-set="' + idx + '"]');
    if (!tabs.length || !groups || !tpl) return;
    for (var k = 0; k < tabs.length; k++) {
      var on = k === idx;
      if (on) tabs[k].classList.add("on"); else tabs[k].classList.remove("on");
      tabs[k].setAttribute("aria-selected", on ? "true" : "false");
      tabs[k].setAttribute("tabindex", on ? "0" : "-1");
    }
    groups.innerHTML = tpl.innerHTML;
    ribbon.setAttribute("data-uw-ribbon", String(idx));
  }

  function mount() {
    var ribbons = doc.querySelectorAll(".uw-ribbon[data-uw-ribbon]");
    for (var r = 0; r < ribbons.length; r++) {
      (function (ribbon) {
        var tabs = ribbon.querySelectorAll(".uw-tabs .uw-tab");
        if (tabs.length < 2) return;
        var total = tabs.length;
        for (var k = 0; k < total; k++) {
          (function (tab, k) {
            var active = tab.classList.contains("on");
            tab.setAttribute("tabindex", active ? "0" : "-1");
            tab.addEventListener("click", function () { setTab(ribbon, k); });
            tab.addEventListener("keydown", function (e) {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault(); setTab(ribbon, k);
              } else if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
                e.preventDefault();
                var nx = (k + (e.key === "ArrowRight" ? 1 : total - 1)) % total;
                setTab(ribbon, nx);
                var all = ribbon.querySelectorAll(".uw-tabs .uw-tab");
                if (all[nx]) all[nx].focus();
              }
            });
          })(tabs[k], k);
        }
      })(ribbons[r]);
    }
  }

  if (doc.readyState === "loading") doc.addEventListener("DOMContentLoaded", mount);
  else mount();
})();

/* ------------------------------------------------------------------ */
/* 9. Мелкая доступность: текущая страница в навигации, alt у картинок */
/* Разметку печатает build_site, поэтому отметки ставим после разбора  */
/* документа: m6 (aria-current) и m8 (пустой alt у декоративных img).  */
/* ------------------------------------------------------------------ */
(function () {
  "use strict";
  var doc = document;

  function normPath(p) {
    p = String(p || "").replace(/\/index\.html$/, "/");
    if (p.length > 1) p = p.replace(/\/+$/, "");
    return p || "/";
  }

  function markCurrent() {
    var here = normPath(location.pathname);
    var links = doc.querySelectorAll(".sidebar a[href], .pager a[href], .crumbs a[href]");
    for (var i = 0; i < links.length; i++) {
      var a = links[i];
      var href = a.getAttribute("href") || "";
      if (!href || href.charAt(0) === "#") continue;
      var p;
      try { p = normPath(new URL(href, location.href).pathname); } catch (e) { continue; }
      if (p === here) a.setAttribute("aria-current", "page");
    }
    /* Крошка текущего модуля — не ссылка, а span: отметку ставим на её текст. */
    var cur = doc.querySelector(".crumbs .crm-cur");
    if (cur && !cur.querySelector('[aria-current="page"]')) {
      var txt = cur.querySelector("span:not([aria-hidden])") || cur;
      txt.setAttribute("aria-current", "page");
    }
  }

  /* m8: у декоративных картинок без alt атрибут обязателен и пуст.
     Таблицу сравнения собирает инлайновый скрипт страницы — поэтому
     проходим несколько раз и следим за вставками в #cmp-out. */
  function fixAlts() {
    var imgs = doc.querySelectorAll("img:not([alt])");
    for (var i = 0; i < imgs.length; i++) imgs[i].setAttribute("alt", "");
  }

  function run() {
    markCurrent();
    fixAlts();
    setTimeout(fixAlts, 400);
    setTimeout(fixAlts, 1500);
    var out = doc.getElementById("cmp-out");
    if (out && window.MutationObserver) {
      try {
        new MutationObserver(fixAlts).observe(out, { childList: true, subtree: true });
      } catch (e) {}
    }
  }

  if (doc.readyState === "loading") doc.addEventListener("DOMContentLoaded", run);
  else run();
})();
