# Engineering Data и изменения 2024 R1

Источники (Exa, 06.12.2026). Использованы страницы v252/v261 и PDF 2024 R1: состав библиотек в 2024 R1 тот же, что в v252 (проверять по установке).

- Sample Libraries: https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/wb_eda/eda_ansys_matlib.html
- Searching and Filtering Materials: https://ansyshelp.ansys.com/public/Views/Secured/corp/v261/en/wb_sim/ds_eda_search_field.html
- Engineering Data Material View: https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/wb_sim/ds_eda_mat_view.html
- Mechanical Release Notes v242: https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/mech_releasenotes/ds_relnotes.html
- 2024 R1 release info (PDF): https://storage.ansys.com/staticfiles/cp/Readme/release2024R1/info_combined.pdf

## Библиотеки Engineering Data (11)

1. GRANTA Materials Data for Simulation — сотни записей, разные типы моделей; поиск и назначение прямо в Mechanical.
2. General Materials — металлы общего назначения.
3. Additive Manufacturing Materials — образцы для аддитивных расчётов.
4. General Nonlinear Materials — нелинейные модели общего назначения.
5. Explicit Materials — данные для явной динамики.
6. Hyperelastic Materials — кривые напряжение-деформация для подгонки, не конкретный материал.
7. Magnetic B-H Curves — кривые B-H для магнитных расчётов.
8. Thermal Materials — данные для тепловых задач.
9. Fluid Materials — данные для CFD.
10. Composite Materials — для композитов.
11. GeoMechanical Materials — для геомеханики.

Данные библиотек не гарантируют соответствие партии: проверять перед расчётом.

## Поиск и фильтрация

- Поиск по имени, метке (label), свойству.
- Четыре группы фильтров: Labels (отраслевые категории), Libraries (библиотека), Models (тип модели: линейно-упругая, гиперупругая, пластика…), Property Ranges (диапазон значения свойства, например плотность 5000–20000 кг/м³).
- Все выбранные фильтры должны совпасть; активные фильтры считаются на кнопке; Clear active filters сбрасывает.
- Show All показывает все материалы.
- Кнопка «+» (жёлтый крест) добавляет материал в проект; после этого он доступен в Mechanical для назначения на тело.
- Свойства фильтруются по системе анализа: в Static Structural показываются не все свойства, а поддерживаемые этой системой; обязательные помечены звёздочкой.

## Что даёт 2024 R1 (для страницы «что нового»)

- Новые темы интерфейса: Classic, Light, Dark — единый вид продуктов Ansys (относится и к Mechanical, и к Workbench).
- Standalone Mechanical: запуск без Workbench для скриптов и одиночных моделей.
- NVH: выделенные workflow акустики, ускорение акустических расчётов, гармоника по порядку.
- 1 млрд степеней свободы в LPT-сборке на Sparse Direct.
- Sherlock: интеграция в Workbench, PySherlock, Linux.
- LS-DYNA R15: Fast Lanczos для модального, DMN для композитов.
- Motion: контактные давления зубьев (TCP), деформация (TCD), жёсткость, вкладка Tolerance, Python-модуль.
- Material: загрузка материалов в 5 раз быстрее, перенос назначений из CAD (Creo) в Workbench.

## Следствия для атласа

- Страница Engineering Data обязана показать 11 библиотек списком с назначением и примером, что искать (PA6, 6061-T6, Ст3, нихром).
- В фильтрах показать 4 группы и пример: плотность 2700 ±, предел текучести > 200 МПа.
- В «что нового» добавить темы, standalone Mechanical, Sherlock в Workbench, LS-DYNA R15, Motion TCP/TCD.
