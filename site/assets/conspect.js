/* Конспект по закладкам атласа (страница conspect.html).
 *
 * Порядок секций фиксирован по продуктам в порядке обучения в атласе
 * (ANSYS -> KiCad -> KNIME), внутри продукта — по названию, чтобы конспект был
 * воспроизводим и не зависел от времени добавления закладки.
 *
 * Источник закладок: localStorage["atlas-tracker-v1"].marks, ключ — "product/id".
 * Данные модулей: window.ATLAS_DATA (ключ — id модуля без префикса продукта).
 * Разметка строится только через createElement/createTextNode/textContent,
 * экспорт — через отдельный документ document.implementation.createHTMLDocument
 * и XMLSerializer. Внешних запросов нет. Весь файл — одна IIFE без глобалов. */
(function () {
  'use strict';

  var STORAGE_KEY = 'atlas-tracker-v1';
  var PRODUCT_ORDER = ['ansys', 'kicad', 'knime'];
  var EXPORT_FILE_NAME = 'atlas-konspekt.html';
  var EXPORT_TITLE = 'Конспект по закладкам';
  var TEXT_MISSING = 'Модуль не найден в данных';

  /* Порядковый номер продукта: известные продукты — по порядку обучения,
     остальные — после них по алфавиту. */
  function productRank(product) {
    var idx = PRODUCT_ORDER.indexOf(product);
    return idx >= 0 ? idx : PRODUCT_ORDER.length;
  }

  function compareProducts(a, b) {
    var ra = productRank(a);
    var rb = productRank(b);
    if (ra !== rb) return ra - rb;
    if (ra < PRODUCT_ORDER.length) return 0;
    return a.localeCompare(b, 'ru');
  }

  function readData() {
    try {
      var data = window.ATLAS_DATA;
      return data && typeof data === 'object' ? data : {};
    } catch (e) {
      return {};
    }
  }

  function readMarks() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return {};
      var st = JSON.parse(raw);
      if (st && st.marks && typeof st.marks === 'object') return st.marks;
    } catch (e) {
      /* Приватный режим или битый JSON: закладок нет. */
    }
    return {};
  }

  function readBase() {
    try {
      return (document.body && document.body.getAttribute('data-base')) || '';
    } catch (e) {
      return '';
    }
  }

  /* Разбор ключа закладки "product/id" на продукт и id модуля. */
  function splitKey(key) {
    var pos = key.indexOf('/');
    if (pos < 0) return { product: '', id: key };
    return { product: key.slice(0, pos), id: key.slice(pos + 1) };
  }

  function entryTitle(entry) {
    if (entry && typeof entry === 'object' && typeof entry.title === 'string') {
      var t = entry.title.trim();
      if (t) return t;
    }
    return '';
  }

  function moduleTitle(m, entry, key) {
    if (m && typeof m.t === 'string' && m.t.trim()) return m.t.trim();
    var t = entryTitle(entry);
    if (t) return t;
    return key;
  }

  /* Строковое поле: пустое/отсутствующее -> ''. Объекты и массивы не строками. */
  function textOf(value) {
    if (typeof value === 'string') return value.trim();
    if (typeof value === 'number' && isFinite(value)) return String(value);
    return '';
  }

  /* Поле-список: массив или одиночная строка -> массив непустых строк. */
  function listOf(value) {
    var out = [];
    if (Array.isArray(value)) {
      for (var i = 0; i < value.length; i++) {
        var item = value[i];
        if (item === null || item === undefined) continue;
        if (typeof item === 'object') continue;
        var s = String(item).trim();
        if (s) out.push(s);
      }
      return out;
    }
    var single = textOf(value);
    if (single) out.push(single);
    return out;
  }

  function findModule(data, id) {
    if (!data || typeof data !== 'object') return null;
    if (!Object.prototype.hasOwnProperty.call(data, id)) return null;
    var m = data[id];
    return m && typeof m === 'object' && !Array.isArray(m) ? m : null;
  }

  function el(doc, tag, className, text) {
    var node = doc.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  /* Секция конспекта. opts.noLinks = true -> без ссылок (для экспорта). */
  function buildSection(doc, key, entry, data, base, opts) {
    var noLinks = !!(opts && opts.noLinks);
    var parts = splitKey(key);
    var product = parts.product;
    var id = parts.id;
    var m = findModule(data, id);

    var section = doc.createElement('section');
    section.className = 'cp-mod';
    section.id = 'cp-' + product + '-' + id;

    var title = moduleTitle(m, entry, key);
    var h2 = doc.createElement('h2');
    var href = (m && typeof m.h === 'string') ? m.h.trim() : '';
    if (href && !noLinks) {
      var a = doc.createElement('a');
      a.setAttribute('href', base + href);
      a.textContent = title;
      h2.appendChild(a);
    } else {
      h2.appendChild(el(doc, 'span', '', title));
    }
    section.appendChild(h2);

    if (!m) {
      section.appendChild(el(doc, 'p', 'cp-prod', product || key));
      section.appendChild(el(doc, 'p', 'cp-missing', TEXT_MISSING));
      return section;
    }

    var prodText = textOf(m.p);
    if (prodText) section.appendChild(el(doc, 'p', 'cp-prod', prodText));

    var blocks = [
      { title: 'Назначение', kind: 'text', value: m.u },
      { title: 'Когда брать', kind: 'list', value: m.w },
      { title: 'Когда нельзя', kind: 'list', value: m.n },
      { title: 'Ограничения', kind: 'list', value: m.l },
      { title: 'Пример', kind: 'text', value: m.e }
    ];

    for (var i = 0; i < blocks.length; i++) {
      var block = blocks[i];
      if (block.kind === 'text') {
        var text = textOf(block.value);
        if (!text) continue;
        section.appendChild(el(doc, 'h3', '', block.title));
        section.appendChild(el(doc, 'p', '', text));
      } else {
        var items = listOf(block.value);
        if (!items.length) continue;
        section.appendChild(el(doc, 'h3', '', block.title));
        var ul = el(doc, 'ul', 'cp-list');
        for (var j = 0; j < items.length; j++) {
          ul.appendChild(el(doc, 'li', '', items[j]));
        }
        section.appendChild(ul);
      }
    }
    return section;
  }

  /* Отсортированные ключи закладок: продукт по порядку обучения, внутри — по названию. */
  function sortedKeys(marks, data) {
    var items = Object.keys(marks).map(function (key) {
      var entry = marks[key];
      var parts = splitKey(key);
      var m = findModule(data, parts.id);
      return {
        key: key,
        product: parts.product,
        title: moduleTitle(m, entry, key)
      };
    });
    items.sort(function (a, b) {
      var byProduct = compareProducts(a.product, b.product);
      if (byProduct !== 0) return byProduct;
      var byTitle = a.title.localeCompare(b.title, 'ru');
      if (byTitle !== 0) return byTitle;
      return a.key.localeCompare(b.key, 'ru');
    });
    return items.map(function (item) { return item.key; });
  }

  function countText(n) {
    var m10 = n % 10, m100 = n % 100;
    var form = (m10 === 1 && m100 !== 11) ? 'модуль'
      : ((m10 >= 2 && m10 <= 4) && (m100 < 12 || m100 > 14)) ? 'модуля'
      : 'модулей';
    return 'В конспекте ' + n + ' ' + form;
  }

  var EXPORT_CSS = [
    'body { font-family: Georgia, "Times New Roman", serif; line-height: 1.5; color: #1a1a1a; margin: 0 auto; padding: 24px 32px; max-width: 860px; }',
    'h1 { font-size: 24px; margin: 0 0 8px; }',
    '.cp-count { font-size: 14px; color: #555; margin: 0 0 20px; }',
    '.cp-mod { border: 1px solid #c9c9c9; border-radius: 4px; padding: 14px 18px; margin: 0 0 16px; }',
    '.cp-mod h2 { font-size: 19px; margin: 0 0 4px; }',
    '.cp-mod h2 a { color: inherit; text-decoration: none; }',
    '.cp-prod { font-size: 12px; text-transform: uppercase; letter-spacing: 0.06em; color: #666; margin: 0 0 10px; }',
    '.cp-mod h3 { font-size: 14px; margin: 12px 0 4px; }',
    '.cp-mod p { margin: 0 0 8px; font-size: 15px; }',
    '.cp-list { margin: 0 0 8px; padding-left: 22px; font-size: 15px; }',
    '.cp-list li { margin: 0 0 3px; }',
    '.cp-missing { color: #8a1f1f; font-style: italic; }',
    '@page { margin: 16mm; }',
    '@media print {',
    '  body { padding: 0; max-width: none; }',
    '  .cp-mod { page-break-inside: avoid; break-inside: avoid; }',
    '  .cp-mod h2, .cp-mod h3 { page-break-after: avoid; break-after: avoid; }',
    '}'
  ].join('\n');

  function render() {
    var data = readData();
    var marks = readMarks();
    var base = readBase();
    var out = document.getElementById('conspect-out');

    if (!out) return;
    var keys = sortedKeys(marks, data);
    if (!keys.length) return; /* пустая заготовка остаётся как есть */

    /* Закладки есть — убираем статическую заготовку про пустой список. */
    while (out.firstChild) out.removeChild(out.firstChild);

    var count = el(document, 'p', 'cp-count', countText(Object.keys(marks).length));
    out.appendChild(count);
    for (var i = 0; i < keys.length; i++) {
      var key = keys[i];
      out.appendChild(buildSection(document, key, marks[key], data, base, { noLinks: false }));
    }
  }

  function buildExportDocument() {
    var data = readData();
    var marks = readMarks();
    var keys = sortedKeys(marks, data);

    var doc = document.implementation.createHTMLDocument('');
    doc.documentElement.setAttribute('lang', 'ru');

    var head = doc.head;
    var meta = head.querySelector('meta[charset]');
    if (!meta) {
      meta = doc.createElement('meta');
      head.insertBefore(meta, head.firstChild);
    }
    meta.setAttribute('charset', 'utf-8');

    var title = head.querySelector('title');
    if (!title) {
      title = doc.createElement('title');
      head.appendChild(title);
    }
    title.textContent = EXPORT_TITLE;

    var style = doc.createElement('style');
    style.textContent = EXPORT_CSS;
    head.appendChild(style);

    var body = doc.body;
    body.appendChild(el(doc, 'h1', '', EXPORT_TITLE));
    body.appendChild(el(doc, 'p', 'cp-count', countText(Object.keys(marks).length)));
    for (var i = 0; i < keys.length; i++) {
      var key = keys[i];
      body.appendChild(buildSection(doc, key, marks[key], data, '', { noLinks: true }));
    }
    return doc;
  }

  function serializeExport() {
    var doc = buildExportDocument();
    var ser = new XMLSerializer();
    var xml = ser.serializeToString(doc.documentElement);
    /* XMLSerializer добавляет на <html> служебный атрибут пространства имён
       ("xmlns" со ссылкой на w3.org). В автономном HTML-файле он не нужен и
       выглядит как внешняя ссылка — убираем его. */
    xml = xml.replace(/\s+xmlns="http:\/\/www\.w3\.org\/1999\/xhtml"/g, '');
    return '<!DOCTYPE html>\n' + xml;
  }

  function download() {
    try {
      var html = serializeExport();
      var blob = new Blob([html], { type: 'text/html;charset=utf-8' });
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url;
      a.download = EXPORT_FILE_NAME;
      a.style.display = 'none';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(function () {
        try {
          URL.revokeObjectURL(url);
        } catch (e) {
          /* Ссылка уже недействительна — не страшно. */
        }
      }, 1000);
    } catch (err) {
      if (window.console && console.warn) console.warn('Конспект: экспорт не выполнен', err);
    }
  }

  function init() {
    try {
      render();
    } catch (err) {
      if (window.console && console.warn) console.warn('Конспект: сборка не выполнена', err);
    }

    var printButton = document.getElementById('conspect-print');
    if (printButton) {
      printButton.addEventListener('click', function () {
        window.print();
      });
    }

    var downloadButton = document.getElementById('conspect-download');
    if (downloadButton) {
      downloadButton.addEventListener('click', download);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
