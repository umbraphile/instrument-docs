"""Страница «Конспект по закладкам» (conspect.html).

Функция conspect_page(base, esc, head, topbar, search_overlay, ...) -> str
собирает полный HTML-документ: шапку через head(), оверлей поиска, верхнюю
панель с крошками, заголовок, вводный абзац, кнопки печати/скачивания,
конспект #conspect-out для нуля закладок, стили и
подключение assets/modules-data.js + assets/conspect.js.
Результат оканчивается на </body></html>; обёртку с общим футером диспетчер
делает сам, поэтому здесь она не вызывается.
"""

STYLE = """<style>
.cp-mod{border:1px solid var(--line);border-radius:12px;padding:16px 20px;margin:0 0 18px;background:var(--panel)}
.cp-mod h2{margin:0 0 4px;font-size:20px}
.cp-mod h2 a{color:inherit}
.cp-prod{color:var(--dim);font-size:12px;margin:0 0 10px}
.cp-mod h3{font-size:14px;margin:14px 0 4px}
.cp-mod ul{margin:4px 0 0 18px}
.cp-count{color:var(--dim);margin:0 0 14px}
.cp-actions{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 18px}
.cp-actions button{cursor:pointer;padding:8px 16px;border-radius:8px;border:1px solid var(--line);background:var(--panel);color:var(--text);font:inherit}
@media print{ .topbar, .search-overlay, footer, .cp-actions { display:none !important; } .cp-mod { page-break-inside:avoid; break-inside:avoid; } }
</style>"""

LEAD = ("Страница собирает модули, отмеченные закладкой на их страницах. "
        "Отмечайте модуль кнопкой «В закладки», здесь он появится с назначением, "
        "когда его брать и когда нельзя.")


def conspect_page(base, esc, head, topbar, search_overlay, finish):
    return "".join([
        head("Конспект по закладкам — Атлас", base), "\n",
        search_overlay(base), "\n",
        topbar([("Атлас", "index.html"), ("Конспект по закладкам", "")], base), "\n",
        '<div class="layout" style="grid-template-columns:1fr"><main style="max-width:1080px;margin:0 auto">\n',
        '<h1>Конспект по закладкам</h1>\n',
        '<p class="lead">', esc(LEAD), '</p>\n',
        '<div class="cp-actions"><button id="conspect-print" type="button">Печатать</button> '
        '<button id="conspect-download" type="button">Скачать HTML</button></div>\n',
        '<div id="conspect-out" aria-live="polite"><p class="muted cp-empty">'
        'Пока нет закладок. Откройте страницу модуля и нажмите «В закладки». '
        '<a href="', base, 'index.html">Перейти к модулям</a>.</p></div>\n',
        STYLE, "\n",
        '</main></div>\n',
        '<script src="', base, 'assets/modules-data.js"></script>\n',
        '<script src="', base, 'assets/conspect.js" defer></script>\n',
        '</body></html>',
    ])
